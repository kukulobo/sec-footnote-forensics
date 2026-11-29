# Changelog

All notable changes to **Kukulobo SEC Footnote Forensics** are documented in this file.
This project follows [Semantic Versioning](https://semver.org/): `0.x.y` during pre-public Shadow Mode; `1.0.0` upon first public release.

## [0.1.0] - 2026-11-29
### Added
- **Compounding Forensic Ledger** (`db/schema.sql`, `db/ledger.py`): SQLite WAL + FTS5 full-text search across footnotes, multi-quarter obligations, promise/deletion history, counterparty links, and signal audit logs.
- **Event-Driven EDGAR Poller** (`engine/edgar_poller.py`): Watches `10-K`, `10-Q`, `10-K/A`, `10-Q/A`, `NT 10-K/Q`, and high-risk `8-K` items (`1.02`, `2.04`, `2.06`, `4.01`, `4.02`, `5.02`).
- **Addition & Silent-Deletion Diff Engine** (`engine/note_diff.py`): TOC-proof note splitter (`Note N` and numbered `N. Title` formats), high-signal addition/deletion diffs, and counterparty extraction.
- **Multi-Registry Contradiction Engine** (`engine/contradiction_engine.py`): Internal headline-vs-footnote contradictions, official FDIC Call Report connector, and CourtListener federal docket lookup.
- **Deterministic XBRL Auditor** (`engine/xbrl_audit.py`): `OCF/NI`, negative FCF burn, and silent prior-period revision checks.
- **3-Stage Verification Harness** (`engine/verifier.py`): Deterministic raw-filing verbatim quote/compliance gate, Rival Skeptic red-team review, and Shadow-Mode autonomy router.
- **Hybrid Local LLM Adapter** (`engine/local_triage.py`): Auto-detects LM Studio (`localhost:1234/v1`) first, with Ollama and deterministic fallbacks.
- **Visual Receipt & Systemic Graph Renderers** (`engine/render_card.py`, `engine/render_systemic_graph.py`): 2x Retina 1200x675 Evidence Cards, Contradiction Split Cards, and interactive SVG + PNG Systemic Money-Loop maps.
- **Dual-Repo Sanitization Sync** (`sync/sync_public_repo.py`, `sync/backup_private_repo.py`): Zero-leak automated export to `sec-footnote-forensics` with pre-commit secret/exclusion auditing.
