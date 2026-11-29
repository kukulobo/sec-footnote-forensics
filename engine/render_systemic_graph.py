#!/usr/bin/env python3
"""Graphical Systemic Counterparty & Off-Balance-Sheet Money-Loop Map (Wedge #1).
Uses sleek rounded node cards, cubic Bezier Sankey-style curves, and pill-backed edge labels
for zero text collision across both interactive web HTML and 2x Retina 1200x675 X PNG export.
"""
import html
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHROME_BIN = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

# Columns: Col 1 (x=42, w=178), Col 2 (x=495, w=210), Col 3 (x=968, w=190)
AI_SYSTEMIC_NODES = [
    # Column 1: Public Tech Issuers
    {"id": "GOOGL", "label": "GOOGL", "sub": "$1.18T Off-BS", "x": 42, "y": 124, "w": 178, "h": 58, "color": "#38bdf8",
     "detail": "Alphabet Q3 2026 10-Q: $924.4B purchase contracts (6.2x YTD), $130.5B uncommenced leases, $75.7B DC backstops ($48B credit derivs + $10B Crux AI), $22.8B financial guarantees."},
    {"id": "META", "label": "META", "sub": "$870B Off-BS", "x": 42, "y": 208, "w": 178, "h": 58, "color": "#818cf8",
     "detail": "Meta Q3 2026 10-Q: $355.7B uncommenced leases, $454.5B non-cancelable contracts, $41.5B unconsolidated VIE residual value guarantees ($0 booked liability), $10.8B restricted escrow."},
    {"id": "NVDA", "label": "NVDA", "sub": "$531B Off-BS", "x": 42, "y": 292, "w": 178, "h": 58, "color": "#34d399",
     "detail": "Nvidia Q2 FY27 10-Q: $279B supply commitments (2.3x QoQ), $105B OpenAI/SB Energy Ohio credit guarantee, $65B cloud/AI cloud agreements, $45B uncommenced leases, $99B ecosystem equity."},
    {"id": "AMZN", "label": "AMZN", "sub": "$438B Off-BS", "x": 42, "y": 376, "w": 178, "h": 58, "color": "#fbbf24",
     "detail": "Amazon Q3 2026 10-Q: $164.9B uncommenced leases, $273.4B P&E/purchase obligations, debt +163% YTD to $180.9B, -$61.8B 9M FCF, +$100B OpenAI & +$100B Anthropic multi-yr AWS expansions."},
    {"id": "ORCL", "label": "ORCL", "sub": "$322B Off-BS", "x": 42, "y": 460, "w": 178, "h": 58, "color": "#fb7185",
     "detail": "Oracle Q1 FY27 10-Q: $288B uncommenced 15-19 yr data center leases vs. 84% of $664B RPO in 5 yrs; $125.3B debt vs $37.1B cash; $11.4B of $23.1B Q1 OCF from customer prepayments; $19.9B ATM stock."},
    {"id": "AVGO", "label": "AVGO", "sub": "$202B Off-BS", "x": 42, "y": 544, "w": 178, "h": 58, "color": "#f472b6",
     "detail": "Broadcom Q3 FY26 10-Q: $126.8B purchase commitments (960x YTD), $29B AI XPV 5-yr lease backstop ('not material' FV), up to $42B contingent customer convertible notes."},

    # Column 2: Off-Balance-Sheet Vehicles, Credit Backstops & Lessors
    {"id": "VIE_DC", "label": "Data Center VIEs", "sub": "LA ($27B) + TX ($14B)", "x": 495, "y": 146, "w": 210, "h": 64, "color": "#a78bfa",
     "detail": "Unconsolidated Special Purpose Entities / VIEs (Meta 20% stake + $41.5B RVGs; Alphabet Crux AI $10B + Blackstone $5B JV; 15-26 yr uncommenced DC leases)."},
    {"id": "SB_OHIO", "label": "SB Energy Ohio", "sub": "4.25 GW AI Campus", "x": 495, "y": 266, "w": 210, "h": 64, "color": "#34d399",
     "detail": "PORTS Technology Campus (Pike County, OH): 20-year leases for OpenAI exclusively hosting NVIDIA compute, backed by Nvidia's $105B credit guarantee (option for +3.8 GW)."},
    {"id": "DC_DEV", "label": "3rd-Party DC Lessors", "sub": "$984B Uncommenced", "x": 495, "y": 386, "w": 210, "h": 64, "color": "#f59e0b",
     "detail": "Third-party data center developers & SPEs using $984B of signed not-yet-commenced hyperscaler leases to raise project-finance & private-credit construction debt (Fed FSR Box 2.2)."},
    {"id": "AI_XPV", "label": "AI XPV & Credit SPVs", "sub": "$105B+ Backstops", "x": 495, "y": 506, "w": 210, "h": 64, "color": "#fb7185",
     "detail": "Broadcom AI XPV ($35B initial tranche, $29B backstop + $42B convertibles), Alphabet $48B data-center credit derivatives, and Nvidia $36B circular AI cloud agreements."},

    # Column 3: Frontier AI Demand Hubs & Systemic Financial Holders
    {"id": "OPENAI", "label": "OpenAI", "sub": "$240B+ Linked Deals", "x": 968, "y": 182, "w": 190, "h": 66, "color": "#38bdf8",
     "detail": "Central demand hub across SEC footnotes: Nvidia $105B SB Energy Ohio guarantee, Amazon $138B AWS deal (+$100B Q1 2026), and major driver of cloud RPO backlogs."},
    {"id": "ANTHROPIC", "label": "Anthropic / Labs", "sub": "$100B+ Cloud Deals", "x": 968, "y": 334, "w": 190, "h": 66, "color": "#a78bfa",
     "detail": "AWS expanded Anthropic commitment by >$100B over 10 years (Q2 2026 10-Q); Alphabet & Broadcom backstop frontier lab compute clusters and equity tranches."},
    {"id": "BANKS", "label": "U.S. Banks & Credit", "sub": "~$1T Exposure (Fed)", "x": 968, "y": 486, "w": 190, "h": 66, "color": "#fb7185",
     "detail": "Fed Nov 2026 FSR (p. 25 & p. 36): Large U.S. bank holding companies carry ~$1T exposure to Big Tech, DC developers, SPEs & utilities; private credit/insurers hold subordinated tranches."},
]

# Each edge: (src, dst, label, width, color, label_x, label_y) — cleanly separated in left (355) & right (836) gutters
AI_SYSTEMIC_EDGES = [
    ("GOOGL", "VIE_DC", "$75.7B DC backstops", 3.4, "#38bdf8", 355, 146),
    ("GOOGL", "DC_DEV", "$130.5B uncomm. leases", 2.6, "#38bdf8", 355, 178),
    ("META", "VIE_DC", "$41.5B RVG ($0 booked)", 3.8, "#818cf8", 355, 212),
    ("META", "DC_DEV", "$355.7B uncomm. leases", 5.0, "#818cf8", 355, 246),
    ("NVDA", "SB_OHIO", "$105B credit guarantee", 4.8, "#34d399", 355, 296),
    ("NVDA", "AI_XPV", "$36B AI cloud loop", 2.6, "#34d399", 355, 344),
    ("AMZN", "DC_DEV", "$164.9B leases (+$238B lab deals)", 3.8, "#fbbf24", 355, 408),
    ("ORCL", "DC_DEV", "$288B 15–19yr leases", 4.8, "#fb7185", 355, 464),
    ("AVGO", "AI_XPV", "$29B backstop + $42B conv", 3.6, "#f472b6", 355, 558),

    ("VIE_DC", "BANKS", "Private credit & SPE bonds", 3.2, "#a78bfa", 836, 200),
    ("SB_OHIO", "OPENAI", "20-yr exclusive NVDA compute", 4.6, "#34d399", 836, 250),
    ("DC_DEV", "OPENAI", "Multi-GW AI lease capacity", 3.2, "#f59e0b", 836, 316),
    ("DC_DEV", "ANTHROPIC", "Hyperscaler cloud capacity", 3.0, "#fbbf24", 836, 384),
    ("DC_DEV", "BANKS", "Project finance & SPE debt", 4.6, "#f59e0b", 836, 462),
    ("AI_XPV", "ANTHROPIC", "Custom XPU / GPU leases", 3.2, "#fb7185", 836, 514),
    ("AI_XPV", "BANKS", "Subordinated credit tranches", 2.8, "#f472b6", 836, 558),
]


def build_systemic_graph_html(interactive=True):
    node_map = {n["id"]: n for n in AI_SYSTEMIC_NODES}
    svg_edges = []
    svg_labels = []

    for src, dst, lbl, width, color, lx, ly in AI_SYSTEMIC_EDGES:
        a, b = node_map[src], node_map[dst]
        x1, y1 = a["x"] + a["w"], a["y"] + a["h"] / 2.0
        x2, y2 = b["x"], b["y"] + b["h"] / 2.0
        dx = (x2 - x1) * 0.45
        path_d = "M %.1f %.1f C %.1f %.1f %.1f %.1f %.1f %.1f" % (x1, y1, x1 + dx, y1, x2 - dx, y2, x2, y2)
        svg_edges.append(
            '<g class="edge" data-src="%s" data-dst="%s">'
            '<path d="%s" fill="none" stroke="%s" stroke-opacity="0.45" stroke-width="%.1f" />'
            '</g>' % (src, dst, path_d, color, width)
        )
        pill_w = max(118, len(lbl) * 6.5 + 16)
        svg_labels.append(
            '<g class="edge-lbl" data-src="%s" data-dst="%s">'
            '<rect x="%.1f" y="%.1f" width="%.1f" height="20" rx="5" fill="#091020" fill-opacity="0.92" stroke="%s" stroke-opacity="0.4" stroke-width="1" />'
            '<text x="%.1f" y="%.1f" fill="#e2e8f0" font-size="10.5" font-weight="600" text-anchor="middle">%s</text>'
            '</g>' % (src, dst, lx - pill_w / 2.0, ly - 13, pill_w, color, lx, ly + 1, html.escape(lbl))
        )

    svg_nodes = []
    for n in AI_SYSTEMIC_NODES:
        cx = n["x"] + n["w"] / 2.0
        cy = n["y"] + n["h"] / 2.0
        svg_nodes.append(
            '<g class="node" data-id="%s" style="cursor:pointer">'
            '<rect x="%d" y="%d" width="%d" height="%d" rx="10" fill="#0f172a" stroke="%s" stroke-width="2.2" />'
            '<rect x="%d" y="%d" width="5" height="%d" rx="2" fill="%s" />'
            '<text x="%.1f" y="%.1f" fill="#ffffff" font-size="14" font-weight="800" text-anchor="middle">%s</text>'
            '<text x="%.1f" y="%.1f" fill="%s" font-size="11.5" font-weight="700" text-anchor="middle">%s</text>'
            '</g>' % (
                n["id"], n["x"], n["y"], n["w"], n["h"], n["color"],
                n["x"], n["y"], n["h"], n["color"],
                cx + 2, cy - 3, html.escape(n["label"]),
                cx + 2, cy + 15, n["color"], html.escape(n["sub"])
            )
        )

    interactive_panel = ""
    interactive_js = ""
    if interactive:
        interactive_panel = (
            '<div id="inspector" style="position:fixed;bottom:14px;left:50%;transform:translateX(-50%);'
            'width:1116px;background:rgba(15,23,42,0.96);border:1px solid rgba(245,158,11,0.45);'
            'border-radius:10px;padding:10px 16px;font-size:13px;color:#e2e8f0;display:flex;justify-content:space-between;align-items:center;">'
            '<span id="ins-text"><strong>Interactive Mode:</strong> Click any node to isolate its SEC footnote obligations &amp; circular-financing links.</span>'
            '<button onclick="resetGraph()" style="background:#f59e0b;color:#0b1120;border:none;border-radius:6px;padding:5px 12px;font-weight:800;cursor:pointer;">Reset</button>'
            '</div>'
        )
        interactive_js = """<script>
const details = %s;
const nodes = document.querySelectorAll('.node');
const edges = document.querySelectorAll('.edge, .edge-lbl');
function resetGraph() {
  nodes.forEach(n => n.style.opacity = '1');
  edges.forEach(e => e.style.opacity = '1');
  document.getElementById('ins-text').innerHTML = '<strong>Interactive Mode:</strong> Click any node to isolate its SEC footnote obligations &amp; circular-financing links.';
}
nodes.forEach(n => n.addEventListener('click', () => {
  const id = n.dataset.id;
  const connected = new Set([id]);
  edges.forEach(e => {
    const hit = e.dataset.src === id || e.dataset.dst === id;
    e.style.opacity = hit ? '1' : '0.07';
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
  .hdr { position: absolute; top: 20px; left: 42px; right: 42px; display: flex; justify-content: space-between; align-items: flex-start; }
  .title { font-size: 25px; font-weight: 900; letter-spacing: -0.02em; }
  .sub { font-size: 13px; color: #94a3b8; margin-top: 3px; }
  .tag { color: #fbbf24; font-size: 11.5px; font-weight: 800; letter-spacing: 0.1em; border: 1px solid rgba(251,191,36,0.45); padding: 6px 12px; border-radius: 999px; background: rgba(251,191,36,0.08); }
  .cols { position: absolute; top: 92px; left: 42px; right: 42px; display: flex; justify-content: space-between; font-size: 11px; font-weight: 800; letter-spacing: 0.12em; color: #64748b; text-transform: uppercase; }
  .ftr { position: absolute; bottom: 16px; left: 42px; right: 42px; display: flex; justify-content: space-between; font-size: 11.5px; color: #64748b; border-top: 1px solid rgba(148,163,184,0.16); padding-top: 10px; }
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
    %s
  </svg>
  %s
  %s
  %s
</body>
</html>""" % (
        "\n    ".join(svg_edges),
        "\n    ".join(svg_nodes),
        "\n    ".join(svg_labels),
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
