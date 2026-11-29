#!/usr/bin/env python3
"""Tier-1 Local Model Triage Adapter (Apple M4 32GB via Ollama / MLX) with deterministic fallback.
Runs 24/7 at $0 marginal token cost to filter 95%+ routine filings before escalating to Tier-2 Frontier Reasoning.
"""
import json
import os
import urllib.request


def ollama_available(base_url=None):
    url = (base_url or os.getenv("OLLAMA_URL", "http://localhost:11434")).rstrip("/") + "/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def triage_diff_local(ticker, form, diff_summary, xbrl_flags, model=None, base_url=None):
    """Classify & score a filing diff using local Ollama if available, else deterministic scoring."""
    base = (base_url or os.getenv("OLLAMA_URL", "http://localhost:11434")).rstrip("/")
    mdl = model or os.getenv("OLLAMA_MODEL", "qwen2.5:14b")

    if ollama_available(base):
        prompt = (
            "You are a Tier-1 SEC forensic triage classifier. Return strict JSON only: "
            '{"escalate_to_frontier": bool, "severity": 0-100, "primary_pattern": str, "one_line_reason": str}.\n'
            "Ticker: %s | Form: %s\nAdded high-signal sentences: %s\nSilently deleted sentences: %s\nXBRL flags: %s"
            % (ticker, form, json.dumps(diff_summary.get("added_high_signal", [])[:5]),
               json.dumps(diff_summary.get("silently_deleted", [])[:5]),
               json.dumps(xbrl_flags))
        )
        payload = json.dumps({"model": mdl, "prompt": prompt, "stream": False, "format": "json"}).encode("utf-8")
        req = urllib.request.Request(base + "/api/generate", data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(body.get("response", "{}"))
                parsed["engine"] = "ollama:" + mdl
                return parsed
        except Exception:
            pass

    # Deterministic fallback when Ollama isn't installed/running yet
    score = 30
    reasons = []
    n_add = len(diff_summary.get("added_high_signal", []))
    n_del = len(diff_summary.get("silently_deleted", []))
    if n_del > 0:
        score += min(30, n_del * 12)
        reasons.append("%d silently deleted footnote claims" % n_del)
    if n_add > 0:
        score += min(25, n_add * 8)
        reasons.append("%d new commitment/guarantee disclosures" % n_add)
    for f in xbrl_flags:
        score = max(score, f.get("severity", 60))
        reasons.append(f.get("code", "XBRL_FLAG"))
    score = min(98, score)
    return {
        "escalate_to_frontier": score >= 65,
        "severity": score,
        "primary_pattern": "silent_deletion" if n_del > 0 else ("xbrl_divergence" if xbrl_flags else "off_bs_surge"),
        "one_line_reason": "; ".join(reasons) or "Routine filing update",
        "engine": "deterministic_fallback",
    }
