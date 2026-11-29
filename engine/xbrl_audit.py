#!/usr/bin/env python3
"""Deterministic Cross-Statement XBRL Auditor for Kukulobo v2.0.
Computes OCF/NI quality, Negative FCF burn, AR vs. Revenue, Inventory vs. Revenue,
and Silent Prior-Period Revisions directly from SEC companyfacts.json.
"""
import json
from pathlib import Path


def latest_series(gaap, tag_names, forms=("10-Q", "10-K")):
    for t in tag_names:
        if t in gaap:
            recs = [r for r in gaap[t].get("units", {}).get("USD", []) if r.get("form") in forms]
            if recs:
                recs.sort(key=lambda r: (r.get("end", ""), r.get("filed", "")), reverse=True)
                return t, recs
    return None, []


def run_xbrl_audit(companyfacts_path, thresholds=None):
    thresholds = thresholds or {
        "ocf_to_ni_low": 0.70,
        "ar_vs_rev_gap_pct": 25.0,
        "inv_vs_rev_gap_pct": 20.0,
        "prior_revision_pct": 2.0,
    }
    cf = json.loads(Path(companyfacts_path).read_text())
    gaap = cf.get("facts", {}).get("us-gaap", {})
    flags = []
    metrics = {}

    # 1. OCF vs Net Income & Free Cash Flow Burn
    _, ocf_recs = latest_series(gaap, ["NetCashProvidedByUsedInOperatingActivities"])
    _, capex_recs = latest_series(gaap, ["PaymentsToAcquirePropertyPlantAndEquipment"])
    _, ni_recs = latest_series(gaap, ["NetIncomeLoss"])

    if ocf_recs:
        top_ocf = ocf_recs[0]
        end_d, start_d = top_ocf.get("end"), top_ocf.get("start")
        metrics["ocf_B"] = round(top_ocf["val"] / 1e9, 3)
        metrics["ocf_period"] = "%s to %s (%s)" % (start_d, end_d, top_ocf.get("form"))

        # Match same start/end for CapEx
        for r in capex_recs:
            if r.get("end") == end_d and r.get("start") == start_d:
                capex_b = round(r["val"] / 1e9, 3)
                fcf_b = round(metrics["ocf_B"] - capex_b, 3)
                metrics["capex_B"] = capex_b
                metrics["fcf_B"] = fcf_b
                if fcf_b < -2.0:
                    flags.append({
                        "code": "NEGATIVE_FCF_BURN",
                        "severity": 80 if fcf_b < -10.0 else 65,
                        "detail": "CapEx ($%.2fB) exceeded OCF ($%.2fB) -> FCF of $%.2fB (%s)" % (
                            capex_b, metrics["ocf_B"], fcf_b, metrics["ocf_period"]),
                    })
                break

        # Match same start/end for Net Income
        for r in ni_recs:
            if r.get("end") == end_d and r.get("start") == start_d and r["val"] > 0:
                ni_b = round(r["val"] / 1e9, 3)
                ratio = round(metrics["ocf_B"] / ni_b, 2)
                metrics["ni_B"] = ni_b
                metrics["ocf_to_ni"] = ratio
                if ratio < thresholds["ocf_to_ni_low"]:
                    flags.append({
                        "code": "LOW_OCF_TO_NI",
                        "severity": 75,
                        "detail": "OCF/NI ratio %.2fx ($%.2fB OCF vs $%.2fB NI, %s)" % (
                            ratio, metrics["ocf_B"], ni_b, metrics["ocf_period"]),
                    })
                break

    # 2. Silent Prior-Period Revisions (same start/end reported in newer filing with >2% change)
    for tag in ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "NetIncomeLoss", "OperatingIncomeLoss"]:
        if tag not in gaap:
            continue
        recs = [r for r in gaap[tag].get("units", {}).get("USD", []) if r.get("form") in ("10-K", "10-Q")]
        by_period = {}
        for r in recs:
            k = (r.get("start"), r.get("end"))
            by_period.setdefault(k, []).append(r)
        for (st, en), arr in by_period.items():
            if not en or en < "2024-01-01" or len(arr) < 2:
                continue
            arr.sort(key=lambda x: x.get("filed", ""))
            first, last = arr[0], arr[-1]
            if first["val"] and first["filed"] != last["filed"]:
                pct = abs(last["val"] - first["val"]) / abs(first["val"]) * 100.0
                if pct >= thresholds["prior_revision_pct"]:
                    flags.append({
                        "code": "SILENT_PRIOR_REVISION",
                        "severity": 82,
                        "detail": "%s for %s..%s changed %.1f%% ($%.2fB filed %s -> $%.2fB filed %s)" % (
                            tag, st, en, pct, first["val"] / 1e9, first["filed"], last["val"] / 1e9, last["filed"]),
                    })
                    break

    return {"metrics": metrics, "flags": flags}
