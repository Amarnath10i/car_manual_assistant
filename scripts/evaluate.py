"""Benchmark retrieval for English, Hindi and Telugu questions about the manual.

    python scripts/evaluate.py

Chunk size, the dense model used in the hybrid and the abstention threshold
are chosen on the dev questions; every number in reports/ is on the test
questions. Writes reports/results.json, reports/retrieval.md and
reports/failures.md.
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from manual_qa.chunking import chunk_pages  # noqa: E402
from manual_qa.config import ensure_manual  # noqa: E402
from manual_qa.dense import MODELS, DenseIndex  # noqa: E402
from manual_qa.evaluation import (auroc, best_threshold, bootstrap_ci, first_hit_rank,  # noqa: E402
                                  load_questions, retrieval_metrics)
from manual_qa.pdf import load_pages  # noqa: E402
from manual_qa.retrieve import Retriever, pages_in_order, rrf  # noqa: E402

LANGS = ("en", "hi", "te")
SIZES = (60, 120, 250)
TRANSLATIONS = "eval/translations_nllb.jsonl"


def nllb_translations(questions):
    """English versions of the Hindi and Telugu questions, cached in eval/ so the benchmark runs without NLLB."""
    cache = {}
    if os.path.exists(TRANSLATIONS):
        for line in open(TRANSLATIONS, encoding="utf-8"):
            r = json.loads(line)
            cache[(r["id"], r["lang"])] = r["text"]
    todo = [(q["id"], lang, q[lang]) for q in questions for lang in ("hi", "te") if (q["id"], lang) not in cache]
    if todo:
        from manual_qa.translate import translate
        for lang in ("hi", "te"):
            items = [t for t in todo if t[1] == lang]
            for (qid, _, _), en in zip(items, translate([t[2] for t in items], lang, "en")):
                cache[(qid, lang)] = en
        with open(TRANSLATIONS, "w", encoding="utf-8", newline="\n") as f:
            for (qid, lang), text in sorted(cache.items()):
                f.write(json.dumps({"id": qid, "lang": lang, "text": text}, ensure_ascii=False) + "\n")
    return cache


def run_system(name, questions, lang, chunks, bm25_r, dense_by_model, translations, hybrid_model):
    """Chunk scores and abstention confidence for each question under one system."""
    out = []
    for q in questions:
        text = q[lang]
        if name.startswith("nllb") and lang != "en":
            text = translations[(q["id"], lang)]
        if name in ("bm25", "nllb-bm25"):
            s = bm25_r.bm25.scores(text)
            conf = float(s.max())
        elif name.startswith("dense:"):
            s = dense_by_model[name.split(":", 1)[1]].scores(text)
            conf = float(s.max())
        elif name in ("hybrid", "nllb-hybrid"):
            d = dense_by_model[hybrid_model].scores(text)
            s = rrf([bm25_r.bm25.scores(text), d])
            conf = float(d.max())
        else:
            raise ValueError(name)
        out.append((pages_in_order(chunks, s, 10), conf))
    return out


def main():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    pages = load_pages(ensure_manual())
    qs = load_questions("eval/questions.jsonl")
    dev = [q for q in qs if q["split"] == "dev"]
    test = [q for q in qs if q["split"] == "test"]
    translations = nllb_translations(qs)
    report = {"n_pages": len(pages), "n_toc_pages_skipped": sum(p.is_toc for p in pages),
              "questions": {"dev": len(dev), "test": len(test),
                            "test_answerable": sum(q["answerable"] for q in test)}}

    # 1. Chunk size, chosen on dev: mean MRR of the e5-small hybrid over the three languages.
    dev_ans = [q for q in dev if q["answerable"]]
    size_scores = {}
    for size in SIZES:
        chunks = chunk_pages(pages, size=size, overlap=size // 4)
        r = Retriever(chunks)
        dense = {"e5-small": DenseIndex([c.with_context() for c in chunks], "e5-small")}
        mrrs = []
        for lang in LANGS:
            res = run_system("hybrid", dev_ans, lang, chunks, r, dense, translations, "e5-small")
            mrrs.append(retrieval_metrics([first_hit_rank(p, q["pages"]) for (p, _), q in zip(res, dev_ans)])["mrr@10"])
        size_scores[size] = float(np.mean(mrrs))
    size = max(size_scores, key=size_scores.get)
    report["dev_chunk_size_mrr"] = size_scores
    report["chunk_size"] = size

    chunks = chunk_pages(pages, size=size, overlap=size // 4)
    r = Retriever(chunks)
    dense = {m: DenseIndex([c.with_context() for c in chunks], m) for m in MODELS}
    report["n_chunks"] = len(chunks)

    # 2. Dense model for the hybrid, chosen on dev.
    dev_dense = {}
    for m in MODELS:
        mrrs = []
        for lang in LANGS:
            res = run_system(f"dense:{m}", dev_ans, lang, chunks, r, dense, translations, m)
            mrrs.append(retrieval_metrics([first_hit_rank(p, q["pages"]) for (p, _), q in zip(res, dev_ans)])["mrr@10"])
        dev_dense[m] = float(np.mean(mrrs))
    hybrid_model = max(dev_dense, key=dev_dense.get)
    report["dev_dense_mrr"] = dev_dense
    report["hybrid_dense_model"] = hybrid_model

    # 3. Test results for every system and language.
    systems = ["bm25"] + [f"dense:{m}" for m in MODELS] + ["hybrid", "nllb-bm25", "nllb-hybrid"]
    test_ans = [q for q in test if q["answerable"]]
    results, per_question = {}, {}
    for name in systems:
        for lang in LANGS:
            if name.startswith("nllb") and lang == "en":
                continue
            res = run_system(name, test_ans, lang, chunks, r, dense, translations, hybrid_model)
            ranks = [first_hit_rank(p, q["pages"]) for (p, _), q in zip(res, test_ans)]
            m = retrieval_metrics(ranks)
            rr = np.array([0.0 if x is None or x > 10 else 1.0 / x for x in ranks])
            h5 = np.array([x is not None and x <= 5 for x in ranks], dtype=float)
            m["mrr@10_ci"] = bootstrap_ci(rr)
            m["hit@5_ci"] = bootstrap_ci(h5)
            results[f"{name}|{lang}"] = m
            per_question[f"{name}|{lang}"] = {"rr": rr.tolist(), "ranks": ranks, "top": [p[:3] for p, _ in res]}
    report["test"] = results

    # 4. Paired comparisons on the same questions (bootstrap over questions).
    def paired(a, b):
        da = np.array(per_question[a]["rr"]) - np.array(per_question[b]["rr"])
        return {"diff": float(da.mean()), "ci": bootstrap_ci(da)}
    best_dense = f"dense:{hybrid_model}"
    report["paired_mrr"] = {
        **{f"hybrid vs {best_dense} ({lang})": paired(f"hybrid|{lang}", f"{best_dense}|{lang}") for lang in LANGS},
        **{f"nllb-hybrid vs hybrid ({lang})": paired(f"nllb-hybrid|{lang}", f"hybrid|{lang}") for lang in ("hi", "te")},
    }

    # 5. Abstention: answer only if the top dense similarity clears a threshold fitted on dev.
    final = "nllb-hybrid"
    abst = {}
    conf_dev = {True: [], False: []}
    for lang in LANGS:
        sysname = final if lang != "en" else "hybrid"
        for q, (_, c) in zip(dev, run_system(sysname, dev, lang, chunks, r, dense, translations, hybrid_model)):
            conf_dev[q["answerable"]].append(c)
    t = best_threshold(np.array(conf_dev[True]), np.array(conf_dev[False]))
    for lang in LANGS:
        sysname = final if lang != "en" else "hybrid"
        res = run_system(sysname, test, lang, chunks, r, dense, translations, hybrid_model)
        pos = np.array([c for q, (_, c) in zip(test, res) if q["answerable"]])
        neg = np.array([c for q, (_, c) in zip(test, res) if not q["answerable"]])
        abst[lang] = {"auroc": auroc(pos, neg), "answered_answerable": float(np.mean(pos >= t)),
                      "abstained_unanswerable": float(np.mean(neg < t))}
    report["abstention"] = {"threshold": t, "by_language": abst}

    # 6. Latency of one hybrid query on CPU (median of the English test questions).
    times = []
    for q in test_ans[:30]:
        t0 = time.perf_counter()
        s = rrf([r.bm25.scores(q["en"]), dense[hybrid_model].scores(q["en"])])
        pages_in_order(chunks, s, 5)
        times.append(time.perf_counter() - t0)
    report["latency_ms_median"] = float(np.median(times) * 1000)

    os.makedirs("reports", exist_ok=True)
    with open("reports/results.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    write_markdown(report, systems)
    write_failures(test_ans, per_question, translations)
    print(json.dumps({k: report[k] for k in ("chunk_size", "hybrid_dense_model", "abstention")}, indent=2))


NAMES = {"bm25": "BM25 (question as typed)", "dense:minilm": "Dense: multilingual MiniLM-L12",
         "dense:e5-small": "Dense: multilingual-e5-small", "dense:e5-base": "Dense: multilingual-e5-base",
         "hybrid": "Hybrid: BM25 + dense (RRF)", "nllb-bm25": "NLLB → English, then BM25",
         "nllb-hybrid": "NLLB → English, then hybrid"}


def write_markdown(rep, systems):
    def cell(m):
        lo, hi = m["mrr@10_ci"]
        return f"{m['hit@1']:.2f} / {m['hit@5']:.2f} / {m['mrr@10']:.3f} ({lo:.2f}–{hi:.2f})"
    lines = ["# Retrieval results", "",
             f"Test questions: {rep['questions']['test_answerable']} answerable "
             f"(+ {rep['questions']['test'] - rep['questions']['test_answerable']} unanswerable for abstention), "
             f"each in English, Hindi and Telugu. Manual: {rep['n_pages']} pages, {rep['n_toc_pages_skipped']} "
             f"table-of-contents pages skipped, {rep['n_chunks']} chunks of {rep['chunk_size']} words.", "",
             "Cells: page Hit@1 / Hit@5 / MRR@10 (95% bootstrap interval for MRR over questions).", "",
             "| system | English | Hindi | Telugu |", "|---|---|---|---|"]
    for s in systems:
        row = [NAMES[s]]
        for lang in LANGS:
            m = rep["test"].get(f"{s}|{lang}")
            row.append(cell(m) if m else "same as above")
        lines.append("| " + " | ".join(row) + " |")
    lines += ["", f"Chosen on dev: chunk size {rep['chunk_size']} words (dev MRR by size: "
              + ", ".join(f"{k}: {v:.3f}" for k, v in rep["dev_chunk_size_mrr"].items())
              + f"); hybrid dense model {rep['hybrid_dense_model']} (dev MRR: "
              + ", ".join(f"{k}: {v:.3f}" for k, v in rep["dev_dense_mrr"].items()) + ").", "",
              "## Paired differences in MRR@10 (test, bootstrap over questions)", "",
              "| comparison | difference | 95% interval |", "|---|---|---|"]
    for k, v in rep["paired_mrr"].items():
        lines.append(f"| {k} | {v['diff']:+.3f} | {v['ci'][0]:+.3f} to {v['ci'][1]:+.3f} |")
    a = rep["abstention"]
    lines += ["", "## Abstention on questions the manual does not answer", "",
              f"Answer only if the top dense similarity is at least {a['threshold']:.3f} (fitted on dev). "
              "English uses the hybrid; Hindi and Telugu the NLLB hybrid.", "",
              "| language | AUROC | answerable questions answered | unanswerable questions declined |",
              "|---|---|---|---|"]
    for lang, v in a["by_language"].items():
        lines.append(f"| {lang} | {v['auroc']:.2f} | {v['answered_answerable']:.0%} | {v['abstained_unanswerable']:.0%} |")
    lines += ["", f"Median hybrid query latency on CPU: {rep['latency_ms_median']:.0f} ms."]
    with open("reports/retrieval.md", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def write_failures(test_ans, per_question, translations):
    lines = ["# Where the best system misses", "",
             "Test questions whose gold page is not in the top 5 for the system used in the app "
             "(hybrid for English, NLLB hybrid for Hindi and Telugu).", ""]
    for lang in LANGS:
        key = f"{'hybrid' if lang == 'en' else 'nllb-hybrid'}|{lang}"
        pq = per_question[key]
        misses = [(q, top, rank) for q, top, rank in zip(test_ans, pq["top"], pq["ranks"]) if rank is None or rank > 5]
        lines += [f"## {lang}: {len(misses)} of {len(test_ans)}", ""]
        for q, top, rank in misses:
            extra = f" (NLLB: \"{translations[(q['id'], lang)]}\")" if lang != "en" else ""
            lines.append(f"- `{q['id']}` {q[lang]}{extra} — gold p{q['pages']}, got p{top}, gold rank {rank or '>10'}")
        lines.append("")
    with open("reports/failures.md", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
