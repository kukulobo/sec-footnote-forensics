#!/usr/bin/env python3
"""Graphical Systemic Counterparty & Off-Balance-Sheet Money-Loop Map (Wedge #1).
Generates BOTH:
  1. Interactive SVG Network Graph HTML (web/systemic_graph_live.html) with clickable node inspection
  2. Crisp 2x Retina 1200x675 X-ready PNG Snapshot (data/cards/ai_systemic_graph.png)
"""
import html
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHROME_BIN = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


# Verified primary SEC Q3 2026 / Q1 FY27 / Q2 FY27 Systemic AI Money-Loop Graph Dataset
AI_SYSTEMIC_NODES = [
    # Left Column: Public Tech Giants (Issuers with verified off-BS obligations)
    {"id": "GOOGL", "label": "GOOGL", "sub": "$1.18T Off-BS", "x": 145, "y": 148, "r": 36, "kind": "issuer", "color": "#38bdf8",
     "detail": "Alphabet Q3 2026 10-Q: $924.4B purchase contracts (6.2x YTD), $130.5B uncommenced leases, $75.7B DC backstops ($48B credit derivs + $10B Crux AI), $22.8B financial guarantees."},
    {"id": "META", "label": "META", "sub": "$870B Off-BS", "x": 145, "y": 246, "r": 34, "kind": "issuer", "color": "#818cf8",
     "detail": "Meta Q3 2026 10-Q: $355.7B uncommenced leases, $454.5B non-cancelable contracts, $41.5B unconsolidated VIE residual value guarantees ($0 booked liability), $10.8B restricted escrow."},
    {"id": "NVDA", "label": "NVDA", "sub": "$531B Off-BS", "x": 145, "y": 342, "r": 32, "kind": "issuer", "color": "#34d399",
     "detail": "Nvidia Q2 FY27 10-Q: $279B supply commitments (2.3x QoQ), $105B OpenAI/SB Energy Ohio credit guarantee, $65B cloud/AI cloud agreements, $45B uncommenced leases, $99B ecosystem equity."},
    {"id": "AMZN", "label": "AMZN", "sub": "$438B Off-BS", "x": 145, "y": 436, "r": 30, "kind": "issuer", "color": "#fbbf24",
     "detail": "Amazon Q3 2026 10-Q: $164.9B uncommenced leases, $273.4B P&E/purchase obligations, debt +163% YTD to $180.9B, -$61.8B 9M FCF, +$100B OpenAI & +$100B Anthropic multi-yr AWS expansions."},
    {"id": "ORCL", "label": "ORCL", "sub": "$322B Off-BS", "x": 145, "y": 524, "r": 29, "kind": "issuer", "color": "#fb7185",
     "detail": "Oracle Q1 FY27 10-Q: $288B uncommenced 15-19 yr data center leases vs. 84% of $664B RPO in 5 yrs; $125.3B debt vs $37.1B cash; $11.4B of $23.1B Q1 OCF from customer prepayments; $19.9B ATM stock."},
    {"id": "AVGO", "label": "AVGO", "sub": "$202B Off-BS", "x": 145, "y": 604, "r": 26, "kind": "issuer", "color": "#f472b6",
     "detail": "Broadcom Q3 FY26 10-Q: $126.8B purchase commitments (960x YTD), $29B AI XPV 5-yr lease backstop ('not material' FV), up to $42B contingent customer convertible notes."},

    # Center Column: Off-Balance-Sheet Vehicles, Credit Backstops & Power/Land Platforms
    {"id": "VIE_DC", "label": "Data Center VIEs", "sub": "LA ($27B) + TX ($14B)", "x": 545, "y": 175, "r": 30, "kind": "vehicle", "color": "#a78bfa",
     "detail": "Unconsolidated Special Purpose Entities / VIEs (Meta 20% stake + $41.5B RVGs; Alphabet Crux AI $10B + Blackstone $5B JV; 15-26 yr uncommenced DC leases)."},
    {"id": "SB_OHIO", "label": "SB Energy Ohio", "sub": "4.25 GW Campus", "x": 545, "y": 298, "r": 31, "kind": "vehicle", "color": "#34d399",
     "detail": "PORTS Technology Campus (Pike County, OH): 20-year leases for OpenAI exclusively hosting NVIDIA compute, backed by Nvidia's $105B credit guarantee (option for +3.8 GW)."},
    {"id": "DC_DEV", "label": "3rd-Party DC Lessors", "sub": "$984B Uncommenced", "x": 545, "y": 425, "r": 34, "kind": "vehicle", "color": "#f59e0b",
     "detail": "Third-party data center developers & SPEs using $984B of signed not-yet-commenced hyperscaler leases to raise project-finance & private-credit construction debt (Fed FSR Box 2.2)."},
    {"id": "AI_XPV", "label": "AI XPV & Credit SPVs", "sub": "$105B+ Backstops", "x": 545, "y": 555, "r": 29, "kind": "vehicle", "color": "#fb7185",
     "detail": "Broadcom AI XPV ($35B initial tranche, $29B backstop + $42B convertibles), Alphabet $48B data-center credit derivatives, and Nvidia $36B circular AI cloud agreements."},

    # Right Column: End-Demand / AI Model Labs & Systemic Financial Holders
    {"id": "OPENAI", "label": "OpenAI", "sub": "Mega-Commitments", "x": 965, "y": 225, "r": 36, "kind": "hub", "color": "#38bdf8",
     "detail": "Central demand hub across SEC footnotes: Nvidia $105B SB Energy Ohio guarantee, Amazon $138B AWS deal (+$100B Q1 2026), and major driver of cloud RPO backlogs."},
    {"id": "ANTHROPIC", "label": "Anthropic / Labs", "sub": "$100B+ Cloud Deals", "x": 965, "y": 370, "r": 31, "kind": "hub", "color": "#a78bfa",
     "detail": "AWS expanded Anthropic commitment by >$100B over 10 years (Q2 2026 10-Q); Alphabet & Broadcom backstop frontier lab compute clusters and equity tranches."},
    {"id": "BANKS", "label": "U.S. Banks & Credit", "sub": "~$1T Exposure (Fed)", "x": 965, "y": 525, "r": 34, "kind": "hub", "color": "#fb7185",
     "detail": "Fed Nov 2026 FSR (p. 25 & p. 36): Large U.S. bank holding companies carry ~$1T exposure to Big Tech, DC developers, SPEs & utilities; private credit/insurers hold subordinated tranches."},
]

AI_SYSTEMIC_EDGES = [
    ("GOOGL", "VIE_DC", "$75.7B backstops / JVs", 3.6, "#38bdf8"),
    ("GOOGL", "DC_DEV", "$130.5B leases", 3.2, "#38bdf8"),
    ("META", "VIE_DC", "$41.5B RVG ($0 booked)", 4.0, "#818cf8"),
    ("META", "DC_DEV", "$355.7B leases", 5.2, "#818cf8"),
    ("NVDA", "SB_OHIO", "$105B credit guarantee", 5.0, "#34d399"),
    ("NVDA", "AI_XPV", "$36B AI cloud loop", 2.8, "#34d399"),
    ("AMZN", "DC_DEV", "$164.9B leases", 3.8, "#fbbf24"),
    ("AMZN", "OPENAI", "$138B AWS deal", 3.8, "#fbbf24"),
    ("AMZN", "ANTHROPIC", ">$100B AWS deal", 3.4, "#fbbf24"),
    ("ORCL", "DC_DEV", "$288B 15–19yr leases", 5.0, "#fb7185"),
    ("AVGO", "AI_XPV", "$29B backstop + $42B conv", 3.6, "#f472b6"),
    ("SB_OHIO", "OPENAI", "20-yr exclusive NVDA compute", 4.6, "#34d399"),
    ("DC_DEV", "BANKS", "Project finance & SPE debt", 4.6, "#f59e0b"),
    ("VIE_DC", "BANKS", "Private credit & SPE bonds", 3.4, "#a78bfa"),
    ("AI_XPV", "ANTHROPIC", "Custom XPU / GPU leases", 3.4, "#fb7185"),
    ("DC_DEV", "OPENAI", "Multi-GW AI capacity", 3.2, "#f59e0b"),
]


def build_systemic_graph_html(interactive=True):
    node_map = {n["id"]: n for n in AI_SYSTEMIC_NODES}
    svg_edges = []
    for src, dst, lbl, width, color in AI_SYSTEMIC_EDGES:
        a, b = node_map[src], node_map[dst]
        mx = (a["x"] + b["x"]) / 2.0
        my = (a["y"] + b["y"]) / 2.0 - 10
        path_d = "M %.1f %.1f Q %.1f %.1f %.1f %.1f" % (a["x"], a["y"], mx, my, b["x"], b["y"])
        svg_edges.append(
            '<g class="edge" data-src="%s" data-dst="%s">'
            '<path d="%s" fill="none" stroke="%s" stroke-opacity="0.48" stroke-width="%.1f" />'
            '<text x="%.1f" y="%.1f" fill="#cbd5e1" font-size="10.5" font-weight="600" text-anchor="middle">%s</text>'
            '</g>' % (src, dst, path_d, color, width, mx, my - 3, html.escape(lbl))
        )

    svg_nodes = []
    for n in AI_SYSTEMIC_NODES:
        fill = "#0f172a"
        svg_nodes.append(
            '<g class="node" data-id="%s" style="cursor:pointer">'
            '<circle cx="%d" cy="%d" r="%d" fill="%s" stroke="%s" stroke-width="3" />'
            '<text x="%d" y="%d" fill="#ffffff" font-size="12.5" font-weight="800" text-anchor="middle">%s</text>'
            '<text x="%d" y="%d" fill="%s" font-size="10.5" font-weight="700" text-anchor="middle">%s</text>'
            '</g>' % (
                n["id"], n["x"], n["y"], n["r"], fill, n["color"],
                n["x"], n["y"] - 1, html.escape(n["label"]),
                n["x"], n["y"] + 14, n["color"], html.escape(n["sub"])
            )
        )

    interactive_panel = ""
    interactive_js = ""
    if interactive:
        interactive_panel = (
            '<div id="inspector" style="position:fixed;bottom:18px;left:50%;transform:translateX(-50%);'
            'width:1080px;background:rgba(15,23,42,0.95);border:1px solid rgba(245,158,11,0.45);'
            'border-radius:10px;padding:12px 18px;font-size:13.5px;color:#e2e8f0;display:flex;justify-content:space-between;align-items:center;">'
            '<span id="ins-text"><strong>Interactive Mode:</strong> Click any node above to isolate its SEC footnote obligations &amp; circular-financing links.</span>'
            '<button onclick="resetGraph()" style="background:#f59e0b;color:#0b1120;border:none;border-radius:6px;padding:5px 12px;font-weight:800;cursor:pointer;">Reset View</button>'
            '</div>'
        )
        interactive_js = """<script>
const details = %s;
const nodes = document.querySelectorAll('.node');
const edges = document.querySelectorAll('.edge');
function resetGraph() {
  nodes.forEach(n => n.style.opacity = '1');
  edges.forEach(e => e.style.opacity = '1');
  document.getElementById('ins-text').innerHTML = '<strong>Interactive Mode:</strong> Click any node above to isolate its SEC footnote obligations &amp; circular-financing links.';
}
nodes.forEach(n => n.addEventListener('click', () => {
  const id = n.dataset.id;
  const connected = new Set([id]);
  edges.forEach(e => {
    const hit = e.dataset.src === id || e.dataset.dst === id;
    e.style.opacity = hit ? '1' : '0.08';
    if (hit) { connected.add(e.dataset.src); connected.add(e.dataset.dst); }
  });
  nodes.forEach(m => m.style.opacity = connected.has(m.dataset.id) ? '1' : '0.18');
  document.getElementById('ins-text').innerHTML = '<strong>' + id + ':</strong> ' + details[id];
}));
</script>""" % json.dumps({n["id"]: n["detail"] for n in AI_SYSTEMIC_NODES})

    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Kukulobo — The $3.45T AI Off-Balance-Sheet Money-Loop Graph</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1200px; height: 675px; overflow: hidden; margin: 0 auto;
    background: radial-gradient(circle at 50%% 20%%, #172038 0%%, #080d1a 60%%, #050811 100%%);
    color: #f8fafc;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
    position: relative;
  }
  .hdr { position: absolute; top: 22px; left: 36px; right: 36px; display: flex; justify-content: space-between; align-items: flex-start; }
  .title { font-size: 26px; font-weight: 900; letter-spacing: -0.02em; }
  .sub { font-size: 13.5px; color: #94a3b8; margin-top: 3px; }
  .tag { color: #fbbf24; font-size: 12px; font-weight: 800; letter-spacing: 0.1em; border: 1px solid rgba(251,191,36,0.45); padding: 6px 12px; border-radius: 999px; background: rgba(251,191,36,0.08); }
  .cols { position: absolute; top: 88px; left: 0; right: 0; display: flex; justify-content: space-between; padding: 0 78px; font-size: 11px; font-weight: 800; letter-spacing: 0.12em; color: #64748b; text-transform: uppercase; }
  .ftr { position: absolute; bottom: 14px; left: 36px; right: 36px; display: flex; justify-content: space-between; font-size: 11.5px; color: #64748b; }
  .brand { color: #e2e8f0; font-weight: 800; letter-spacing: 0.08em; }
</style>
</head>
<body>
  <div class="hdr">
    <div>
      <div class="title">The $3.45T Off-Balance-Sheet AI Money Loop (6 SEC Issuers)</div>
      <div class="sub">Primary Q3 2026 / Q1–Q2 FY27 SEC 10-Q footnotes + Fed Nov 2026 FSR Box 2.2 • Undiscounted multi-year obligations vs. $611B debt</div>
    </div>
    <div class="tag">SYSTEMIC GRAPH • KUKULOBO</div>
  </div>
  <div class="cols">
    <span>1. Public Tech Issuers</span>
    <span>2. Off-BS Leases, VIEs &amp; Credit Backstops</span>
    <span>3. AI Labs &amp; Financial System</span>
  </div>
  <svg viewBox="0 0 1200 675" width="1200" height="675" xmlns="http://www.w3.org/2000/svg">
    %s
    %s
  </svg>
  %s
  %s
  %s
</body>
</html>""" % (
        "\n    ".join(svg_edges),
        "\n    ".join(svg_nodes),
        "" if interactive else '<div class="ftr"><span>Undiscounted nominal obligations (5–26+ yr terms) &amp; contingent guarantees; not directly comparable to discounted debt. Public filings only.</span><span class="brand">KUKULOBO • SEC FOOTNOTE WATCH</span></div>',
        interactive_panel,
        interactive_js,
    )


def render_systemic_graph():
    web_out = ROOT / "web" / "systemic_graph_live.html"
    web_out.parent.mkdir(parents=True, exist_ok=True)
    web_out.write_text(build_systemic_graph_html(interactive=True), encoding="utf-8")

    png_out = ROOT / "data" / "cards" / "ai_systemic_graph.png"
    png_html = png_out.with_suffix(".html")
    png_out.parent.mkdir(parents=True, exist_ok=True)
    png_html.write_text(build_systemic_graph_html(interactive=False), encoding="utf-8")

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
            "--screenshot=" + str(png_out),
            "file://" + str(png_html),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        png_ok = (res.returncode == 0 and png_out.exists() and png_out.stat().st_size > 10000)

    return {"interactive_html": str(web_out), "png_path": str(png_out) if png_ok else None, "png_rendered": png_ok}


if __name__ == "__main__":
    print(render_systemic_graph())
