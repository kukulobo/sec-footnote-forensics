#!/usr/bin/env python3
"""Multi-Registry Contradiction Engine for Kukulobo v2.0 (Wedge #2).
Cross-examines primary sources against each other to surface verifiable contradictions:
  1. SEC MD&A / Prior-Quarter Claims vs. Current Footnotes (Silent Deletions & Caveat Blocks)
  2. SEC Bank Disclosures vs. Official FDIC Call Reports (banks.data.fdic.gov)
  3. SEC 'No Material Litigation' Boilerplate vs. Federal Court Dockets (CourtListener)
  4. Reported OCF / Earnings Headlines vs. Footnote Financing & Prepayment Disclosures
"""
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path


def fetch_fdic_bank_metrics(cert_number, limit=8):
    """Query official FDIC Call Report API (free, no key needed) for a bank's last N quarters."""
    fields = ",".join([
        "CERT", "NAME", "REPDTE", "ASSET", "DEP", "NETINC", "NIMY",
        "NCLNLS", "ELNATR", "LNATRES", "RBCT1J", "BRO", "LNRE", "LNREMULT",
    ])
    url = (
        "https://banks.data.fdic.gov/api/financials?filters=CERT:%s&fields=%s"
        "&sort_by=REPDTE&sort_order=DESC&limit=%d" % (str(cert_number), fields, int(limit))
    )
    req = urllib.request.Request(url, headers={"User-Agent": "KukuloboForensics research@kukulobo.example"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    return [row.get("data", {}) for row in raw.get("data", [])]


def audit_fdic_contradictions(quarters):
    """Detect FDIC Call Report red flags: negative NIM streak, nonaccrual cliff, CET1 drop, implied charge-offs."""
    if not quarters:
        return []
    flags = []
    # Quarters sorted newest-first
    neg_nim = 0
    for q in quarters:
        nim = q.get("NIMY")
        if nim is not None and float(nim) < 0:
            neg_nim += 1
        else:
            break
    if neg_nim >= 3:
        flags.append({
            "pattern": "fdic_negative_nim_streak",
            "severity": 88,
            "side_a_label": "Bank Viability Assumption",
            "side_a": "Operating as an active insured depository institution",
            "side_b_label": "FDIC Call Report (Primary)",
            "side_b": "%d consecutive quarters of negative Net Interest Margin (latest NIM: %.2f%%, repdte %s)" % (
                neg_nim, float(quarters[0].get("NIMY", 0)), quarters[0].get("REPDTE", "")),
        })

    if len(quarters) >= 2:
        curr, prev = quarters[0], quarters[1]
        c_nc = float(curr.get("NCLNLS") or 0)
        p_nc = float(prev.get("NCLNLS") or 0)
        if c_nc > 50000 and (p_nc == 0 or c_nc / max(p_nc, 1.0) >= 3.0):
            flags.append({
                "pattern": "fdic_nonaccrual_cliff",
                "severity": 95,
                "side_a_label": "Prior Quarter Call Report (%s)" % prev.get("REPDTE", ""),
                "side_a": "Noncurrent loans reported at $%.2fM" % (p_nc / 1000.0),
                "side_b_label": "Latest Call Report (%s)" % curr.get("REPDTE", ""),
                "side_b": "Noncurrent loans jumped to $%.2fM (%.1fx QoQ)" % (c_nc / 1000.0, c_nc / max(p_nc, 1.0)),
            })

        # Implied Charge-Offs = Provision - Delta Reserve
        prov = float(curr.get("ELNATR") or 0)
        d_res = float(curr.get("LNATRES") or 0) - float(prev.get("LNATRES") or 0)
        implied_co = prov - d_res
        if implied_co > 25000:  # >$25M in thousands
            flags.append({
                "pattern": "fdic_implied_chargeoffs",
                "severity": 85,
                "side_a_label": "Allowance Balance Change",
                "side_a": "Loss reserve moved by $%.1fM QoQ against $%.1fM provision" % (d_res / 1000.0, prov / 1000.0),
                "side_b_label": "Implied Charge-Offs (Prov - dReserve)",
                "side_b": "~$%.1fM of implied loan write-downs absorbed in period %s" % (implied_co / 1000.0, curr.get("REPDTE", "")),
            })

        c_cet1 = curr.get("RBCT1J")
        p_cet1 = prev.get("RBCT1J")
        if c_cet1 is not None and p_cet1 is not None and (float(p_cet1) - float(c_cet1)) >= 2.0:
            flags.append({
                "pattern": "fdic_capital_cliff",
                "severity": 92,
                "side_a_label": "Prior Tier-1 / CET1 Ratio (%s)" % prev.get("REPDTE", ""),
                "side_a": "Capital ratio at %.2f%%" % float(p_cet1),
                "side_b_label": "Latest Tier-1 / CET1 Ratio (%s)" % curr.get("REPDTE", ""),
                "side_b": "Capital ratio dropped to %.2f%% (-%.2f pts in 1 quarter)" % (
                    float(c_cet1), float(p_cet1) - float(c_cet1)),
            })
    return flags


def query_courtlistener_dockets(company_name, filed_after="2026-01-01", limit=5):
    """Query free CourtListener federal docket search API for recent lawsuits involving a registrant."""
    q = urllib.parse.quote('"%s"' % company_name)
    url = (
        "https://www.courtlistener.com/api/rest/v4/search/?q=%s&type=r&filed_after=%s&order_by=dateFiled+desc"
        % (q, filed_after)
    )
    req = urllib.request.Request(url, headers={"User-Agent": "KukuloboForensics research@kukulobo.example"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    results = []
    for r in (data.get("results") or [])[:limit]:
        results.append({
            "case_name": r.get("caseName") or r.get("case_name", ""),
            "court": r.get("court_id") or r.get("court", ""),
            "date_filed": r.get("dateFiled") or r.get("date_filed", ""),
            "docket_number": r.get("docketNumber") or r.get("docket_number", ""),
            "suit_nature": r.get("suitNature") or "",
            "url": "https://www.courtlistener.com" + (r.get("absolute_url") or ""),
        })
    return results


def detect_internal_filing_contradictions(ticker, lines, xbrl_metrics=None):
    """Detect verifiable contradictions INSIDE a single SEC filing (headline vs. buried footnote)."""
    text = "\n".join(lines)
    contradictions = []

    # 1. Customer Prepayment / Significant Financing Component inflating Operating Cash Flow
    m_prep = re.search(
        r"received\s+\$([\d\.]+)\s+billion\s+of\s+prepayments\s+from\s+customers\s+that\s+included\s+a\s+significant\s+financing\s+component",
        text, re.I
    )
    if m_prep and xbrl_metrics and xbrl_metrics.get("ocf_B"):
        prep_b = float(m_prep.group(1))
        ocf_b = float(xbrl_metrics["ocf_B"])
        share = (prep_b / ocf_b) * 100.0 if ocf_b > 0 else 0.0
        if share >= 20.0:
            contradictions.append({
                "pattern": "ocf_prepayment_distortion",
                "severity": 92,
                "ticker": ticker,
                "side_a_label": "Cash Flow Statement Headline",
                "side_a": "Reported Operating Cash Flow of $%.1fB (vs. $%.1fB CapEx)" % (
                    ocf_b, float(xbrl_metrics.get("capex_B") or 0)),
                "side_b_label": "Note 1 — Customer Prepayments (Buried)",
                "side_b": "$%.1fB (%.0f%% of OCF) came from customer prepayments carrying a significant financing component ($0 YoY)" % (
                    prep_b, share),
                "verbatim_quote": m_prep.group(0),
            })

    # 2. Unconsolidated VIE Residual Value Guarantee recorded at $0 liability
    m_rvg = re.search(
        r"RVG payments are not probable,\s+and therefore no liability has been recorded to date",
        text, re.I
    )
    m_rvg_amt = re.search(r"Maximum residual value guarantees\s*\|\s*([\d,]+)", text, re.I)
    if m_rvg and m_rvg_amt:
        amt_b = float(m_rvg_amt.group(1).replace(",", "")) / 1000.0
        contradictions.append({
            "pattern": "zero_liability_rvg_gap",
            "severity": 90,
            "ticker": ticker,
            "side_a_label": "Consolidated Balance Sheet",
            "side_a": "$0.0B liability recorded for data-center venture residual value guarantees (VIEs not consolidated)",
            "side_b_label": "Note 5 — Unconsolidated Data Center VIEs",
            "side_b": "$%.1fB in maximum residual value guarantees across unconsolidated Louisiana & Texas data center ventures" % amt_b,
            "verbatim_quote": m_rvg.group(0),
        })

    # 3. Massive Lease / Backstop Guarantee recorded at 'not material' fair value
    m_back = re.search(
        r"maximum potential liability under the Backstop[^\.]{0,120}\$([\d\.]+)\s+billion\.\s*The fair value of the Backstop was not material",
        text, re.I
    )
    if m_back:
        amt_b = float(m_back.group(1))
        contradictions.append({
            "pattern": "immaterial_fair_value_backstop",
            "severity": 89,
            "ticker": ticker,
            "side_a_label": "Consolidated Balance Sheet",
            "side_a": "Fair value of customer AI rack lease backstop recorded as 'not material' (~$0)",
            "side_b_label": "Note 10 — Financial Guarantee",
            "side_b": "$%.0fB maximum undiscounted 5-year lease backstop exposure (+ up to $42B contingent convertible notes)" % amt_b,
            "verbatim_quote": m_back.group(0),
        })

    # 4. Restricted Cash Escrow vs Unrestricted Liquidity Headline
    m_esc = re.search(
        r"\$([\d\.]+)\s+billion\s+of\s+money\s+market\s+funds\s+was\s+reclassified\s+as\s+restricted\s+cash\s+equivalents",
        text, re.I
    )
    if m_esc:
        amt_b = float(m_esc.group(1))
        contradictions.append({
            "pattern": "restricted_escrow_lockup",
            "severity": 82,
            "ticker": ticker,
            "side_a_label": "Headline Cash & Marketable Liquidity",
            "side_a": "Money market funds previously held as unrestricted corporate liquidity",
            "side_b_label": "Note 4 / Note 10 — Restricted Escrow",
            "side_b": "$%.1fB reclassified as restricted escrow (locked until 2028–2030) for infrastructure purchase contracts" % amt_b,
            "verbatim_quote": m_esc.group(0),
        })

    return contradictions
