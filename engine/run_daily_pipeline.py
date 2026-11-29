#!/usr/bin/env python3
"""Unified Daily Pipeline Runner for Kukulobo SEC Footnote Forensics (v0.1.0).
Pulls SEC EDGAR daily master index for the last --days N trading days, filters to unseen U.S.
NYSE/Nasdaq/NYSE American filings matching the hybrid watchlist + AI Revolution + Gold/Silver/Copper
mining rules (including high-risk 8-K items and NT 10-K/Q late notices), updates the compounding
SQLite FTS5 Forensic Ledger (data/kukulobo.db), runs Addition + Silent-Deletion diffs, internal
contradiction detection, deterministic XBRL auditing, and LM Studio / Ollama / heuristic triage,
and writes ranked results to data/runs/<YYYY-MM-DD>/triage_summary.md.
"""
import argparse
import csv
import datetime
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from db.ledger import ForensicLedger, load_runtime_config
from engine.note_diff import (
    diff_notes_additions_and_deletions,
    extract_counterparty_mentions,
    html_to_clean_lines,
    split_notes_toc_proof,
)
from engine.xbrl_audit import run_xbrl_audit
from engine.contradiction_engine import detect_internal_filing_contradictions
from engine.local_triage import triage_diff_local


def sec_get(url, ua, sleep_s=0.25):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    time.sleep(sleep_s)
    return data


def load_watchlist_ciks():
    p = ROOT / "config" / "watchlist.csv"
    ciks = set()
    tickers = set()
    if not p.exists():
        return ciks, tickers
    with open(p, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("cik"):
                ciks.add(str(row["cik"]).strip().zfill(10))
            if row.get("ticker"):
                tickers.add(row["ticker"].strip().upper())
    return ciks, tickers


def fetch_daily_master_rows(days, ua):
    rows = []
    today = datetime.date.today()
    for offset in range(days + 2):
        d = today - datetime.timedelta(days=offset)
        if d.weekday() >= 5:
            continue
        qtr = (d.month - 1) // 3 + 1
        ymd = d.strftime("%Y%m%d")
        url = "https://www.sec.gov/Archives/edgar/daily-index/%d/QTR%d/master.%s.idx" % (d.year, qtr, ymd)
        try:
            raw = sec_get(url, ua, sleep_s=0.25).decode("latin-1", errors="ignore")
        except Exception:
            continue
        for ln in raw.splitlines():
            parts = ln.split("|")
            if len(parts) == 5 and parts[0].isdigit():
                rows.append({
                    "cik": parts[0].zfill(10),
                    "company": parts[1].strip(),
                    "form": parts[2].strip(),
                    "filing_date": parts[3].strip(),
                    "path": parts[4].strip(),
                })
        if len(rows) > 0 and offset >= days - 1:
            break
    return rows


def company_in_scope(sub, wl_ciks, wl_tickers, cfg):
    cik = str(sub.get("cik", "")).zfill(10)
    tickers = [t.upper() for t in (sub.get("tickers") or [])]
    excl_ciks = set(cfg["_effective_exclude_ciks"])
    excl_tickers = set(cfg["_effective_exclude_tickers"])
    if cik in excl_ciks or any(t in excl_tickers for t in tickers):
        return False, "excluded"

    # Exchange check (NYSE / Nasdaq / NYSE American only; skip OTC/shells)
    exchanges = set(sub.get("exchanges") or [])
    allowed = set(cfg["allowed_exchanges"])
    if not (exchanges & allowed):
        return False, "non_major_exchange"
    if (sub.get("category") or "").lower().find("shell") >= 0:
        return False, "shell"

    if cik in wl_ciks or any(t in wl_tickers for t in tickers):
        return True, "watchlist"

    sic = str(sub.get("sic") or "")
    if sic in set(cfg.get("ai_tech_sics", [])):
        return True, "ai_tech"
    if sic in set(cfg.get("mining_sics", [])):
        desc = (sub.get("name", "") + " " + (sub.get("sicDescription") or "")).lower()
        if any(k in desc for k in cfg.get("mining_exclude_keywords", [])):
            return False, "bulk_mining"
        return True, "precious_metals"
    return False, "out_of_sector"


def run_daily(days=1, max_candidates=25):
    cfg = load_runtime_config()
    ua = cfg["sec_user_agent"]
    wl_ciks, wl_tickers = load_watchlist_ciks()
    db = ForensicLedger()
    today_str = datetime.date.today().strftime("%Y-%m-%d")
    run_dir = ROOT / "data" / "runs" / today_str
    run_dir.mkdir(parents=True, exist_ok=True)

    forms_target = set(cfg["forms_watched"])
    idx_rows = fetch_daily_master_rows(days, ua)
    cand_rows = [r for r in idx_rows if r["form"] in forms_target]

    # Deduplicate by CIK, prioritizing watchlist + 10-K/10-Q/NT/restatements
    excl_ciks = set(cfg["_effective_exclude_ciks"])
    cand_rows = [r for r in cand_rows if r["cik"] not in excl_ciks]

    seen_ciks = {}
    for r in cand_rows:
        if r["cik"] not in seen_ciks or r["form"] in ("10-K", "10-Q", "10-K/A", "10-Q/A", "NT 10-K", "NT 10-Q"):
            seen_ciks[r["cik"]] = r

    # Put watchlist CIKs first
    ordered = sorted(seen_ciks.values(), key=lambda r: (0 if r["cik"] in wl_ciks else 1, 0 if r["form"] != "8-K" else 1))
    findings = []
    checked = 0

    for r in ordered:
        if len(findings) >= max_candidates or checked >= 120:
            break
        cik = r["cik"]
        try:
            sub = json.loads(sec_get("https://data.sec.gov/submissions/CIK%s.json" % cik, ua, sleep_s=0.22))
        except Exception:
            continue
        checked += 1
        ok, bucket = company_in_scope(sub, wl_ciks, wl_tickers, cfg)
        if not ok:
            continue

        ticker = (sub.get("tickers") or [cik])[0].upper()
        db.upsert_entity(cik, ticker, sub.get("name", ticker), ",".join(sub.get("exchanges") or []), str(sub.get("sic") or ""), bucket)

        recent = sub["filings"]["recent"]
        # Find latest filing matching today's form + prior 10-Q/10-K for diffing
        latest_idx = None
        prior_idx = None
        for i, (fm, fd) in enumerate(zip(recent["form"], recent["filingDate"])):
            if latest_idx is None and fm == r["form"] and fd >= r["filing_date"]:
                latest_idx = i
            elif latest_idx is not None and prior_idx is None and fm in ("10-Q", "10-K"):
                prior_idx = i
                break
        if latest_idx is None:
            continue

        form = recent["form"][latest_idx]
        acc = recent["accessionNumber"][latest_idx]
        fdate = recent["filingDate"][latest_idx]
        rdate = recent["reportDate"][latest_idx]
        doc = recent["primaryDocument"][latest_idx]
        items_raw = (recent.get("items") or [""] * len(recent["form"]))[latest_idx]
        items = items_raw if isinstance(items_raw, list) else re.findall(r"\d+\.\d+", str(items_raw or ""))
        high_8k = [it for it in items if it in cfg["eight_k_high_risk_items"]]
        if form == "8-K" and not high_8k:
            continue

        cik_int = str(int(cik))
        url = "https://www.sec.gov/Archives/edgar/data/%s/%s/%s" % (cik_int, acc.replace("-", ""), doc)
        raw_dir = ROOT / "data" / "raw_filings" / ticker
        raw_dir.mkdir(parents=True, exist_ok=True)
        local_html = raw_dir / ("%s_%s_%s_%s" % (fdate, form.replace("/", "-").replace(" ", "_"), rdate, doc))
        if not local_html.exists():
            try:
                local_html.write_bytes(sec_get(url, ua, sleep_s=0.25))
            except Exception:
                continue

        db.record_filing(acc, cik, ticker, form, fdate, rdate, doc, url, str(local_html), ",".join(high_8k))
        lines = html_to_clean_lines(local_html)
        notes = split_notes_toc_proof(lines) if form in ("10-K", "10-Q", "10-K/A", "10-Q/A") else []
        for n in notes:
            db.record_footnote(acc, cik, ticker, rdate, n["note_num"], n["note_title"], n["body"])
        links = extract_counterparty_mentions(lines)
        for lk in links:
            db.record_counterparty(acc, ticker, lk["counterparty"], lk["relationship_type"], lk["amount_billions"], lk["verbatim_quote"], rdate)

        # Diff against prior 10-Q/10-K if available
        diff_res = {"added_high_signal": [], "silently_deleted": []}
        if prior_idx is not None and form in ("10-K", "10-Q", "10-K/A", "10-Q/A"):
            p_acc = recent["accessionNumber"][prior_idx]
            p_doc = recent["primaryDocument"][prior_idx]
            p_fd = recent["filingDate"][prior_idx]
            p_rd = recent["reportDate"][prior_idx]
            p_fm = recent["form"][prior_idx]
            p_url = "https://www.sec.gov/Archives/edgar/data/%s/%s/%s" % (cik_int, p_acc.replace("-", ""), p_doc)
            p_local = raw_dir / ("%s_%s_%s_%s" % (p_fd, p_fm.replace("/", "-"), p_rd, p_doc))
            if not p_local.exists():
                try:
                    p_local.write_bytes(sec_get(p_url, ua, sleep_s=0.25))
                except Exception:
                    p_local = None
            if p_local and p_local.exists():
                p_lines = html_to_clean_lines(p_local)
                diff_res = diff_notes_additions_and_deletions("\n".join(p_lines), "\n".join(lines))

        # XBRL cross-statement audit
        xbrl_res = {"metrics": {}, "flags": []}
        cf_path = raw_dir / "companyfacts.json"
        try:
            cf_path.write_bytes(sec_get("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % cik, ua, sleep_s=0.25))
            xbrl_res = run_xbrl_audit(cf_path, cfg["xbrl_thresholds"])
        except Exception:
            pass

        contradictions = detect_internal_filing_contradictions(ticker, lines, xbrl_res["metrics"])
        triage = triage_diff_local(ticker, form, diff_res, xbrl_res["flags"])
        score = triage.get("severity", 40)
        if high_8k or form.startswith("NT ") or form.endswith("/A"):
            score = max(score, 85)
        if contradictions:
            score = max(score, max(c["severity"] for c in contradictions))

        findings.append({
            "ticker": ticker,
            "name": sub.get("name", ticker),
            "cik": cik,
            "bucket": bucket,
            "form": form,
            "accession": acc,
            "filing_date": fdate,
            "report_date": rdate,
            "url": url,
            "local_path": str(local_html),
            "high_8k_items": high_8k,
            "score": score,
            "notes_parsed": len(notes),
            "added_high_signal": len(diff_res["added_high_signal"]),
            "silently_deleted": len(diff_res["silently_deleted"]),
            "deleted_samples": diff_res["silently_deleted"][:3],
            "added_samples": diff_res["added_high_signal"][:3],
            "contradictions": contradictions,
            "xbrl_flags": xbrl_res["flags"],
            "xbrl_metrics": xbrl_res["metrics"],
            "counterparties": len(links),
            "triage": triage,
        })

    findings.sort(key=lambda x: x["score"], reverse=True)
    (run_dir / "triage_summary.json").write_text(json.dumps(findings, indent=2), encoding="utf-8")

    md = [
        "# Kukulobo Daily Forensic Triage — %s" % today_str,
        "",
        "- **Index rows scanned:** %d | **Issuers screened:** %d | **In-scope matches:** %d" % (len(idx_rows), checked, len(findings)),
        "- **Ledger updated:** `%s`" % db.db_path,
        "",
    ]
    if not findings:
        md.append("Zero in-scope U.S. NYSE/Nasdaq filings matched today.")
    else:
        md.append("| Rank | Ticker | Form | Bucket | Score | Contradictions | Deleted Claims | XBRL Flags | Filing Link |")
        md.append("|---:|---|---|---|---:|---:|---:|---:|---|")
        for idx, f in enumerate(findings, 1):
            md.append("| %d | **%s** | %s %s | %s | **%d** | %d | %d | %d | [SEC Filing](%s) |" % (
                idx, f["ticker"], f["form"], (",".join(f["high_8k_items"]) if f["high_8k_items"] else ""),
                f["bucket"], f["score"], len(f["contradictions"]), f["silently_deleted"], len(f["xbrl_flags"]), f["url"]
            ))
        md.append("")
        for f in findings[:8]:
            md.append("## %s — %s (%s, filed %s)" % (f["ticker"], f["name"], f["form"], f["filing_date"]))
            md.append("- **Local HTML:** `%s`" % f["local_path"])
            md.append("- **Triage (%s):** %s" % (f["triage"].get("engine"), f["triage"].get("one_line_reason")))
            if f["contradictions"]:
                for c in f["contradictions"]:
                    md.append("- **CONTRADICTION (`%s`):** %s **vs.** %s" % (c["pattern"], c["side_a"], c["side_b"]))
            if f["xbrl_flags"]:
                for xf in f["xbrl_flags"]:
                    md.append("- **XBRL (`%s`):** %s" % (xf["code"], xf["detail"]))
            if f["deleted_samples"]:
                md.append("- **Silently Deleted Claim Sample:** `%s`" % f["deleted_samples"][0][:220])
            md.append("")

    summary_md = run_dir / "triage_summary.md"
    summary_md.write_text("\n".join(md), encoding="utf-8")
    db.close()
    print("Daily pipeline complete:", summary_md, "(matches=%d)" % len(findings))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Kukulobo Unified Daily SEC Forensics Pipeline")
    ap.add_argument("--days", type=int, default=1, help="Number of recent trading days to scan")
    ap.add_argument("--max", type=int, default=25, help="Max in-scope filings to process")
    args = ap.parse_args()
    run_daily(days=args.days, max_candidates=args.max)
