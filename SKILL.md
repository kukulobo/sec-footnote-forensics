---
name: sec-footnote-forensics
description: Autonomous SEC EDGAR footnote intelligence engine with compounding SQLite/FTS5 memory, addition + silent-deletion note diffing, deterministic XBRL cross-statement auditing, 3-stage rival-agent verification, and editorial evidence card rendering.
---

# SEC Footnote Forensics (`sec-footnote-forensics`)

An autonomous, state-compounding forensic research stack built for primary SEC EDGAR filings (`10-K`, `10-Q`, high-risk `8-K` items, and `NT 10-K/Q` late notices).

## Core Architecture
1. **Event-Driven Ingestion (`engine/edgar_poller.py`)**: Polls SEC EDGAR fair-access feeds and downloads primary HTML + XBRL `companyfacts.json`.
2. **Compounding Forensic Ledger (`db/ledger.py`, SQLite WAL + FTS5)**: Stores parsed notes, multi-quarter off-balance-sheet obligations, counterparty links, and promise/deletion history.
3. **Addition + Silent-Deletion Diffing (`engine/note_diff.py`)**: TOC-proof note splitter that catches both newly inserted obligations/guarantees and *silently deleted* prior-quarter claims.
4. **Deterministic XBRL Audit (`engine/xbrl_audit.py`)**: Checks OCF/NI quality, CapEx FCF burn, AR/Inventory divergence, and silent prior-period revisions.
5. **Hybrid Local + Frontier Triage (`engine/local_triage.py`)**: Optional local Ollama triage ($0 marginal cost) before escalating top anomalies.
6. **3-Stage Verification Harness (`engine/verifier.py`)**: Hard verbatim-quote verification against raw filings + Adversarial Skeptic red-team gate + Shadow Mode default before any publishing.
7. **Editorial Evidence Cards (`engine/render_card.py`)**: Renders crisp 1200x675 2x Retina HTML/PNG filing receipt cards.

## Quickstart
```bash
cp .env.example .env
python3 db/ledger.py
python3 engine/edgar_poller.py --once
```

## Optional Local Exclusions
To exclude any tickers or CIKs from your own scans/outputs, create a gitignored `config/local_exclude.json`:
```json
{"exclude_tickers": [], "exclude_ciks": []}
```
