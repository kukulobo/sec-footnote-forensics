#!/usr/bin/env python3
"""TOC-proof SEC Note Splitter, Addition + SILENT DELETION Diff Engine,
and Counterparty / Off-Balance-Sheet Signal Extractor for Kukulobo v2.0.
"""
import difflib
import re
from html.parser import HTMLParser
from pathlib import Path


class CleanHTMLText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks = []
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "ix:header", "ix:hidden"):
            self.skip = True
        elif tag in ("p", "div", "tr", "li", "h1", "h2", "h3", "h4", "table", "br"):
            self.chunks.append("\n")
        elif tag in ("td", "th"):
            self.chunks.append(" | ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "ix:header", "ix:hidden"):
            self.skip = False
        elif tag in ("p", "div", "tr", "li", "table"):
            self.chunks.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.chunks.append(data)


def html_to_clean_lines(path):
    raw = Path(path).read_text(errors="ignore")
    raw = re.sub(r"<ix:header[\s\S]*?</ix:header>", "", raw, flags=re.I)
    raw = re.sub(r"<ix:hidden[\s\S]*?</ix:hidden>", "", raw, flags=re.I)
    p = CleanHTMLText()
    p.feed(raw)
    text = "".join(p.chunks).replace("\xa0", " ").replace("\u200b", "")
    lines = []
    for ln in text.splitlines():
        s = re.sub(r"\s+", " ", ln).strip()
        if s:
            lines.append(s)
    return lines


def split_notes_toc_proof(lines):
    """Locate sequential Note 1 -> Note 2 headings OUTSIDE the TOC (handles both 'Note 1 - Title' and '1. Title')."""
    note_pat_named = re.compile(r"^(?:NOTE|Note)\s+(\d{1,2})\s*[\.\-—:]\s*(.{3,90})$")
    note_pat_num = re.compile(r"^(\d{1,2})\.\s+([A-Z][A-Za-z0-9,\-&'’/\s]{3,85})$")
    note_pat_split = re.compile(r"^(\d{1,2})\.$")

    # Find start of Notes section if present, else skip TOC (lines 0..80)
    notes_anchor = 80
    for idx, ln in enumerate(lines):
        if idx > 120 and re.search(r"NOTES TO (?:UNAUDITED )?(?:CONDENSED )?CONSOLIDATED FINANCIAL STATEMENTS", ln, re.I):
            notes_anchor = idx
            break

    candidates = []
    for idx in range(notes_anchor, len(lines)):
        ln = lines[idx]
        m = note_pat_named.match(ln) or note_pat_num.match(ln)
        if m:
            num = int(m.group(1))
            title = m.group(2).strip(" |")
            if re.search(r"\|\s*\d+\s*$", title) or re.match(r"^(Item|Part|Page)\b", title, re.I):
                continue
            candidates.append((idx, num, title))
        elif note_pat_split.match(ln) and idx + 1 < len(lines):
            nxt = lines[idx + 1].strip()
            if 4 <= len(nxt) <= 85 and nxt[0].isupper() and "|" not in nxt and not re.match(r"^(Item|Part|Table)\b", nxt, re.I):
                candidates.append((idx, int(ln[:-1]), nxt))

    # Find first anchor where Note 1 is followed later by Note 2
    start_i = None
    for k, (idx, num, title) in enumerate(candidates):
        if num == 1:
            if any(c[1] == 2 and c[0] > idx for c in candidates[k + 1:]):
                start_i = k
                break
    if start_i is None:
        return []

    # Stop at Item 2 MD&A or Part II
    mda_idx = len(lines)
    for idx in range(candidates[start_i][0] + 20, len(lines)):
        if re.match(r"^Item\s+2[\.\s]+Management", lines[idx], re.I):
            mda_idx = idx
            break

    seq = []
    expected = 1
    for idx, num, title in candidates[start_i:]:
        if idx >= mda_idx:
            break
        if num == expected or (num > expected and num <= expected + 3):
            seq.append((idx, num, title))
            expected = num + 1

    notes = []
    for i, (idx, num, title) in enumerate(seq):
        end_idx = seq[i + 1][0] if i + 1 < len(seq) else mda_idx
        body = "\n".join(lines[idx:end_idx])
        notes.append({"note_num": str(num), "note_title": "Note %d - %s" % (num, title), "body": body})
    return notes


def split_sentences(text):
    # Clean pipe table artifacts and split into prose sentences
    prose = " ".join(ln for ln in text.splitlines() if ln.count("|") < 4)
    sents = re.split(r"(?<=[\.\?\!])\s+(?=[A-Z])", prose)
    return [s.strip() for s in sents if 45 <= len(s.strip()) <= 600]


UPBEAT_OR_COMMITMENT_CUES = re.compile(
    r"target state|on track|expected to commence|not yet commenced|residual value guarantee|"
    r"significant financing component|backstop|variable interest|credit derivative|"
    r"unconditional purchase|covenant|going concern|material weakness|restat|reclassif|"
    r"indemnif|default|convert|escrow|restricted cash|exclusively host",
    re.I,
)


def diff_notes_additions_and_deletions(prior_text, current_text):
    """Return high-signal newly ADDED sentences and SILENTLY DELETED sentences."""
    prior_sents = split_sentences(prior_text)
    curr_sents = split_sentences(current_text)

    # Normalize digits slightly so trivial date/quarter rollovers aren't false positives
    def norm(s):
        return re.sub(r"\s+", " ", re.sub(r"\b(202\d|January|February|March|April|May|June|July|August|September|October|November|December)\b", "DATE", s)).lower()

    prior_map = {norm(s): s for s in prior_sents}
    curr_map = {norm(s): s for s in curr_sents}

    added = []
    deleted = []

    for nk, s in curr_map.items():
        if nk not in prior_map and UPBEAT_OR_COMMITMENT_CUES.search(s):
            # Confirm not merely a 90%+ fuzzy edit of an existing sentence
            best = max((difflib.SequenceMatcher(None, nk, pk).ratio() for pk in prior_map), default=0.0)
            if best < 0.85:
                added.append(s)

    for nk, s in prior_map.items():
        if nk not in curr_map and UPBEAT_OR_COMMITMENT_CUES.search(s):
            best = max((difflib.SequenceMatcher(None, nk, ck).ratio() for ck in curr_map), default=0.0)
            if best < 0.80:
                deleted.append(s)

    return {"added_high_signal": added[:20], "silently_deleted": deleted[:20]}


COUNTERPARTY_PATTERNS = [
    ("OpenAI", r"\bOpenAI\b"),
    ("Anthropic", r"\bAnthropic\b"),
    ("SB Energy", r"\bSB Energy\b"),
    ("Blackstone", r"\bBlackstone\b"),
    ("Crux AI", r"\bCrux AI\b"),
    ("TSMC", r"\bTaiwan Semiconductor|TSMC\b"),
    ("Walmart", r"\bWalmart\b"),
    ("TikTok USDS JV", r"\bTikTok USDS\b"),
    ("Groq", r"\bGroq\b"),
    ("Globalstar", r"\bGlobalstar\b"),
]


def extract_counterparty_mentions(lines):
    """Extract counterparty links with nearest dollar amount and verbatim sentence."""
    hits = []
    seen = set()
    for ln in lines:
        if len(ln) < 40 or ln.count("|") > 4:
            continue
        for cp_name, pat in COUNTERPARTY_PATTERNS:
            if re.search(pat, ln):
                # Look for $X billion / million
                m_amt = re.search(r"\$\s*([\d,\.]+)\s*(billion|million)", ln, re.I)
                amt_b = None
                if m_amt:
                    val = float(m_amt.group(1).replace(",", ""))
                    amt_b = val if m_amt.group(2).lower() == "billion" else round(val / 1000.0, 3)
                rel = "commercial_mention"
                low = ln.lower()
                if "guarantee" in low or "backstop" in low or "credit support" in low:
                    rel = "credit_guarantee"
                elif "joint venture" in low or "vie" in low or "venture" in low:
                    rel = "lease_vie"
                elif "commitment" in low or "cloud" in low:
                    rel = "cloud_commitment"
                elif "equity" in low or "invest" in low:
                    rel = "equity_investment"
                key = (cp_name, rel)
                if key not in seen or (amt_b is not None):
                    seen.add(key)
                    hits.append({
                        "counterparty": cp_name,
                        "relationship_type": rel,
                        "amount_billions": amt_b,
                        "verbatim_quote": ln[:320],
                    })
    return hits
