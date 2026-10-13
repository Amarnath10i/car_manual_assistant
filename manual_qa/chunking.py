"""Page-aware chunks: windows of words that never cross a page boundary.

Keeping chunks inside a page makes every retrieved passage citable by page,
which is how the answers and the evaluation refer to the manual.
"""
from __future__ import annotations

from dataclasses import dataclass

from .pdf import Page


@dataclass
class Chunk:
    id: int
    page: int
    label: str | None
    chapter: str | None
    text: str

    def with_context(self) -> str:
        """Text as indexed: the chapter name gives short passages their topic."""
        return f"{self.chapter}. {self.text}" if self.chapter else self.text


def chunk_pages(pages: list[Page], size: int = 120, overlap: int = 30, skip_toc: bool = True) -> list[Chunk]:
    if not 0 <= overlap < size:
        raise ValueError("overlap must be in [0, size)")
    chunks: list[Chunk] = []
    for p in pages:
        if skip_toc and p.is_toc:
            continue
        words = p.text.split()
        if len(words) < 8:
            continue
        step = size - overlap
        for start in range(0, max(1, len(words) - overlap), step):
            piece = words[start:start + size]
            if len(piece) < 8 and chunks and chunks[-1].page == p.number:
                break
            chunks.append(Chunk(len(chunks), p.number, p.label, p.chapter, " ".join(piece)))
    return chunks
