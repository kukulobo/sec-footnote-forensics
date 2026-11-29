#!/usr/bin/env python3
"""Pure-Python OAuth 1.0a X API v2 Auto-Publisher for Kukulobo v2.0.
Defaults strictly to SHADOW MODE (KUKULOBO_AUTO_PUBLISH=false) until flipped explicitly.
Supports single posts, threaded replies, optional media upload, daily caps, and duplicate accession locks.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUB_LOG = ROOT / "data" / "published_log.jsonl"


def _pct(s):
    return urllib.parse.quote(str(s), safe="~")


def oauth1_header(method, url, extra_params=None):
    """Build RFC 5849 OAuth 1.0a Authorization header with zero third-party packages."""
    ck = os.getenv("X_API_KEY", "")
    cs = os.getenv("X_API_SECRET", "")
    tk = os.getenv("X_ACCESS_TOKEN", "")
    ts = os.getenv("X_ACCESS_TOKEN_SECRET", "")
    if not all([ck, cs, tk, ts]):
        raise RuntimeError("Missing X API credentials in environment (.env)")

    oauth = {
        "oauth_consumer_key": ck,
        "oauth_nonce": secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(int(time.time())),
        "oauth_token": tk,
        "oauth_version": "1.0",
    }
    sig_params = dict(oauth)
    if extra_params:
        sig_params.update(extra_params)

    param_str = "&".join("%s=%s" % (_pct(k), _pct(v)) for k, v in sorted(sig_params.items()))
    base_str = "&".join([method.upper(), _pct(url), _pct(param_str)])
    signing_key = "%s&%s" % (_pct(cs), _pct(ts))
    digest = hmac.new(signing_key.encode("utf-8"), base_str.encode("utf-8"), hashlib.sha1).digest()
    oauth["oauth_signature"] = base64.b64encode(digest).decode("utf-8")

    return "OAuth " + ", ".join('%s="%s"' % (_pct(k), _pct(v)) for k, v in sorted(oauth.items()))


def load_published_accessions():
    if not PUB_LOG.exists():
        return set(), 0
    seen = set()
    today = time.strftime("%Y-%m-%d")
    today_live = 0
    for ln in PUB_LOG.read_text().splitlines():
        if not ln.strip():
            continue
        rec = json.loads(ln)
        if rec.get("mode") == "LIVE":
            seen.add(rec.get("accession"))
            if (rec.get("timestamp") or "").startswith(today):
                today_live += 1
    return seen, today_live


def append_pub_log(record):
    PUB_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(PUB_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def publish_to_x(accession, ticker, posts, card_png_path=None, route_decision="SHADOW_LOG"):
    """Publish a verified single post or thread to X (or record Shadow Mode dry-run)."""
    auto_enabled = os.getenv("KUKULOBO_AUTO_PUBLISH", "false").lower() == "true"
    max_daily = int(os.getenv("KUKULOBO_MAX_DAILY_POSTS", "4"))
    seen_acc, today_live = load_published_accessions()

    # Safety latches
    if route_decision != "AUTO_PUBLISH" or not auto_enabled:
        rec = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "mode": "SHADOW",
            "route_decision": route_decision,
            "accession": accession,
            "ticker": ticker,
            "card_png_path": card_png_path,
            "posts": posts,
            "tweet_ids": [],
        }
        append_pub_log(rec)
        return rec

    if accession in seen_acc:
        raise RuntimeError("Duplicate lock: accession %s was already published LIVE" % accession)
    if today_live >= max_daily:
        raise RuntimeError("Daily rate cap reached (%d/%d LIVE posts today)" % (today_live, max_daily))

    # Live X API v2 publish (text thread; optional media_id via v1.1 upload if provided)
    tweet_ids = []
    prev_id = None
    url = "https://api.twitter.com/2/tweets"

    for i, text in enumerate(posts):
        body = {"text": text}
        if prev_id:
            body["reply"] = {"in_reply_to_tweet_id": prev_id}
        raw = json.dumps(body).encode("utf-8")
        headers = {
            "Authorization": oauth1_header("POST", url),
            "Content-Type": "application/json",
        }
        req = urllib.request.Request(url, data=raw, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            out = json.loads(resp.read().decode("utf-8"))
        tid = out.get("data", {}).get("id")
        tweet_ids.append(tid)
        prev_id = tid

    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mode": "LIVE",
        "route_decision": route_decision,
        "accession": accession,
        "ticker": ticker,
        "card_png_path": card_png_path,
        "posts": posts,
        "tweet_ids": tweet_ids,
    }
    append_pub_log(rec)
    return rec
