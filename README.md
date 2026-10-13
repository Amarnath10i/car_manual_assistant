# Car Manual Assistant

**Ask a car owner's manual a question in English, Hindi or Telugu and get the pages that answer it with the best-matching excerpt, or an honest "not covered".**

Built for the Maruti Suzuki Dzire owner's manual. Maruti distributes that PDF only through its app, so the benchmark uses the **Hyundai Aura** (Aug 2023 onward) owner's manual instead: the Dzire's direct compact-sedan rival, published by Hyundai India at a stable URL. The code works on any owner's manual PDF; upload yours in the app.

## Results

91 questions written against the 416-page manual, each in English, Hindi and Telugu, with the page(s) that answer them: 75 answerable and 16 the manual does not answer (price, mileage, Android Auto, boot space…). Chunk size, the dense model and the abstention threshold were chosen on 30 dev questions; everything below is on the **61 test questions**. Hit@5 = the answering page is among the top 5 pages retrieved. Full tables, intervals and the per-question misses: [`reports/`](reports/).

| retrieval | English | Hindi | Telugu |
|---|---|---|---|
| BM25 on the question as typed | 0.86 | 0.12 | 0.12 |
| Dense, multilingual-e5-small (cross-lingual) | 0.86 | 0.80 | 0.60 |
| Hybrid BM25 + dense (reciprocal rank fusion) | **0.92** | 0.38 | 0.34 |
| NLLB-200 translation to English, then hybrid | n/a | **0.84** | **0.80** |

- **Translate-then-retrieve wins for Indian languages.** Over the untranslated hybrid, it adds +0.41 MRR for both Hindi and Telugu (paired 95% intervals +0.28 to +0.53). Over cross-lingual dense retrieval alone, it lifts Telugu Hit@5 from 0.60 to 0.80.
- **Naive hybrid search hurts cross-lingual queries.** BM25 has no words in common with a Devanagari or Telugu question, so its ranking is near random, and fusing it in drops Hindi Hit@5 from 0.80 to 0.38. The app therefore uses dense retrieval alone when it does not translate.
- **It knows when it doesn't know.** Declining when the top dense similarity is below a threshold fitted on dev separates answerable from unanswerable questions with AUROC 0.95 (English), 0.94 (Hindi) and 0.91 (Telugu). It answers 86–94% of answerable test questions and declines 82–91% of unanswerable ones.
- **Smaller was better.** multilingual-e5-small beat e5-base on dev and was chosen; paraphrase-multilingual-MiniLM, which has no Telugu training data, reaches 0.10 Hit@5 in Telugu.
- **What still fails** ([`reports/failures.md`](reports/failures.md)):
  - **Spec tables.** "Which brake fluid?" is answered by a numbers-only table on page 31, while prose pages that refer to it rank higher.
  - **Translation slips.** NLLB writes "break fluid" and "tire trade".
  - **Information spread across pages.** "Start an AMT car in N" is on a warning-message page, not in the AMT chapter.
- **Fast enough.** A hybrid query takes about 21 ms on a laptop CPU.

## How it works

```
question ─► language (script) ─► Hindi/Telugu: NLLB-200 → English
                                        │
manual PDF ─► page text ─► repair ─► chunks (250 words, within a page) ─► BM25 + multilingual-e5 ─► RRF
                                                                                         │
                         top dense similarity < threshold ─► "the manual doesn't cover this"
                         otherwise ─► top pages + best-matching excerpt (+ NLLB translation, shown beside the English)
                                     (optional: Gemini / Ollama writes the answer from the same passages)
```

Real-manual problems the ingestion handles ([`manual_qa/pdf.py`](manual_qa/pdf.py)):
- **Garbled headings.** Section headings are set in fonts whose character map is shifted by 29 code points (`5(&200(1'('` for "RECOMMENDED"). They are decoded only when the decoded words are real words of the manual, so tyre sizes and part numbers stay intact.
- **Table-of-contents pages** repeat every topic with no content and were crowding out real pages, so they are skipped.
- **Figure reference codes** (`OAI3059005`) are removed.

## Run

```bash
pip install -r requirements.txt
streamlit run app.py                # downloads the manual and the models on first use
python scripts/evaluate.py          # rebuilds reports/ (about 15 minutes on a CPU, plus ~3 GB of model downloads)
pytest                              # parsing, chunking, BM25, fusion, metrics; no downloads
```

The benchmark manual is downloaded from Hyundai's site and checked against its SHA-256 hash, so the gold page numbers always refer to the same edition; it is never committed. To answer with an LLM instead of extracted sentences, set `GEMINI_API_KEY` (or run Ollama locally) and pick it in the sidebar.

## Layout

```
app.py                  Streamlit app: ask, cited answers, benchmark tab
manual_qa/
  pdf.py                page extraction, heading repair, TOC detection
  chunking.py           page-bounded overlapping chunks
  bm25.py               Okapi BM25
  dense.py              multilingual sentence embeddings with an on-disk cache
  retrieve.py           reciprocal rank fusion, page ranking
  translate.py          NLLB-200 (600M distilled) between English, Hindi and Telugu
  answer.py             abstention, sentence extraction, optional LLM answer
  evaluation.py         Hit@k, MRR, bootstrap intervals, AUROC
eval/questions.jsonl    91 questions × 3 languages with gold pages and reference answers
eval/translations_nllb.jsonl   cached NLLB translations, so the benchmark runs without NLLB
scripts/evaluate.py     the benchmark
reports/                results, chosen settings, failure analysis
```

## Limitations

- **Unreviewed translations.** The Hindi and Telugu questions were written as translations of the English set and have not yet been checked by native speakers.
- **Retrieval only.** The benchmark measures retrieval and abstention. Generated answers (LLM mode) are not scored.
- **Back-translation can flip safety instructions.** In testing, NLLB rendered an excerpt's "turn the engine off" as "turn the engine on" in Telugu. The app therefore always shows the English excerpt and the page next to any translation.
- **One manual.** Results come from a single manual; the Dzire manual has a different layout and may need its own heading repair.
- **Licences.** NLLB-200 weights are CC-BY-NC 4.0 (non-commercial); the multilingual-e5 models are MIT.
