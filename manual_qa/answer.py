"""Question in English, Hindi or Telugu -> cited answer from the manual, or an honest "not covered".

Pipeline: detect the language; translate Hindi/Telugu questions to English
with NLLB (the best setting on the benchmark, see reports/retrieval.md);
retrieve with BM25 + dense fusion; decline if the top dense similarity is
below the threshold fitted on the dev questions; otherwise return the
span of the best passages that is closest to the question, with its page
citation, translated back to the question's language. An LLM can be
switched on to write the answer from the same passages.
"""
from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass, field

import numpy as np

from .chunking import chunk_pages
from .dense import DenseIndex
from .language import LANGS, detect
from .pdf import load_pages
from .retrieve import Hit, rrf

DEFAULT_THRESHOLD = 0.80
NOT_COVERED = {
    "en": "The manual does not seem to cover this. Please check with an authorised service centre.",
    "hi": "मैनुअल में इसकी जानकारी नहीं मिली। कृपया अधिकृत सर्विस सेंटर से पूछें।",
    "te": "మాన్యువల్‌లో దీని గురించి సమాచారం లేదు. దయచేసి అధీకృత సర్వీస్ సెంటర్‌ను సంప్రదించండి.",
}


@dataclass
class Answer:
    question: str
    lang: str
    query_en: str
    text: str
    abstained: bool
    confidence: float
    pages: list[int] = field(default_factory=list)
    passages: list[Hit] = field(default_factory=list)
    text_en: str = ""


def load_settings(path: str = "reports/results.json") -> dict:
    """Chunk size, dense model and threshold chosen by scripts/evaluate.py, with defaults before it has run."""
    s = {"chunk_size": 120, "dense_model": "e5-base", "threshold": DEFAULT_THRESHOLD}
    if os.path.exists(path):
        rep = json.load(open(path, encoding="utf-8"))
        s.update(chunk_size=rep["chunk_size"], dense_model=rep["hybrid_dense_model"],
                 threshold=rep["abstention"]["threshold"])
    return s


class ManualQA:
    def __init__(self, pdf_path: str, chunk_size: int = 120, dense_model: str = "e5-base",
                 threshold: float = DEFAULT_THRESHOLD, cache_dir: str = "cache"):
        from .bm25 import BM25

        self.pages = load_pages(pdf_path)
        self.chunks = chunk_pages(self.pages, size=chunk_size, overlap=chunk_size // 4)
        texts = [c.with_context() for c in self.chunks]
        self.bm25 = BM25(texts)
        self.dense = DenseIndex(texts, dense_model, cache_dir=cache_dir)
        self.threshold = threshold

    def retrieve(self, query: str, k: int = 3, english: bool = True) -> tuple[list[Hit], float]:
        """Hybrid (BM25 + dense) for English; dense only for untranslated Hindi/Telugu, where fusing in
        BM25's near-random ranking cut Hit@5 from 0.80 to 0.38 on the benchmark."""
        d = self.dense.scores(query)
        s = rrf([self.bm25.scores(query), d]) if english else d
        top = np.argsort(-s, kind="stable")[:k]
        return [Hit(self.chunks[i], float(s[i])) for i in top], float(d.max())

    def best_span(self, query: str, hits: list[Hit], width: int = 45, stride: int = 15) -> tuple[str, int]:
        """The window of the top passages most similar to the question, and its page.

        Windows of words rather than sentences, because the answers to many
        questions (pressures, capacities, intervals) sit in spec tables that
        have no sentence boundaries.
        """
        spans = []
        for h in hits[:2]:
            words = h.chunk.text.split()
            for start in range(0, max(1, len(words) - width + stride), stride):
                spans.append((h.chunk.page, " ".join(words[start:start + width])))
        q = self.dense.encode_queries([query])[0]
        e = self.dense.encode_passages([t for _, t in spans])
        page, text = spans[int(np.argmax(e @ q))]
        return text, page

    def ask(self, question: str, translate: bool = True, llm: str | None = None) -> Answer:
        lang = detect(question)
        query = question
        if lang != "en" and translate:
            from .translate import translate as tr
            query = tr([question], lang, "en")[0]
        hits, conf = self.retrieve(query, english=lang == "en" or translate)
        if conf < self.threshold:
            return Answer(question, lang, query, NOT_COVERED[lang], True, conf, passages=hits)
        pages = sorted({h.chunk.page for h in hits})
        if llm:
            text_en = None
            text = generate(llm, question, LANGS[lang], hits)
        else:
            span, page = self.best_span(query, hits)
            text_en = f"{span} (p. {page})"
            text = text_en
            if lang != "en" and translate:
                from .translate import translate as tr
                text = tr([text_en], "en", lang)[0]
        return Answer(question, lang, query, text, False, conf, pages, hits, text_en or "")


def generate(provider: str, question: str, language: str, hits: list[Hit]) -> str:
    """Answer with an LLM from the retrieved passages only. provider: 'gemini' or 'ollama'."""
    context = "\n\n".join(f"[page {h.chunk.page}] {h.chunk.text}" for h in hits)
    prompt = (f"Answer the car owner's question using only the manual excerpts below. Reply in {language}, "
              "in at most three sentences, and cite pages like (p. 12). If the excerpts do not contain the "
              f"answer, say so.\n\nExcerpts:\n{context}\n\nQuestion: {question}")
    if provider == "gemini":
        key = os.environ["GEMINI_API_KEY"]
        model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        body = {"contents": [{"parts": [{"text": prompt}]}]}
        data = _post(url, body)
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        body = {"model": os.environ.get("OLLAMA_MODEL", "qwen2.5:7b"), "prompt": prompt, "stream": False}
        return _post(f"{host}/api/generate", body)["response"].strip()
    raise ValueError(provider)


def _post(url: str, body: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())
