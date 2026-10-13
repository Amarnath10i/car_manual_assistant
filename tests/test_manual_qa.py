import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from manual_qa.bm25 import BM25, tokenize  # noqa: E402
from manual_qa.chunking import chunk_pages  # noqa: E402
from manual_qa.evaluation import auroc, best_threshold, first_hit_rank, retrieval_metrics  # noqa: E402
from manual_qa.language import detect  # noqa: E402
from manual_qa.pdf import Page, clean, is_toc_page, repair_span, shift_decode  # noqa: E402
from manual_qa.retrieve import pages_in_order, rrf  # noqa: E402

VOCAB = {"recommended", "lubricants", "and", "capacities", "tires", "wheels", "labour", "free", "service"}


# ---------- PDF repair ----------

def test_shifted_heading_is_decoded():
    assert shift_decode("5(&200(1'('\x03/8%5,&$176") == "RECOMMENDED LUBRICANTS"
    assert repair_span("7,5(6\x03$1'\x03:+((/6", VOCAB) == "TIRES AND WHEELS"


def test_shifted_lowercase_and_brackets_are_decoded():
    assert repair_span("/DERXU\x03)UHH\x036HUYLFH", VOCAB) == "Labour Free Service"
    assert shift_decode("ǣ,)Ǥ") == "(IF)"


def test_normal_text_and_numbers_are_left_alone():
    for s in ["OWNER'S MANUAL", "165/70R 14", "240 (35)", "Recommended lubricants and capacities"]:
        assert repair_span(s, VOCAB) == s


def test_toc_pages_are_detected():
    toc = "\n".join(f"Topic {i} ........................ 9-{i}" for i in range(12))
    assert is_toc_page(toc)
    assert not is_toc_page("Check the tire pressure when the tires are cold.\nUse a good gauge.")


def test_figure_codes_are_removed():
    assert "OAI3059005" not in clean("Child lock OAI3059005 OAI3059005 The child safety lock")


# ---------- chunking ----------

def test_chunks_never_cross_pages_and_overlap():
    words = " ".join(f"w{i}" for i in range(300))
    pages = [Page(1, "1-1", "A", words, False), Page(2, "1-2", "A", words, False),
             Page(3, None, None, "contents ..... 1-1", True)]
    ch = chunk_pages(pages, size=100, overlap=20)
    assert {c.page for c in ch} == {1, 2}
    first, second = ch[0].text.split(), ch[1].text.split()
    assert first[-20:] == second[:20]
    assert all(len(c.text.split()) <= 100 for c in ch)


# ---------- retrieval ----------

def test_bm25_prefers_the_matching_document():
    docs = ["engine oil capacity is 3.6 litres", "tire pressure 240 kPa front", "the radio and bluetooth"]
    s = BM25(docs).scores("how much engine oil")
    assert int(np.argmax(s)) == 0
    assert "3.6" in tokenize("capacity 3.6 l")


def test_rrf_rewards_agreement_between_systems():
    a = np.array([3.0, 2.0, 1.0])
    b = np.array([1.0, 3.0, 2.0])
    fused = rrf([a, b])
    assert int(np.argmax(fused)) == 1  # ranked 2nd and 1st beats 1st and 3rd


def test_pages_in_order_deduplicates():
    from manual_qa.chunking import Chunk
    chunks = [Chunk(i, p, None, None, "x") for i, p in enumerate([5, 5, 9, 2])]
    assert pages_in_order(chunks, np.array([0.9, 0.8, 0.7, 0.1]), 3) == [5, 9, 2]


# ---------- language and metrics ----------

@pytest.mark.parametrize("text,lang", [("What is the tyre pressure?", "en"),
                                       ("टायर प्रेशर कितना है?", "hi"),
                                       ("టైర్ ప్రెషర్ ఎంత?", "te"),
                                       ("ESC को कब बंद करना ठीक है?", "hi")])
def test_language_detection(text, lang):
    assert detect(text) == lang


def test_retrieval_metrics():
    ranks = [first_hit_rank([3, 7, 9], [7]), first_hit_rank([1, 2], [5]), first_hit_rank([4], [4])]
    assert ranks == [2, None, 1]
    m = retrieval_metrics(ranks)
    assert m["hit@1"] == pytest.approx(1 / 3)
    assert m["hit@5"] == pytest.approx(2 / 3)
    assert m["mrr@10"] == pytest.approx((0.5 + 0 + 1) / 3)


def test_auroc_and_threshold():
    pos, neg = np.array([0.9, 0.8, 0.85]), np.array([0.7, 0.75])
    assert auroc(pos, neg) == 1.0
    t = best_threshold(pos, neg)
    assert np.all(pos >= t) and np.all(neg < t)
    assert auroc(np.array([0.5]), np.array([0.5])) == 0.5
