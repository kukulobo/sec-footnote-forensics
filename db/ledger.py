#!/usr/bin/env python3
"""Compounding Forensic Ledger (SQLite WAL + FTS5) for Kukulobo v2.0."""
import hashlib
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "kukulobo.db"
SCHEMA_PATH = ROOT / "db" / "schema.sql"


def load_runtime_config():
    """Load public config.json and merge gitignored local_exclude.json if present."""
    cfg = json.loads((ROOT / "config" / "config.json").read_text())
    local_exc = ROOT / "config" / "local_exclude.json"
    excl_tickers = set(t.upper() for t in cfg.get("exclude_tickers", []))
    excl_ciks = set(str(c).zfill(10) for c in cfg.get("exclude_ciks", []))
    if local_exc.exists():
        le = json.loads(local_exc.read_text())
        excl_tickers.update(t.upper() for t in le.get("exclude_tickers", []))
        excl_ciks.update(str(c).zfill(10) for c in le.get("exclude_ciks", []))
    cfg["_effective_exclude_tickers"] = sorted(excl_tickers)
    cfg["_effective_exclude_ciks"] = sorted(excl_ciks)
    return cfg


class ForensicLedger:
    def __init__(self, db_path=DEFAULT_DB):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.init_schema()

    def init_schema(self):
        self.conn.executescript(SCHEMA_PATH.read_text())
        self.conn.commit()

    def close(self):
        self.conn.close()

    def upsert_entity(self, cik, ticker, name, exchange="", sic="", sector_pack=""):
        cik = str(cik).zfill(10)
        self.conn.execute(
            """INSERT INTO entities (cik, ticker, name, exchange, sic, sector_pack, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
               ON CONFLICT(cik) DO UPDATE SET
                 ticker=excluded.ticker, name=excluded.name,
                 exchange=COALESCE(NULLIF(excluded.exchange,''), entities.exchange),
                 sic=COALESCE(NULLIF(excluded.sic,''), entities.sic),
                 sector_pack=COALESCE(NULLIF(excluded.sector_pack,''), entities.sector_pack),
                 updated_at=datetime('now')""",
            (cik, ticker.upper() if ticker else "", name, exchange, sic, sector_pack),
        )
        self.conn.commit()

    def record_filing(self, accession, cik, ticker, form, filing_date, report_date, primary_doc, url, local_path="", eight_k_items=""):
        cik = str(cik).zfill(10)
        self.conn.execute(
            """INSERT OR REPLACE INTO filings
               (accession, cik, ticker, form, filing_date, report_date, primary_doc, url, local_path, eight_k_items)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (accession, cik, ticker.upper() if ticker else "", form, filing_date, report_date, primary_doc, url, str(local_path), eight_k_items),
        )
        self.conn.commit()

    def record_footnote(self, accession, cik, ticker, report_date, note_num, note_title, body_text):
        cik = str(cik).zfill(10)
        nhash = hashlib.sha256(body_text.encode("utf-8", errors="ignore")).hexdigest()[:16]
        wc = len(body_text.split())
        self.conn.execute(
            """INSERT OR IGNORE INTO footnotes
               (accession, cik, ticker, report_date, note_num, note_title, note_hash, word_count, body_text)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (accession, cik, ticker.upper(), report_date, str(note_num), note_title, nhash, wc, body_text),
        )
        self.conn.commit()

    def record_obligation(self, accession, cik, ticker, report_date, filing_date, category, amount_billions, note_ref="", verbatim_quote="", caveat=""):
        cik = str(cik).zfill(10)
        self.conn.execute(
            """INSERT OR REPLACE INTO obligations_ledger
               (accession, cik, ticker, report_date, filing_date, category, amount_billions, note_ref, verbatim_quote, caveat)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (accession, cik, ticker.upper(), report_date, filing_date, category, float(amount_billions), note_ref, verbatim_quote, caveat),
        )
        self.conn.commit()

    def record_counterparty(self, accession, source_ticker, counterparty_name, relationship_type, amount_billions, verbatim_quote, report_date):
        self.conn.execute(
            """INSERT OR REPLACE INTO counterparty_links
               (accession, source_ticker, counterparty_name, relationship_type, amount_billions, verbatim_quote, report_date)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (accession, source_ticker.upper(), counterparty_name, relationship_type, amount_billions, verbatim_quote, report_date),
        )
        self.conn.commit()

    def record_promise(self, cik, ticker, accession, report_date, note_title, claim_text):
        cik = str(cik).zfill(10)
        chash = hashlib.sha256(claim_text.lower().strip().encode("utf-8")).hexdigest()[:16]
        self.conn.execute(
            """INSERT OR IGNORE INTO promise_tracker
               (cik, ticker, first_seen_accession, first_seen_date, note_title, claim_text, claim_hash, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'ACTIVE')""",
            (cik, ticker.upper(), accession, report_date, note_title, claim_text, chash),
        )
        self.conn.commit()

    def mark_promise_deleted(self, promise_id, changed_accession, changed_date):
        self.conn.execute(
            """UPDATE promise_tracker SET status='SILENTLY_DELETED', changed_in_accession=?, changed_date=?
               WHERE id=?""",
            (changed_accession, changed_date, promise_id),
        )
        self.conn.commit()

    def record_signal(self, accession, cik, ticker, pattern_type, headline, severity_score, evidence_dict,
                      det_gate_pass=0, det_gate_notes="", skeptic_verdict="PENDING", skeptic_confidence=0,
                      skeptic_notes="", route_decision="QUARANTINE"):
        cik = str(cik).zfill(10)
        cur = self.conn.execute(
            """INSERT INTO signals
               (accession, cik, ticker, pattern_type, headline, severity_score, evidence_json,
                det_gate_pass, det_gate_notes, skeptic_verdict, skeptic_confidence, skeptic_notes, route_decision)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (accession, cik, ticker.upper(), pattern_type, headline, int(severity_score),
             json.dumps(evidence_dict), int(det_gate_pass), det_gate_notes,
             skeptic_verdict, int(skeptic_confidence), skeptic_notes, route_decision),
        )
        self.conn.commit()
        return cur.lastrowid

    def record_publication(self, signal_id, mode, x_tweet_ids, card_path, draft_text):
        cur = self.conn.execute(
            """INSERT INTO publications (signal_id, mode, x_tweet_ids, card_path, draft_text)
               VALUES (?, ?, ?, ?, ?)""",
            (int(signal_id), mode, json.dumps(x_tweet_ids), str(card_path), draft_text),
        )
        self.conn.commit()
        return cur.lastrowid

    def search_footnotes(self, query, limit=20):
        rows = self.conn.execute(
            """SELECT ticker, report_date, note_title, snippet(footnotes_fts, 3, '[[', ']]', '...', 24) AS snip
               FROM footnotes_fts WHERE footnotes_fts MATCH ? LIMIT ?""",
            (query, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    def export_ai_ledger_json(self, out_path):
        """Export latest obligations + counterparty graph for the live web tracker."""
        rows = self.conn.execute(
            """SELECT o.ticker, e.name, o.report_date, o.filing_date, o.category, o.amount_billions,
                      o.note_ref, o.verbatim_quote, o.caveat, f.url
               FROM obligations_ledger o
               JOIN entities e ON e.cik = o.cik
               JOIN filings f ON f.accession = o.accession
               ORDER BY o.ticker, o.report_date DESC"""
        ).fetchall()
        links = self.conn.execute(
            """SELECT source_ticker, counterparty_name, relationship_type, amount_billions, verbatim_quote, report_date
               FROM counterparty_links ORDER BY amount_billions DESC"""
        ).fetchall()
        payload = {
            "generated_at": self.conn.execute("SELECT datetime('now')").fetchone()[0],
            "obligations": [dict(r) for r in rows],
            "counterparties": [dict(r) for r in links],
        }
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_text(json.dumps(payload, indent=2))
        return payload


if __name__ == "__main__":
    cfg = load_runtime_config()
    db = ForensicLedger()
    print("Ledger initialized at:", db.db_path)
    print("Public config exclusions:", cfg["exclude_tickers"])
    print("Effective runtime exclusions loaded (count):", len(cfg["_effective_exclude_tickers"]))
    db.close()
