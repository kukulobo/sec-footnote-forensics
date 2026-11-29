#!/usr/bin/env python3
"""3-Stage Adversarial Verification Harness for Kukulobo v2.0.
Gate 1: Deterministic Raw-Filing Verifier (exact quote match, compliance, char limit, exclusions).
Gate 2: Rival Skeptic Agent ("Short-Seller / Auditor Red-Team") schema & runner.
Gate 3: Confidence-Gated Autonomy Router (SHADOW_LOG / AUTO_PUBLISH / APPROVAL_QUEUE / QUARANTINE).
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from db.ledger import load_runtime_config
from engine.local_triage import lmstudio_chat_json
from engine.note_diff import html_to_clean_lines

BANNED_TERMS = [
    "buy", "sell", "short", "price target", "fraud", "scam", "illegal",
    "ponzi", "bankrupt", "guaranteed return", "financial advice",
]


def x_weighted_len(text):
    """Approximate X weighted character count (astral emojis = 2)."""
    return sum(2 if ord(ch) > 0xFFFF else 1 for ch in text)


def normalize_ws(s):
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip().lower()


def run_deterministic_gate(evidence_packet, raw_filing_path=None):
    """Gate 1: Zero-LLM hard deterministic checks."""
    cfg = load_runtime_config()
    excl_tickers = set(cfg["_effective_exclude_tickers"])
    excl_ciks = set(cfg["_effective_exclude_ciks"])
    errors = []

    ticker = (evidence_packet.get("ticker") or "").upper()
    cik = str(evidence_packet.get("cik") or "").zfill(10)

    # 1. Private exclusion enforcement
    if ticker in excl_tickers or cik in excl_ciks:
        errors.append("EXCLUDED_ENTITY: %s (%s) is blocked by local exclusion rules" % (ticker, cik))

    # 2. Draft post compliance & character count checks
    drafts = evidence_packet.get("draft_posts") or []
    if not drafts:
        errors.append("NO_DRAFTS: evidence_packet.draft_posts is empty")
    for idx, post in enumerate(drafts, 1):
        wlen = x_weighted_len(post)
        if wlen > 280:
            errors.append("POST_%d_TOO_LONG: %d > 280 weighted chars" % (idx, wlen))
        for term in BANNED_TERMS:
            if re.search(r"\b" + re.escape(term) + r"\b", post, re.I):
                errors.append("POST_%d_BANNED_TERM: '%s'" % (idx, term))
        for et in excl_tickers:
            if re.search(r"\b" + re.escape(et) + r"\b", post, re.I):
                errors.append("POST_%d_EXCLUDED_TICKER: '%s'" % (idx, et))

    # 3. Verbatim quote check against raw primary filing
    quote = (evidence_packet.get("verbatim_quote") or "").strip()
    if not quote or len(quote) < 20:
        errors.append("QUOTE_MISSING: verbatim_quote must be >= 20 chars")
    elif raw_filing_path and Path(raw_filing_path).exists():
        p = Path(raw_filing_path)
        if p.suffix.lower() in (".htm", ".html"):
            txt_cache = p.with_suffix(".txt")
            if txt_cache.exists():
                raw_norm = normalize_ws(txt_cache.read_text(errors="ignore"))
            else:
                raw_norm = normalize_ws(" ".join(html_to_clean_lines(p)))
        else:
            raw_norm = normalize_ws(p.read_text(errors="ignore"))
        q_norm = normalize_ws(quote)
        # Allow minor ellipsis splits if quote uses "..."
        parts = [pt.strip() for pt in q_norm.split("...") if len(pt.strip()) >= 15]
        if not parts:
            parts = [q_norm]
        for pt in parts:
            if pt not in raw_norm:
                errors.append("QUOTE_NOT_VERBATIM: segment not found in raw primary filing (%s)" % pt[:60])
                break

    # 4. Require accounting caveat on off-BS / leverage claims
    if evidence_packet.get("pattern_type") in ("off_bs_surge", "circular_guarantee", "term_mismatch"):
        if not (evidence_packet.get("accounting_caveat") or "").strip():
            errors.append("MISSING_CAVEAT: off-balance-sheet claims must include an accounting_caveat")

    return {"pass": len(errors) == 0, "errors": errors}


def build_skeptic_prompt(evidence_packet, raw_excerpt):
    """Gate 2 prompt: Adversarial Skeptic incentivized to KILL flawed/misleading posts."""
    return (
        "You are an adversarial Big-4 forensic auditor and short-seller skeptic red-teaming an automated SEC filing post.\n"
        "Your ONLY job is to catch flaws and KILL the post if anything is inaccurate, double-counted, out of context, or misleading.\n"
        "Check:\n"
        "1. Do every dollar amount, unit (millions vs billions), and period (Q vs YTD vs FY) match the raw excerpt?\n"
        "2. Could any two numbers be double-counted (e.g., VIE leases already included in uncommenced leases)?\n"
        "3. Are undiscounted multi-year obligations fairly distinguished from on-balance-sheet debt?\n"
        "4. Does an offsetting disclosure in the excerpt neutralize the headline?\n"
        'Return STRICT JSON ONLY: {"verdict": "APPROVE"|"REVISE"|"KILL", "confidence": 0-100, "objections": [str], "summary": str}\n\n'
        "PROPOSED EVIDENCE PACKET:\n%s\n\nRAW PRIMARY FILING EXCERPT:\n%s"
        % (json.dumps(evidence_packet, indent=2), raw_excerpt[:4500])
    )


def run_skeptic_review(evidence_packet, raw_excerpt, precomputed_verdict=None):
    """Run Rival Skeptic via precomputed frontier review, LM Studio (e.g. Muse Glimmer 30B), Ollama, or safe cap."""
    if precomputed_verdict:
        return precomputed_verdict

    prompt = build_skeptic_prompt(evidence_packet, raw_excerpt)

    # 1. Try LM Studio local server first (supports independent cross-family skeptic via LOCAL_SKEPTIC_MODEL)
    skeptic_mdl = os.getenv("LOCAL_SKEPTIC_MODEL", "")
    try:
        lm_res = lmstudio_chat_json(prompt, model=skeptic_mdl, timeout=90)
        if lm_res and lm_res.get("verdict") in ("APPROVE", "REVISE", "KILL"):
            return lm_res
    except Exception:
        pass

    # 2. Try Ollama fallback
    base = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    mdl = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
    try:
        with urllib.request.urlopen(base + "/api/tags", timeout=2) as r:
            if r.status == 200:
                payload = json.dumps({
                    "model": mdl,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                }).encode("utf-8")
                req = urllib.request.Request(base + "/api/generate", data=payload, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    res = json.loads(body.get("response", "{}"))
                    res["engine"] = "ollama:" + mdl
                    return res
    except Exception:
        pass

    # 3. If no LLM skeptic is connected, NEVER auto-approve blindly — route to APPROVAL_QUEUE with 75 cap
    return {
        "verdict": "APPROVE",
        "confidence": 75,
        "objections": ["No live Skeptic LLM invoked; capped at 75 so post routes to human Approval Queue."],
        "summary": "Deterministic gate passed; awaiting Skeptic LLM or human approval.",
        "engine": "conservative_cap",
    }


def decide_route(det_result, skeptic_result, cfg=None, daily_posts_so_far=0):
    """Gate 3: Autonomy router enforcing Shadow Mode and progressive safety thresholds."""
    cfg = cfg or load_runtime_config()
    auto_cfg = cfg["autonomy"]
    env_auto = os.getenv("KUKULOBO_AUTO_PUBLISH", "false").lower() == "true"
    shadow_mode = (not env_auto) or auto_cfg.get("shadow_mode_default", True)

    if not det_result["pass"]:
        return "QUARANTINE"
    if skeptic_result.get("verdict") != "APPROVE":
        return "QUARANTINE"

    conf = int(skeptic_result.get("confidence", 0))
    min_auto = int(os.getenv("KUKULOBO_MIN_AUTO_CONFIDENCE", auto_cfg["min_auto_publish_confidence"]))
    min_q = int(auto_cfg["min_queue_confidence"])
    max_daily = int(os.getenv("KUKULOBO_MAX_DAILY_POSTS", auto_cfg["max_daily_posts"]))

    if conf < min_q:
        return "QUARANTINE"
    if shadow_mode:
        return "SHADOW_LOG"
    if conf >= min_auto and daily_posts_so_far < max_daily:
        return "AUTO_PUBLISH"
    return "APPROVAL_QUEUE"
