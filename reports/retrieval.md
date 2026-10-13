# Retrieval results

Test questions: 50 answerable (+ 11 unanswerable for abstention), each in English, Hindi and Telugu. Manual: 416 pages, 20 table-of-contents pages skipped, 543 chunks of 250 words.

Cells: page Hit@1 / Hit@5 / MRR@10 (95% bootstrap interval for MRR over questions).

| system | English | Hindi | Telugu |
|---|---|---|---|
| BM25 (question as typed) | 0.56 / 0.86 / 0.687 (0.58–0.79) | 0.08 / 0.12 / 0.094 (0.03–0.17) | 0.08 / 0.12 / 0.094 (0.03–0.17) |
| Dense: multilingual-e5-small | 0.58 / 0.86 / 0.719 (0.62–0.81) | 0.46 / 0.80 / 0.597 (0.49–0.71) | 0.40 / 0.60 / 0.494 (0.38–0.62) |
| Dense: multilingual-e5-base | 0.64 / 0.86 / 0.740 (0.64–0.84) | 0.52 / 0.78 / 0.624 (0.51–0.74) | 0.38 / 0.62 / 0.470 (0.35–0.59) |
| Dense: multilingual MiniLM-L12 | 0.42 / 0.76 / 0.547 (0.44–0.66) | 0.18 / 0.36 / 0.289 (0.19–0.39) | 0.02 / 0.10 / 0.054 (0.01–0.11) |
| Hybrid: BM25 + dense (RRF) | 0.62 / 0.92 / 0.737 (0.64–0.83) | 0.18 / 0.38 / 0.272 (0.17–0.38) | 0.18 / 0.34 / 0.247 (0.15–0.35) |
| NLLB → English, then BM25 | same as above | 0.56 / 0.76 / 0.653 (0.53–0.76) | 0.58 / 0.76 / 0.658 (0.54–0.77) |
| NLLB → English, then hybrid | same as above | 0.56 / 0.84 / 0.682 (0.57–0.78) | 0.54 / 0.80 / 0.658 (0.54–0.76) |

Chosen on dev: chunk size 250 words (dev MRR by size: 60: 0.381, 120: 0.365, 250: 0.384); hybrid dense model e5-small (dev MRR: e5-small: 0.488, e5-base: 0.432, minilm: 0.271).

## Paired differences in MRR@10 (test, bootstrap over questions)

| comparison | difference | 95% interval |
|---|---|---|
| hybrid vs dense:e5-small (en) | +0.018 | -0.052 to +0.080 |
| hybrid vs dense:e5-small (hi) | -0.325 | -0.459 to -0.199 |
| hybrid vs dense:e5-small (te) | -0.247 | -0.375 to -0.130 |
| nllb-hybrid vs hybrid (hi) | +0.410 | +0.277 to +0.530 |
| nllb-hybrid vs hybrid (te) | +0.411 | +0.286 to +0.534 |

## Abstention on questions the manual does not answer

Answer only if the top dense similarity is at least 0.838 (fitted on dev). English uses the hybrid; Hindi and Telugu the NLLB hybrid.

| language | AUROC | answerable questions answered | unanswerable questions declined |
|---|---|---|---|
| en | 0.95 | 94% | 91% |
| hi | 0.94 | 86% | 91% |
| te | 0.91 | 90% | 82% |

Median hybrid query latency on CPU: 21 ms.
