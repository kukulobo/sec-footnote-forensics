#!/usr/bin/env python3
"""Event-driven EDGAR Poller for Kukulobo v2.0.
Watches live 10-K, 10-Q, 10-K/A, 10-Q/A, 8-K (high-risk items 1.02/2.04/2.06/4.01/4.02/5.02),
and NT 10-K / NT 10-Q late-filing notices via SEC EDGAR fair-access endpoints.
"""
import argparse
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from db.ledger import ForensicLedger, load_runtime_config


EIGHT_K_DESCRIPTIONS = {
    "1.02": "Termination of a Material Definitive Agreement",
    "2.04": "Triggering Events That Accelerate or Increase a Direct Financial Obligation",
    "2.06": "Material Impairments",
    "4.01": "Changes in Registrant's Certifying Accountant (Auditor Exit)",
    "4.02": "Non-Reliance on Previously Issued Financial Statements (Restatement)",
    "5.02": "Departure of Directors or Certain Officers (CEO/CFO Exit)",
}


def sec_get(url, user_agent, sleep_s=0.25):
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    time.sleep(sleep_s)
    return data


def poll_live_edgar_feed(forms=None, count=100):
    """Fetch SEC EDGAR's live getcurrent Atom feed and return structured filing events."""
    cfg = load_runtime_config()
    ua = cfg["sec_user_agent"]
    excl_ciks = set(cfg["_effective_exclude_ciks"])
    forms_watched = set(forms or cfg["forms_watched"])
    url = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&owner=exclude&count=%d&output=atom" % count
    xml_bytes = sec_get(url, ua)
    root = ET.fromstring(xml_bytes)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    events = []
    for entry in root.findall("a:entry", ns):
        title = (entry.findtext("a:title", "", ns) or "").strip()
        link_el = entry.find("a:link", ns)
        href = link_el.attrib.get("href", "") if link_el is not None else ""
        summary = (entry.findtext("a:summary", "", ns) or "").strip()
        updated = (entry.findtext("a:updated", "", ns) or "").strip()

        # Title format: "10-Q - COMPANY NAME (0001234567) (Filer)"
        m = re.match(r"^([^\s]+(?:\s+[^\s-]+)?)\s+-\s+(.*?)\s+\((\d{10})\)", title)
        if not m:
            continue
        form, name, cik = m.group(1).strip(), m.group(2).strip(), m.group(3).zfill(10)
        if form not in forms_watched:
            continue
        if cik in excl_ciks:
            continue

        acc_m = re.search(r"(\d{10}-\d{2}-\d{6})", href + " " + summary)
        accession = acc_m.group(1) if acc_m else ""
        items = re.findall(r"Item\s+(\d+\.\d+)", summary, re.I)
        high_risk = [it for it in items if it in cfg["eight_k_high_risk_items"]]

        # Skip routine 8-Ks unless they carry a high-risk forensic item
        if form == "8-K" and not high_risk:
            continue

        events.append({
            "form": form,
            "name": name,
            "cik": cik,
            "accession": accession,
            "url": href,
            "updated": updated,
            "eight_k_items": high_risk,
            "priority": "CRITICAL" if (form.startswith("NT ") or form.endswith("/A") or high_risk) else "STANDARD",
        })
    return events


def sync_company_submissions(cik, ticker, ledger, max_10q=2, max_10k=1, download_dir=None):
    """Sync a specific company's recent 10-Q/10-K/8-K metadata & download primary HTML into raw cache."""
    cfg = load_runtime_config()
    cik_pad = str(cik).zfill(10)
    if cik_pad in set(cfg["_effective_exclude_ciks"]) or ticker.upper() in set(cfg["_effective_exclude_tickers"]):
        return []

    ua = cfg["sec_user_agent"]
    sub = json.loads(sec_get("https://data.sec.gov/submissions/CIK%s.json" % cik_pad, ua))
    ledger.upsert_entity(
        cik_pad, ticker, sub.get("name", ticker),
        exchange=",".join(sub.get("exchanges", []) or []),
        sic=str(sub.get("sic", "")),
    )

    recent = sub["filings"]["recent"]
    out = []
    q_cnt, k_cnt = 0, 0
    cik_int = str(int(cik_pad))
    dl_base = Path(download_dir or (ROOT / "data" / "raw_filings" / ticker.upper()))
    dl_base.mkdir(parents=True, exist_ok=True)

    for form, acc, fdate, rdate, doc, items in zip(
        recent["form"], recent["accessionNumber"], recent["filingDate"],
        recent["reportDate"], recent["primaryDocument"], recent.get("items", [""] * len(recent["form"]))
    ):
        take = False
        if form == "10-Q" and q_cnt < max_10q:
            take = True
            q_cnt += 1
        elif form == "10-K" and k_cnt < max_10k:
            take = True
            k_cnt += 1
        if not take:
            continue
        url = "https://www.sec.gov/Archives/edgar/data/%s/%s/%s" % (cik_int, acc.replace("-", ""), doc)
        local_path = dl_base / ("%s_%s_%s_%s" % (fdate, form, rdate, doc))
        if not local_path.exists():
            raw = sec_get(url, ua, sleep_s=0.3)
            local_path.write_bytes(raw)
        item_str = ",".join(items) if isinstance(items, list) else str(items or "")
        ledger.record_filing(acc, cik_pad, ticker, form, fdate, rdate, doc, url, str(local_path), item_str)
        out.append({"accession": acc, "form": form, "filing_date": fdate, "report_date": rdate, "local_path": str(local_path), "url": url})
        if q_cnt >= max_10q and k_cnt >= max_10k:
            break
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Kukulobo v2.0 Event-Driven EDGAR Poller")
    ap.add_argument("--once", action="store_true", help="Poll live EDGAR Atom feed once and print events")
    ap.add_argument("--daemon", action="store_true", help="Poll continuously on configured interval")
    args = ap.parse_args()
    cfg = load_runtime_config()
    if args.once or not args.daemon:
        ev = poll_live_edgar_feed()
        print("Live EDGAR events matched:", len(ev))
        for e in ev[:20]:
            print("  [%s] %s | %s (%s) | items=%s" % (e["priority"], e["form"], e["name"], e["cik"], e["eight_k_items"]))
    else:
        while True:
            try:
                ev = poll_live_edgar_feed()
                print("[%s] Polled %d events" % (time.strftime("%Y-%m-%d %H:%M:%S"), len(ev)))
            except Exception as exc:
                print("Poll error:", exc)
            time.sleep(cfg["poll_interval_seconds"])
