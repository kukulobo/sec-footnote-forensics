# SEC Footnote Forensics — Open-Source GitHub Skill Playbook

> Living design log capturing real-world forensic patterns, engineering gotchas, and open-source benchmarks discovered during live SEC/FDIC testing. Used to build the public `kukulobo` GitHub skill once hardened.

---

## 1. Real Forensic Patterns Captured (Case-Study Library)

| # | Pattern Name | Detection Method | Real Example Verified |
|---|---|---|---|
| 1 | **Silent Methodology / Geographic Recast** | Diff Note headers + compare recast prior-year column vs. originally filed table | **NVIDIA (`NVDA`)** — Switched geo table from *billing location* to *customer headquarters* in Q3 FY26 10-Q; Singapore dropped out and FY25 China/HK rose by +$7.9B in the FY26 10-K recast. |
| 2 | **MD&A Liquidity vs. Debt Covenant Block** | Pit MD&A credit-facility summary against Debt Note covenant prose | **Hurco (`HURC`, Q3 FY26 10-Q, Note 11)** — Replaced $40M unsecured line with $20M secured line, where negative TTM EBITDA effectively prohibits borrowing $1. |
| 3 | **Quiet Policy Shift / Mid-Year Audit / Unnamed Divestiture** | Quarter-over-quarter Note prose diff + Cash Flow statement line check | **Hurco (`HURC`, Q2–Q3 FY26 10-Q)** — Americas warranties tripled (1→3 yrs, Note 10), FY24 IRS audit newly added (Note 12), and $1,165k cash received from an unnamed business sale. |
| 4 | **Off-Balance-Sheet Commitments vs. Cash/Capex** | Keyword & dollar scan in Commitments & Contingencies Note | **Workday (`WDAY`, Q3 FY27 10-Q, Note 12)** — New ~$1.9B 5-year non-cancelable cloud infrastructure obligation + $65M restructuring. |
| 5 | **Cross-Statement Discrepancy Math (XBRL)** | Deterministic ratios from `companyfacts.json` (`AR vs. Rev`, `Inv vs. Rev`, `OCF/NI`, `Prior-Period Revision`) | **ADI** (AR +81% vs. Rev +38%), **SMTC** (OCF/NI 0.60x + $62M held-for-sale divestiture), **SYM** (Inv +52% vs. Rev +25% + 87% Walmart concentration), **GDRX** (`10-K/A` + Q1/Q2 restatement & PwC adverse ICFR opinion). |
| 6 | **Private-Bank Blindspot → FDIC Call Report Cliff** | Pull primary FDIC Call Reports (`banks.data.fdic.gov`) + `Provision - ΔReserve = Implied Charge-Offs` | **United Fidelity Bank (Cert #29566)** — Private since 2005 (no 10-K/10-Qs); FDIC Call Reports showed 13 straight quarters of negative NIM, 90% multifamily concentration, and a 1-quarter nonaccrual jump ($0.12M → $2.14B) + ~$394M implied write-downs 4 weeks before OCC seizure. |
| 7 | **Deleted Upbeat Paragraphs + Unexplained Subsidiary Capital Jumps** | **Deletion diff** (flag removed positive claims between Q(t-1) and Q(t)) + subsidiary regulatory capital tracking | **Citigroup (`C`, Q3 2026 10-Q)** — UK broker-dealer CGML regulatory capital sat flat at $27B for 3 quarters, then jumped unexplained to $30B on p. 41 (23 days before news broke of a $35B London RWA undercount & ~$3B capital injection); Q1's "90% of transformation programs at target state" paragraph quietly vanished in Q2–Q3. |
| 8 | **Off-Balance-Sheet Infrastructure Stack + Customer-Financing OCF & Term Mismatch** | Parse Leases Note (`not yet commenced`), VIE Note (`residual value guarantees` / `credit derivatives`), Commitments Note, and Cash Flow (`significant financing component` prepayments) vs. RPO maturity buckets & On-BS Debt | **Nov 2026 Fed FSR Box 2.2 Audit (`GOOGL`, `META`, `NVDA`, `AMZN`, `ORCL`, `AVGO`)** — Six companies alone totaled **$3.45T** in core off-BS commitments (**5.6x** debt) in Q3/Q1/Q2 10-Qs, surpassing the Fed's Q2 >$3T cutoff: **ORCL** ($288B 15–19 yr uncommenced leases vs. 84% 5-yr RPO; $11.4B of $23.1B Q1 OCF from customer prepayments + $19.9B ATM stock), **NVDA** ($279B supply + $105B OpenAI/SB Energy guarantee), **META** ($356B uncommenced leases + $41.5B unconsolidated VIE RVGs + $10.8B escrow), **GOOGL** ($924B purchase contracts up 6.2x YTD + $75.7B data center credit backstops), **AVGO** ($127B purchase commitments up 960x + $29B AI XPV lease backstop). |

---

## 2. Engineering & Data Lessons Learned

1. **XBRL `companyfacts.json` omits dimensional axes:** Consolidated totals (`Revenues`, `NetIncomeLoss`, `InventoryNet`) are reliable in `companyfacts.json`, but geographic/segment breakdowns (`StatementGeographicalAxis`) require parsing the primary HTML / Inline XBRL (`ix:nonFraction`) document.
2. **Table-of-Contents (TOC) trap:** Naive regexes for `"Notes to Consolidated Financial Statements"` match the TOC before hitting `"Item 2"` five lines later; note splitters must locate real sequential `Note 1` → `Note 2` headings outside the TOC (or upgrade to `edgartools` / `sec-parser`).
3. **Track *deletions*, not just additions:** Removing a previously highlighted metric or progress paragraph (like Citi deleting "90% at target state") is often as revealing as adding a new risk factor.
4. **Non-10-K/10-Q coverage boundaries:**
   - Foreign/Canadian issuers file `20-F` / `40-F` / `6-K` (not `10-K`/`10-Q`).
   - Privately held U.S. banks file quarterly **FDIC Call Reports** (free API at `banks.data.fdic.gov/api/financials`) and appear in public OCC/Fed/FDIC enforcement databases.
5. **Two-Layer Output Separation:** Keep Layer 1 (dense bracketed verification brief with quotes & links for the analyst/editor) completely separate from Layer 2 (clean, hook-first, breathable public summary).
6. **Generic Compliance Exclusions:** Ship `exclude_ciks` / `exclude_tickers` as empty `[]` in the public open-source repo so any user can optionally add restricted tickers without touching code.

---

## 3. External Open-Source Benchmarks to Evaluate Before Publishing

- **`dgunning/edgartools`** (MIT) — Structured 10-K/10-Q note extraction (`notes.to_markdown()`) + Inline XBRL footnote fact linking (`Cell.xbrl_fact_ids`). Candidate to replace regex note splitting.
- **`alphanome-ai/sec-parser`** — Layout-aware semantic HTML tree parser for messy SEC tables and nested subsections.
- **`noahnan-max/financial-red-flag-auditor-skill`** — Reference taxonomy for deterministic red-flag rules and accounting-policy-change protocols.
- **`claude-skills/sec-filing-puller`** — Anti-hallucination guardrails (restated vs. originally reported figures, quarterly vs. YTD disambiguation, thousands vs. millions unit checks).

---

## 4. Target Open-Source Skill Architecture (`sec-footnote-forensics`)

- **Core Skill (`SKILL.md` + Python scripts):**
  - EDGAR fair-access daily scanner (`daily-index` + NYSE/Nasdaq filter + non-shell check)
  - Note-level **addition + deletion** diff engine
  - Deterministic cross-statement XBRL discrepancy engine (`OCF/NI`, `AR vs. Rev`, `Inv vs. Rev`, `Prior-Period Revisions`, `Provision vs. ΔReserve`)
  - Automated verification gate (number cross-checks + output format rules)
- **Modular Industry Packs (opt-in JSON/Markdown packs):**
  - `packs/ai-tech.json` (useful-life extensions, cloud/GPU purchase obligations, export controls, customer concentration, capitalized software)
  - `packs/precious-metals-mining.json` (gold/silver/copper SIC/metal filter, S-K 1300 reserve assumptions, capitalized stripping, reclamation, host-country tax/royalties)
  - `packs/us-banks-fdic.json` (FDIC Call Report API connector for both public & private banks: NIM bleed, brokered deposit ratio, nonaccrual spikes, implied charge-offs, CET1 cliff)
