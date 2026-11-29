#!/usr/bin/env python3
"""Tier-1 Local Model Triage Adapter for Kukulobo v2.0.
Priority order:
  1. LM Studio Local Server (OpenAI-compatible http://localhost:1234/v1) — ideal for Apple Silicon MLX/GGUF
     (e.g., Ornith 1.5 9B daytime / Qwen3.8-27B overnight)
  2. Ollama Local Server (http://localhost:11434)
  3. Deterministic heuristic fallback ($0, works offline when no local server is running)
"""
import json
import os
import re
import urllib.request


def _extract_json_block(text):
    text = (text or "").strip()
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r"\{[\s\S]*\}", text)
        if m:
            return json.loads(m.group(0))
        raise


def detect_lmstudio(base_url=None):
    """Return list of loaded model IDs from LM Studio /v1/models, or [] if unavailable."""
    base = (base_url or os.getenv("LMSTUDIO_URL", "http://localhost:1234/v1")).rstrip("/")
    try:
        with urllib.request.urlopen(base + "/models", timeout=2) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return [m.get("id") for m in data.get("data", []) if m.get("id")]
    except Exception:
        return []
    return []


def lmstudio_chat_json(prompt, model=None, base_url=None, system_prompt=None, timeout=60):
    """Send a JSON-oriented prompt to LM Studio's OpenAI-compatible /v1/chat/completions endpoint."""
    base = (base_url or os.getenv("LMSTUDIO_URL", "http://localhost:1234/v1")).rstrip("/")
    loaded = detect_lmstudio(base)
    if not loaded:
        return None

    chosen = (model or "").strip()
    if chosen and chosen not in loaded:
        # Substring match (e.g., "qwen3.8" matches "mlx-community/Qwen3.8-27B-4bit")
        matches = [m for m in loaded if chosen.lower() in m.lower()]
        chosen = matches[0] if matches else loaded[0]
    elif not chosen:
        chosen = loaded[0]

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload = json.dumps({
        "model": chosen,
        "messages": messages,
        "temperature": 0.1,
    }).encode("utf-8")
    req = urllib.request.Request(
        base + "/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json", "Authorization": "Bearer lm-studio"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    content = body["choices"][0]["message"]["content"]
    parsed = _extract_json_block(content)
    parsed["engine"] = "lmstudio:" + chosen
    return parsed


def ollama_available(base_url=None):
    url = (base_url or os.getenv("OLLAMA_URL", "http://localhost:11434")).rstrip("/") + "/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def triage_diff_local(ticker, form, diff_summary, xbrl_flags, model=None, base_url=None):
    """Classify & score a filing diff using LM Studio first, then Ollama, then deterministic fallback."""
    prompt = (
        "You are a Tier-1 SEC forensic triage classifier. Return strict JSON only (no markdown): "
        '{"escalate_to_frontier": bool, "severity": 0-100, "primary_pattern": str, "one_line_reason": str}.\n'
        "Ticker: %s | Form: %s\nAdded high-signal sentences: %s\nSilently deleted sentences: %s\nXBRL flags: %s"
        % (ticker, form, json.dumps(diff_summary.get("added_high_signal", [])[:5]),
           json.dumps(diff_summary.get("silently_deleted", [])[:5]),
           json.dumps(xbrl_flags))
    )

    # 1. Try LM Studio OpenAI-compatible local server first
    triage_mdl = model or os.getenv("LOCAL_TRIAGE_MODEL", "")
    try:
        lm_res = lmstudio_chat_json(prompt, model=triage_mdl, base_url=base_url)
        if lm_res:
            return lm_res
    except Exception:
        pass

    # 2. Fallback to Ollama if running
    o_base = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    o_mdl = model or os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
    if ollama_available(o_base):
        payload = json.dumps({"model": o_mdl, "prompt": prompt, "stream": False, "format": "json"}).encode("utf-8")
        req = urllib.request.Request(o_base + "/api/generate", data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(body.get("response", "{}"))
                parsed["engine"] = "ollama:" + o_mdl
                return parsed
        except Exception:
            pass

    # 3. Deterministic fallback when no local server is active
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
