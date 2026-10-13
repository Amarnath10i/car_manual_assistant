"""Owner's-manual PDF to clean page text.

Three problems show up in real manuals and are handled here:

1. Headings set in fonts without a usable ToUnicode map come out shifted:
   every character is 29 code points too low ("5(&200(1'('" for
   "RECOMMENDED", "\\x03" for a space). A span is decoded only when the
   decoded words are far more often real words of the manual than the raw
   ones, so tyre sizes and part numbers are left alone.
2. Table-of-contents pages ("Engine oil ........ 9-22") repeat every topic
   with no content and crowd out the real pages at retrieval time.
3. Figure reference codes (OAI3059005, OIK047401L) are noise tokens.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

SHIFT = 29
SPECIAL = {"ǣ": "(", "Ǥ": ")", "ǘ": "-"}
WORD = re.compile(r"[A-Za-z]{3,}")
FIGURE_CODE = re.compile(r"\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{8,12}\b")
DOT_LEADER = re.compile(r"\.{4,}|(?:\. ){4,}")
PAGE_LABEL = re.compile(r"^\s*(\d{1,2})-(\d{1,3})\b")


@dataclass
class Page:
    number: int          # 1-based PDF page index (what citations and the eval use)
    label: str | None    # printed page label such as "9-22", if found
    chapter: str | None  # chapter title, from the label's chapter number
    text: str
    is_toc: bool


def shift_decode(text: str) -> str:
    out = []
    for c in text:
        if c in SPECIAL:
            out.append(SPECIAL[c])
        elif 0x03 <= ord(c) <= 0x5D:
            out.append(chr(ord(c) + SHIFT))
        else:
            out.append(c)
    return "".join(out)


def _vocab_score(text: str, vocab: set[str]) -> float:
    words = [w.lower() for w in WORD.findall(text)]
    return sum(w in vocab for w in words) / len(words) if words else 0.0


def repair_span(text: str, vocab: set[str]) -> str:
    """The span, decoded if it is shifted-font text, else unchanged."""
    if not text.strip():
        return text
    decoded = shift_decode(text)
    raw_score, dec_score = _vocab_score(text, vocab), _vocab_score(decoded, vocab)
    has_controls = any(ord(c) < 0x20 and c not in "\n\t" for c in text)
    if dec_score >= 0.5 and (dec_score > raw_score + 0.3 or has_controls):
        return decoded
    return "".join(c for c in text if ord(c) >= 0x20 or c in "\n\t")


def is_toc_page(text: str) -> bool:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return bool(lines) and sum(bool(DOT_LEADER.search(ln)) for ln in lines) >= max(4, len(lines) // 4)


def clean(text: str) -> str:
    text = FIGURE_CODE.sub(" ", text)
    text = text.replace("•", " ").replace("�", "'")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def _spans(page) -> list[list[str]]:
    """Text spans grouped by line, in reading order."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            lines.append([s["text"] for s in line["spans"]])
    return lines


def load_pages(pdf_path: str) -> list[Page]:
    import pymupdf

    doc = pymupdf.open(pdf_path)
    raw = [_spans(doc[i]) for i in range(doc.page_count)]
    counts = Counter(w.lower() for page in raw for line in page for span in line for w in WORD.findall(span))
    vocab = {w for w, c in counts.items() if c >= 3}

    texts = ["\n".join("".join(repair_span(s, vocab) for s in line) for line in page) for page in raw]
    chapters = _chapter_titles(texts)
    pages = []
    for i, t in enumerate(texts):
        m = next((PAGE_LABEL.match(ln) for ln in t.splitlines()[:3] if PAGE_LABEL.match(ln)), None)
        label = f"{m.group(1)}-{m.group(2)}" if m else None
        chapter = chapters.get(int(m.group(1))) if m else None
        pages.append(Page(i + 1, label, chapter, clean(t), is_toc_page(t)))
    return pages


def _chapter_titles(texts: list[str]) -> dict[int, str]:
    """Chapter number -> title, read from the manual's own table of contents page."""
    for t in texts[:15]:
        if "Table of Contents" in t:
            lines = [ln.strip() for ln in t.splitlines() if ln.strip() and ln.strip() != "Table of Contents"]
            titles = [ln for ln in lines if not ln.isdigit()]
            numbers = [int(ln) for ln in lines if ln.isdigit()]
            if titles and len(numbers) >= len(titles):
                return dict(zip(numbers, titles))
    return {}
