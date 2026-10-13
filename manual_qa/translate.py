"""Offline translation between English, Hindi and Telugu with NLLB-200 (distilled, 600M).

Used to translate Hindi/Telugu questions into English before retrieval, and
the retrieved English answer back into the question's language. The weights
are downloaded on first use (about 2.5 GB) and are licensed CC-BY-NC 4.0.
"""
from __future__ import annotations

from functools import lru_cache

MODEL = "facebook/nllb-200-distilled-600M"
CODES = {"en": "eng_Latn", "hi": "hin_Deva", "te": "tel_Telu"}


@lru_cache(maxsize=1)
def _load():
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForSeq2SeqLM.from_pretrained(MODEL)
    model.eval()
    return tok, model


def translate(texts: list[str], src: str, tgt: str, max_new_tokens: int = 256) -> list[str]:
    if src == tgt or not texts:
        return list(texts)
    import torch

    tok, model = _load()
    tok.src_lang = CODES[src]
    out = []
    for i in range(0, len(texts), 8):
        batch = tok(texts[i:i + 8], return_tensors="pt", padding=True, truncation=True, max_length=512)
        with torch.no_grad():
            gen = model.generate(**batch, forced_bos_token_id=tok.convert_tokens_to_ids(CODES[tgt]),
                                 max_new_tokens=max_new_tokens, num_beams=4)
        out.extend(tok.batch_decode(gen, skip_special_tokens=True))
    return out
