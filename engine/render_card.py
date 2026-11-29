#!/usr/bin/env python3
"""Editorial Forensic Evidence Card Renderer (HTML + 2x Retina PNG via headless Chrome).
Produces crisp 1200x675 X-optimized visual receipt cards backed by primary SEC quotes and bar metrics.
"""
import html
import subprocess
from pathlib import Path

CHROME_BIN = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def build_card_html(card_spec):
    """Build clean editorial HTML for a 1200x675 forensic evidence card."""
    ticker = html.escape(card_spec.get("ticker", "SEC"))
    form_badge = html.escape(card_spec.get("form_badge", "10-Q • SEC EDGAR"))
    note_ref = html.escape(card_spec.get("note_ref", "Primary Footnote"))
    headline = html.escape(card_spec.get("headline", ""))
    subhead = html.escape(card_spec.get("subhead", ""))
    quote = html.escape(card_spec.get("verbatim_quote", ""))
    caveat = html.escape(card_spec.get("caveat", "Source: Primary SEC EDGAR filing. Informational only, not financial advice."))
    bars = card_spec.get("bars", [])

    max_val = max((b["value"] for b in bars), default=1.0) or 1.0
    bars_html = []
    for b in bars[:5]:
        pct = max(4.0, min(100.0, (b["value"] / max_val) * 100.0))
        color = b.get("color", "#f59e0b")
        lbl = html.escape(b["label"])
        val_txt = html.escape(b["display"])
        bars_html.append(
            '<div class="bar-row">'
            '<div class="bar-meta"><span class="bar-label">%s</span><span class="bar-val">%s</span></div>'
            '<div class="bar-track"><div class="bar-fill" style="width:%.1f%%;background:%s;"></div></div>'
            '</div>' % (lbl, val_txt, pct, color)
        )

    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1200px; height: 675px; overflow: hidden;
    background: radial-gradient(circle at 85%% 15%%, #1e293b 0%%, #0b1120 55%%, #060913 100%%);
    color: #f8fafc;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", "Helvetica Neue", sans-serif;
    padding: 40px 48px 34px 48px;
    display: flex; flex-direction: column; justify-content: space-between;
  }
  .top { display: flex; justify-content: space-between; align-items: center; }
  .left-meta { display: flex; align-items: center; gap: 14px; }
  .ticker {
    background: #f59e0b; color: #0b1120; font-weight: 800; font-size: 20px;
    letter-spacing: 0.06em; padding: 6px 14px; border-radius: 6px;
  }
  .pill {
    border: 1px solid rgba(148,163,184,0.35); color: #cbd5e1;
    font-size: 14px; font-weight: 600; padding: 6px 12px; border-radius: 6px;
    letter-spacing: 0.03em;
  }
  .verified {
    color: #34d399; font-size: 13px; font-weight: 700; letter-spacing: 0.1em;
    border: 1px solid rgba(52,211,153,0.4); padding: 6px 12px; border-radius: 999px;
    background: rgba(16,185,129,0.08);
  }
  .hero { margin-top: 18px; }
  .headline { font-size: 34px; font-weight: 800; line-height: 1.15; letter-spacing: -0.02em; color: #ffffff; }
  .subhead { font-size: 17px; color: #94a3b8; margin-top: 8px; line-height: 1.35; }
  .grid { display: grid; grid-template-columns: 1.05fr 0.95fr; gap: 28px; margin-top: 22px; flex: 1; align-items: stretch; }
  .panel {
    background: rgba(15, 23, 42, 0.78);
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 12px; padding: 22px 24px;
    display: flex; flex-direction: column; justify-content: center;
  }
  .panel-title {
    font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.12em;
    color: #94a3b8; margin-bottom: 14px;
  }
  .bar-row { margin-bottom: 14px; }
  .bar-row:last-child { margin-bottom: 0; }
  .bar-meta { display: flex; justify-content: space-between; font-size: 15px; margin-bottom: 6px; }
  .bar-label { color: #e2e8f0; font-weight: 600; }
  .bar-val { color: #ffffff; font-weight: 800; font-variant-numeric: tabular-nums; }
  .bar-track { height: 12px; background: rgba(51,65,85,0.65); border-radius: 999px; overflow: hidden; }
  .bar-fill { height: 100%%; border-radius: 999px; }
  .quote-box {
    border-left: 4px solid #f59e0b; padding-left: 18px;
    font-family: "SF Mono", Menlo, ui-monospace, monospace;
    font-size: 14.5px; line-height: 1.55; color: #e2e8f0;
  }
  .quote-ref { margin-top: 14px; font-size: 13px; color: #fbbf24; font-weight: 600; }
  .footer {
    display: flex; justify-content: space-between; align-items: center;
    margin-top: 18px; padding-top: 14px; border-top: 1px solid rgba(148,163,184,0.18);
    font-size: 13px; color: #64748b;
  }
  .brand { color: #e2e8f0; font-weight: 800; letter-spacing: 0.08em; font-size: 14px; }
</style>
</head>
<body>
  <div>
    <div class="top">
      <div class="left-meta">
        <span class="ticker">%s</span>
        <span class="pill">%s</span>
        <span class="pill">%s</span>
      </div>
      <div class="verified">PRIMARY SEC FILING RECEIPT</div>
    </div>
    <div class="hero">
      <div class="headline">%s</div>
      <div class="subhead">%s</div>
    </div>
  </div>
  <div class="grid">
    <div class="panel">
      <div class="panel-title">Verified Footnote Numbers</div>
      %s
    </div>
    <div class="panel">
      <div class="panel-title">Verbatim Filing Excerpt</div>
      <div class="quote-box">&ldquo;%s&rdquo;</div>
      <div class="quote-ref">— %s (%s)</div>
    </div>
  </div>
  <div class="footer">
    <span>%s</span>
    <span class="brand">KUKULOBO • SEC FOOTNOTE WATCH</span>
  </div>
</body>
</html>""" % (
        ticker, form_badge, note_ref, headline, subhead,
        "\n".join(bars_html), quote, note_ref, form_badge, caveat
    )


def render_evidence_card(card_spec, out_png_path):
    """Write HTML and render 2x Retina PNG using headless Chrome (falls back to HTML-only if Chrome unavailable)."""
    out_png = Path(out_png_path)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out_html = out_png.with_suffix(".html")
    out_html.write_text(build_card_html(card_spec), encoding="utf-8")

    png_ok = False
    if CHROME_BIN.exists():
        cmd = [
            str(CHROME_BIN),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-crash-reporter",
            "--user-data-dir=/tmp/kukulobo-chrome-profile",
            "--hide-scrollbars",
            "--window-size=1200,675",
            "--force-device-scale-factor=2",
            "--screenshot=" + str(out_png),
            "file://" + str(out_html),
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
            png_ok = (res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 10000)
        except Exception:
            png_ok = False

    return {"html_path": str(out_html), "png_path": str(out_png) if png_ok else None, "png_rendered": png_ok}


def build_contradiction_card_html(spec):
    """Build dramatic split-screen 'Headline vs. Footnote' Contradiction Card (1200x675) for Wedge #2 daily X posts."""
    ticker = html.escape(spec.get("ticker", "SEC"))
    form_badge = html.escape(spec.get("form_badge", "10-Q • SEC EDGAR"))
    headline = html.escape(spec.get("headline", ""))
    side_a_lbl = html.escape(spec.get("side_a_label", "Headline / Prior Claim"))
    side_a_txt = html.escape(spec.get("side_a", ""))
    side_b_lbl = html.escape(spec.get("side_b_label", "Buried Footnote / Registry Reality"))
    side_b_txt = html.escape(spec.get("side_b", ""))
    quote = html.escape(spec.get("verbatim_quote", ""))
    caveat = html.escape(spec.get("caveat", "Primary regulatory filings only. Informational, not investment advice."))

    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1200px; height: 675px; overflow: hidden;
    background: radial-gradient(circle at 20%% 10%%, #1e1b2e 0%%, #0b1120 55%%, #060913 100%%);
    color: #f8fafc;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
    padding: 38px 46px 32px 46px;
    display: flex; flex-direction: column; justify-content: space-between;
  }
  .top { display: flex; justify-content: space-between; align-items: center; }
  .left-meta { display: flex; align-items: center; gap: 12px; }
  .ticker { background: #fb7185; color: #090d16; font-weight: 900; font-size: 20px; letter-spacing: 0.06em; padding: 6px 14px; border-radius: 6px; }
  .pill { border: 1px solid rgba(148,163,184,0.35); color: #cbd5e1; font-size: 14px; font-weight: 600; padding: 6px 12px; border-radius: 6px; }
  .badge { color: #fb7185; font-size: 13px; font-weight: 800; letter-spacing: 0.1em; border: 1px solid rgba(251,113,133,0.45); padding: 6px 14px; border-radius: 999px; background: rgba(251,113,133,0.10); }
  .headline { font-size: 33px; font-weight: 800; line-height: 1.15; letter-spacing: -0.02em; margin-top: 18px; }
  .split { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; margin-top: 22px; flex: 1; }
  .box { border-radius: 14px; padding: 24px 26px; display: flex; flex-direction: column; justify-content: space-between; }
  .box-a { background: rgba(15, 23, 42, 0.78); border: 1px solid rgba(148, 163, 184, 0.28); border-top: 4px solid #38bdf8; }
  .box-b { background: rgba(30, 15, 28, 0.78); border: 1px solid rgba(251, 113, 133, 0.35); border-top: 4px solid #fb7185; }
  .kicker { font-size: 12px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.12em; margin-bottom: 12px; }
  .k-a { color: #38bdf8; }
  .k-b { color: #fb7185; }
  .copy { font-size: 21px; font-weight: 700; line-height: 1.38; color: #f8fafc; }
  .receipt {
    margin-top: 16px; padding: 12px 14px; border-radius: 8px;
    background: rgba(2, 6, 23, 0.65); border-left: 3px solid #f59e0b;
    font-family: "SF Mono", Menlo, monospace; font-size: 13px; color: #cbd5e1; line-height: 1.45;
  }
  .footer { display: flex; justify-content: space-between; align-items: center; margin-top: 18px; padding-top: 14px; border-top: 1px solid rgba(148,163,184,0.18); font-size: 13px; color: #64748b; }
  .brand { color: #e2e8f0; font-weight: 800; letter-spacing: 0.08em; font-size: 14px; }
</style>
</head>
<body>
  <div>
    <div class="top">
      <div class="left-meta">
        <span class="ticker">%s</span>
        <span class="pill">%s</span>
      </div>
      <div class="badge">CONTRADICTION ALERT</div>
    </div>
    <div class="headline">%s</div>
  </div>
  <div class="split">
    <div class="box box-a">
      <div>
        <div class="kicker k-a">%s</div>
        <div class="copy">%s</div>
      </div>
      <div style="font-size:13px;color:#94a3b8;margin-top:14px;">What investors see on page 1</div>
    </div>
    <div class="box box-b">
      <div>
        <div class="kicker k-b">%s</div>
        <div class="copy">%s</div>
      </div>
      <div class="receipt">&ldquo;%s&rdquo;</div>
    </div>
  </div>
  <div class="footer">
    <span>%s</span>
    <span class="brand">KUKULOBO • FOOTNOTE CONTRADICTION ENGINE</span>
  </div>
</body>
</html>""" % (ticker, form_badge, headline, side_a_lbl, side_a_txt, side_b_lbl, side_b_txt, quote, caveat)


def render_contradiction_card(spec, out_png_path):
    """Write split-screen Contradiction Card HTML and render 2x Retina PNG via headless Chrome."""
    out_png = Path(out_png_path)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out_html = out_png.with_suffix(".html")
    out_html.write_text(build_contradiction_card_html(spec), encoding="utf-8")

    png_ok = False
    if CHROME_BIN.exists():
        cmd = [
            str(CHROME_BIN),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-crash-reporter",
            "--user-data-dir=/tmp/kukulobo-chrome-profile",
            "--hide-scrollbars",
            "--window-size=1200,675",
            "--force-device-scale-factor=2",
            "--screenshot=" + str(out_png),
            "file://" + str(out_html),
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
            png_ok = (res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 10000)
        except Exception:
            png_ok = False
    return {"html_path": str(out_html), "png_path": str(out_png) if png_ok else None, "png_rendered": png_ok}
