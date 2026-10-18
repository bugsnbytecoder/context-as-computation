# Tables

## Table 1. Dataset and population summary

| Dataset | What was used | Role |
|---|---|---|
| LongHealth | 20 fictional patients, 400 questions, all scored | Development and exploratory evidence. No untouched confirmation set. |
| Stage B | 40 questions, 4 patients | Development budget sweep. |
| Stage C | 160 questions, 16 other patients | Expanded exploratory budget sweep. |
| Questions 0–9 pool | 200 items, 20 patients | Flip description and exploratory 1B curve. Not the Stage C primary analysis. |
| Questions 10–19 | 200 items, 20 patients | Reranker comparison inside already used patients. |
| Synthetic benchmark | 60 fictional items | Mechanism evidence. Not clinical. |
| PubMedQA PQA-L | 1,000 abstracts reviewed; 66 Tier A pairs | Feasibility failure. Confirmation split unopened. No inference. |
| EHRNoteQA | 770 confirmation patients scored | Common benefit on the frozen contrast. Not clinical validation. |

## Table 2. Models and hardware

| Model | Revision | Quantization | Where used |
|---|---|---|---|
| Llama 3.2 1B Instruct | `9213176726f574b556790deb65791e0c5aa438b6` | MLX 4-bit affine group 64 | Exploratory scale curve; synthetic benchmark; 20-card pilot |
| Llama 3.2 3B Instruct | `0cb88a4f764b7a12671c53f0838cd831a0843b95` | MLX 4-bit affine group 64 | Stage B, Stage C, reranker, scale curve, pilot, synthetic benchmark |
| Llama 3.1 8B Instruct | `0e9e39f249a16976918f6564b8830bc894c89659` | MLX 4-bit affine group 64 | Synthetic benchmark, 20-card pilot, and EHRNoteQA. No LongHealth budget curve. |

Runtime: MLX 0.32.2, MLX-LM 0.31.3, one local Mac, one model at a time. Memory figures are peak Metal.

## Table 3. Completed experiment matrix

| Experiment | Population | Model | Status |
|---|---|---|---|
| Stage A runner | Synthetic fixtures | 3B | Completed validation. No LongHealth. |
| Stage B | 40 items, 4 patients | 3B | Completed, exploratory |
| Stage C | 160 items, 16 patients | 3B | Completed, exploratory |
| 4K-to-8K coding | 44 cards from 200 items | 3B answers already saved | Completed as description, not causes |
| Quality-aware BM25 | 200 items, questions 10–19 | 3B | Completed, negative |
| 1B versus 3B curve | 200 items, questions 0–9 | 1B new, 3B saved | Completed, exploratory |
| 50-card span gate | 50 cards | No new accuracy calls | Failed |
| 20-card pilot | 20 cards | 1B, 3B, 8B | Completed, no reliable signal |
| Synthetic benchmark | 60 fictional items | 1B, 3B, 8B | Completed |
| PubMedQA contradiction | 401 development candidates | None | Feasibility failure, closed |
| EHRNoteQA Stage E2 | 770 confirmation patients, three local models | Full minus 2,048 on 547 changed-context items | Common benefit. 3B +11.3 points, 8B +9.1 points. 1B +0.4 points. |

## Table 4. Main quantitative results

| Result | Value | Source |
|---|---|---|
| Stage C, 0 / 512 / 1K / 2K / 4K / 8K / max | 5.0% / 63.125% / 68.75% / 70.625% / 70.625% / 67.5% / 70.625% | `stage_c_sanitized_aggregates.json` |
| Stage C mean effective tokens at requested maximum | 11346.5875 | same |
| 4K to 8K flips, pooled 200 | 17 correct-to-incorrect, 10 reverse | `performance_drop_sanitized_aggregates.json` |
| Combined 8K minus BM25 8K | −0.5 percentage points, interval includes zero | `quality_aware_bm25_sanitized_aggregates.json` |
| 1B peak / 3B peak on questions 0–9 | 40.5% at 1,024 / 73.0% at 4,096 | `rq3_model_scale_sanitized_aggregates.json` |
| Synthetic contradiction, 3B and 8B | −20 and −48.3 percentage points | `synthetic_mechanism_results.json` |
| Synthetic staleness, 3B and 8B | −80 and −35 percentage points | same |
| PubMedQA Tier A | 66, minimum 250 | `pubmedqa_closeout.json` |

## Table 5. Claim classes

| Class | Examples |
|---|---|
| Confirmed inside EHRNoteQA | 3B +11.3 and 8B +9.1 points on 547 changed-context confirmation items. |
| Replicated inside EHRNoteQA | Positive 3B and 8B direction in development and confirmation. |
| Different across datasets | LongHealth 3B maximum-versus-2,048 point difference was zero. |
| Supported, with a narrow population | Synthetic contradiction and staleness for 3B and 8B. The maximum LongHealth budget was shorter than 16,384 document tokens. |
| Descriptive | Stage B and Stage C accuracy curves. Latency and memory rise with length. |
| Exploratory | 4K-to-8K coding. 1B-versus-3B curve. The post-hoc Level 1 / Level 2 budget rule. |
| Contradicted | The tested quality-aware reranker. Context substituting for scale. |
| Blocked | Further EHRNoteQA experiments. PubMedQA inference. LongHealth Tasks 2 and 3. A new adaptive-policy experiment. |
| Unsupported | The central hypothesis. A confirmed LongHealth harm effect. A clinical mechanism. A proven cause of the dataset difference. |

## Table 6. Research-question status

| Question | Status |
|---|---|
| RQ1. When does additional clinical context become harmful? | Partially completed. Help and flat regions are described. Causes are not established. |
| RQ2. Can context be selected using both clinical utility and computational cost? | Contradicted by the tested reranker. No successful compression-aware method. |
| RQ3. To what extent can context quality substitute for model scale? | Partially completed. Usefulness differs by model. Substitution is unsupported. |
| RQ4. How should context selection adapt to edge-device conditions? | Not completed. The level rule is an exploratory reading of saved answers. |

## Table 7. Dataset-generalization status

| Dataset | Status |
|---|---|
| LongHealth | Fully used exploratory evidence. Maximum context did not beat 2,048 tokens for 3B. |
| Synthetic benchmark | Closed mechanism evidence. Not a clinical dataset. |
| PubMedQA | Reviewed secondary dataset. Contradiction path closed. Not a completed model evaluation. |
| EHRNoteQA | Confirmation complete. Common benefit for 3B and 8B. |
| MedMCQA | Literature comparison only. Not scored in this project. |
