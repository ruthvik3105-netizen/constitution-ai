"""
Indian Constitution — Preprocessing & Chunking Script (v3 — final)
-------------------------------------------------------------------
Two-pass approach:
  Pass 1 — Extract article list from the Table of Contents
  Pass 2 — Locate each article in the body using a robust multi-pattern
            finder, then slice cleanly

Edge cases handled:
  - Articles 10, 11 have zero indent in the ToC
  - Articles inserted by amendment are wrapped:  [21A.  or  *[239A.
  - Articles 334, 338, 368 have an amendment number between the dot
    and the title:  "334. 4[Reservation…"

Input : data/raw/Indian_Constitution.txt
Output: data/processed/constitution_chunks.json
        data/processed/constitution_chunks_preview.txt
"""

import re, json
from pathlib import Path

SRC         = Path("data/raw/Indian Constitution.txt")
OUT_JSON    = Path("data/processed/constitution_chunks.json")
OUT_PREVIEW = Path("data/processed/constitution_chunks_preview.txt")

PART_NAMES = {
    "I":     "The Union and Its Territory",
    "II":    "Citizenship",
    "III":   "Fundamental Rights",
    "IV":    "Directive Principles of State Policy",
    "IVA":   "Fundamental Duties",
    "V":     "The Union",
    "VI":    "The States",
    "VII":   "The States in Part B of the First Schedule (Repealed)",
    "VIII":  "Union Territories",
    "IX":    "The Panchayats",
    "IXA":   "The Municipalities",
    "X":     "The Scheduled and Tribal Areas",
    "XI":    "Relations Between the Union and the States",
    "XII":   "Finance, Property, Contracts and Suits",
    "XIII":  "Trade, Commerce and Intercourse Within the Territory of India",
    "XIV":   "Services Under the Union and the States",
    "XIVA":  "Tribunals",
    "XV":    "Elections",
    "XVI":   "Special Provisions Relating to Certain Classes",
    "XVII":  "Official Language",
    "XVIII": "Emergency Provisions",
    "XIX":   "Miscellaneous",
    "XX":    "Amendment of the Constitution",
    "XXI":   "Temporary, Transitional and Special Provisions",
    "XXII":  "Short Title, Commencement, Authoritative Text in Hindi and Repeals",
}

# ── Load ───────────────────────────────────────────────────────────────────────
print("Loading source file…")
raw = SRC.read_text(encoding="utf-8", errors="replace")

# ══════════════════════════════════════════════════════════════════════════════
# PASS 1 — Extract article list from Table of Contents
# ══════════════════════════════════════════════════════════════════════════════
print("\nPass 1: Extracting article list from Table of Contents…")

toc_start   = raw.find('PREAMBLE\n')
body_start  = raw.find('P REAMB LE')
toc_section = raw[toc_start:body_start]
toc_clean   = re.sub(r'\f[^\n]*\n', '\n', toc_section)

# Articles 10 and 11 have 0 leading spaces; all others have 1–8.
# So we allow 0–8 spaces.
TOC_START_RE = re.compile(r'^\s{0,8}(\[?)(\d{1,3}[A-Z]?)\.\s{1,10}(.+)')

toc_entries   = []
cur_num       = None
cur_title     = None
cur_omitted   = False

for line in toc_clean.split('\n'):
    m = TOC_START_RE.match(line)
    if m:
        if cur_num:
            toc_entries.append({
                "number" : cur_num,
                "title"  : cur_title.strip().rstrip('.').rstrip(']'),
                "omitted": cur_omitted,
            })
        cur_omitted = bool(m.group(1)) or 'Omitted' in m.group(3)
        cur_num     = m.group(2)
        cur_title   = m.group(3)
    elif cur_num and line.strip() and re.match(r'^\s{7,}', line):
        stripped = line.strip()
        # Skip section sub-headings (e.g. "Right to Equality", "CHAPTER I")
        if not re.match(r'^[A-Z][A-Z\s]{8,}$', stripped):
            cur_title += ' ' + stripped

if cur_num:
    toc_entries.append({
        "number" : cur_num,
        "title"  : cur_title.strip().rstrip('.').rstrip(']'),
        "omitted": cur_omitted,
    })

active_articles = [e for e in toc_entries if not e['omitted']]
print(f"  Total ToC entries : {len(toc_entries)}")
print(f"  Active articles   : {len(active_articles)}")
print(f"  Omitted articles  : {len(toc_entries) - len(active_articles)}")

# ══════════════════════════════════════════════════════════════════════════════
# PASS 2 — Locate each article in the body and slice
# ══════════════════════════════════════════════════════════════════════════════
print("\nPass 2: Locating articles in body and slicing…")

schedule_m = re.search(r'\n[ \t]*\[?FIRST SCHEDULE[ \t]*\n', raw[body_start:], re.IGNORECASE)
body        = raw[body_start : body_start + schedule_m.start()]

# Part position index
PART_RE = re.compile(
    r'(?:^|\f)([ \t]+)(PART\s+(I{1,3}V?|VI{0,3}|IX|XI{0,3}V?|XVI{0,3}|XXI{0,2}|IVA?|IXA?|XIVA?))\s*\n',
    re.MULTILINE | re.IGNORECASE
)
part_positions = [(m.start(), m.group(3).upper()) for m in PART_RE.finditer(body)]

def part_at(offset):
    current = "I"
    for pos, roman in part_positions:
        if pos <= offset:
            current = roman
        else:
            break
    return current

def find_article_in_body(num: str, body: str):
    """
    Try several patterns to locate an article header in the body text.
    Returns the match offset, or None if not found.

    Patterns tried in order:
      1. Standard:           "   21. Title—"          (1-12 spaces, optional [)
      2. Post-dot amendment: "   334. 4[Title"         (digit+bracket after dot)
      3. Asterisk-bracket:   "   *[239A. Title"        (asterisk-bracket prefix)
    """
    e = re.escape(num)
    attempts = [
        # Standard + bracket-inserted articles: "   [21A. Title"
        rf'(?m)^[ \t]{{1,12}}\[?{e}\.[ \t]+[A-Z]',
        # Post-dot amendment number: "   334. 4[Title"
        rf'(?m)^[ \t]{{1,12}}{e}\.[ \t]+\d+\[',
        # Asterisk-bracket:  "   *[239A. Title"
        rf'(?m)^[ \t]{{1,12}}\*\[{e}\.',
        # Zero-indent (articles 10, 11): "10.   Title"
        rf'(?m)^{e}\.[ \t]{{1,12}}[A-Z]',
    ]
    for pat in attempts:
        hits = list(re.finditer(pat, body))
        if hits:
            return hits[0].start()
    return None

# Locate every active article
located   = []
not_found = []

for entry in active_articles:
    offset = find_article_in_body(entry["number"], body)
    if offset is not None:
        located.append((entry, offset))
    else:
        not_found.append(entry["number"])

located.sort(key=lambda x: x[1])   # sort by position in document

print(f"  Located   : {len(located)}")
print(f"  Not found : {len(not_found)}")
if not_found:
    print(f"  Missing   : {not_found}")

# ── Clean function ─────────────────────────────────────────────────────────────
def clean(text: str) -> str:
    text = re.sub(r'\f[^\n]*\n(?:[ \t]*\([^)]*\)\n)?', '\n', text)
    text = re.sub(r'_{6,}[^\n]*\n', '', text)
    text = re.sub(
        r'(?m)^\s{0,8}\d+[\.\)]\s{1,4}(?:Ins\.|Subs\.|Added|Omitted|Rep\.|'
        r'Renumbered|The words?|Now see|w\.e\.f\.|w\.r\.e\.f\.)[^\n]*\n',
        '', text
    )
    text = re.sub(r'(?m)^\s{0,8}\d{1,2}\s*\n', '', text)
    text = re.sub(r'(?m)^\s{10,}\d{1,3}\s*\n', '', text)
    text = re.sub(r'\s*\(w\.(?:r\.)?e\.f\.[^\)]*\)\.?', '', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

# ── Slice into chunks ──────────────────────────────────────────────────────────
chunks = []

# Preamble
preamble_text = clean(body[:located[0][1]])
chunks.append({
    "chunk_id"      : "preamble",
    "article_number": "Preamble",
    "title"         : "Preamble",
    "part_number"   : "",
    "part_name"     : "Preamble",
    "text"          : preamble_text,
    "char_count"    : len(preamble_text),
    "token_estimate": len(preamble_text) // 4,
})

for i, (entry, start) in enumerate(located):
    end  = located[i + 1][1] if i + 1 < len(located) else len(body)
    text = clean(body[start:end])

    if len(text) < 40:
        continue

    part_roman = part_at(start)
    chunks.append({
        "chunk_id"      : f"art_{entry['number'].lower()}",
        "article_number": entry["number"],
        "title"         : entry["title"],
        "part_number"   : part_roman,
        "part_name"     : PART_NAMES.get(part_roman, ""),
        "text"          : text,
        "char_count"    : len(text),
        "token_estimate": len(text) // 4,
    })

print(f"  Chunks produced: {len(chunks)}")

# ── Verification ───────────────────────────────────────────────────────────────
print("\nVerification: checking for merged articles…")
VERIFY_RE = re.compile(r'(?m)^[ \t]{1,12}\[?\*?\[?\d{1,3}[A-Z]?\.[ \t]+')
merged = []
for c in chunks:
    if c["chunk_id"] == "preamble":
        continue
    hits = VERIFY_RE.findall(c["text"])
    if len(hits) > 1:
        merged.append((c["chunk_id"], len(hits)))

if merged:
    print(f"  ⚠  {len(merged)} chunks still contain multiple article headers:")
    for cid, n in merged:
        print(f"     {cid} ({n} headers)")
else:
    print(f"  ✅ All {len(chunks)} chunks are clean — one article per chunk")

# ── Stats ──────────────────────────────────────────────────────────────────────
tokens = [c["token_estimate"] for c in chunks]
print(f"\nToken stats:")
print(f"  min={min(tokens)}  max={max(tokens)}  "
      f"mean={sum(tokens)//len(tokens)}  total≈{sum(tokens):,}")

large = [c for c in chunks if c["token_estimate"] > 800]
if large:
    print(f"\n  ℹ  {len(large)} long articles (>800 tokens) — acceptable for MVP:")
    for c in large:
        print(f"     Art {c['article_number']:>6}  ~{c['token_estimate']} tok  {c['title'][:50]}")

from collections import Counter
part_counts = Counter(c["part_number"] for c in chunks if c["chunk_id"] != "preamble")
print(f"\nArticles per Part:")
for roman, name in PART_NAMES.items():
    count = part_counts.get(roman, 0)
    if count:
        print(f"  Part {roman:6} ({count:3} articles)  {name}")

# ── Save ───────────────────────────────────────────────────────────────────────
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
OUT_JSON.write_text(json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\n✅ Saved {len(chunks)} chunks → {OUT_JSON}")

# ── Preview ────────────────────────────────────────────────────────────────────
PREVIEW_IDS = {"preamble","art_10","art_14","art_19","art_21","art_21a",
               "art_32","art_239a","art_334","art_338","art_368"}
lines = []
for c in chunks:
    if c["chunk_id"] not in PREVIEW_IDS:
        continue
    lines += [
        "=" * 72,
        f"chunk_id : {c['chunk_id']}",
        f"Article  : {c['article_number']}  |  Part {c['part_number']} — {c['part_name']}",
        f"Title    : {c['title']}",
        f"Tokens   : ~{c['token_estimate']}",
        "",
        c["text"][:700] + ("\n… [truncated]" if len(c["text"]) > 700 else ""),
        "",
    ]
OUT_PREVIEW.write_text("\n".join(lines), encoding="utf-8")
print(f"✅ Preview → {OUT_PREVIEW}")