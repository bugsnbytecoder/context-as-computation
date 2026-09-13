# Groq usage policy

**Project:** Context as Computation  
**Status:** Groq is an **optional remote-inference resource**. It is **not** approved for Context Baseline Pilot 1 or Oracle Gate 1.  
**Date recorded:** 12–13 September 2026

This document does not contain API keys or any partial representation of a key. The live secret lives only in the project-root `.env` file, which must never be copied into experiment folders, notebooks, workbooks, Zotero, logs, or Git.

## 1. What Groq is in this project

Groq, when used, is a **third-party remote API**. Results from Groq are **remote API inference**, not local edge inference on the M3 MacBook Air.

Remote API accuracy, latency, and cost are **not** substitutes for:

- local MLX latency
- Metal / unified-memory measurement
- energy or on-device deployment claims

Do not mix Groq timings or memory figures with local M3 edge measurements.

## 2. Security requirements

The key name is `GROQ_API_KEY`. Load it only when an **approved** experiment specifically requires Groq, through environment-variable handling such as `python-dotenv` reading the **project-root** `.env`. Never hardcode the key.

Never:

- Display, print, or return the key in a report
- Copy it into source code
- Put it in a command-line argument
- Store it in JSON, YAML, logs, notebooks, workbooks, Zotero, or result files
- Commit it to Git
- Send it to any service other than the official Groq API
- Copy the `.env` file into an experiment folder

A safe `.env.example` may contain only `GROQ_API_KEY=` with no value. The root `.gitignore` must exclude `.env` and `.env.*` secret files (with `.env.example` allowed). If `.env` is ever tracked by Git, treat that as a security incident: stop, do not expose contents, and untrack it without rewriting public history unless Nirman directs a recovery plan.

## 3. When Groq may be used

Groq is optional. Do **not** use it automatically for every task.

Use Groq only when **all** of the following hold:

- Its role is explicitly defined in the experimental protocol
- The exact Groq model ID is verified from **current official documentation** immediately before use (IDs and availability change)
- Model parameters and decoding settings are recorded
- The dataset license permits transmission to a third-party API
- Inputs contain no PHI, restricted clinical notes, or private data
- API data-handling and retention terms have been checked
- The result is labeled as remote API inference
- Cost and rate limits have been considered
- Nirman has approved **that specific** experimental use

Before the **first** experimental use, produce a short approval proposal with:

- Exact Groq model ID
- Model family and reported size
- Current availability
- Context window
- Official documentation link
- Dataset information that would be transmitted
- Confirmation that transmission is permitted
- Prompt and decoding settings
- Estimated request count and cost
- What scientific question the API condition answers
- Confounding factors
- Why a local model cannot serve the same role
- What metrics will and will not be compared

Do not send benchmark examples to Groq until that proposal is approved.

## 4. Permitted future roles (after separate approval)

After the local Context Baseline Pilot is complete, Groq **may be considered** for:

- A larger-model reference condition
- A separate external-server performance comparison
- Verification of whether conclusions are model-specific

Pin the model ID used in that run. Re-check current Groq documentation before every new Groq experiment. Do not assume a previously written ID is still valid.

## 5. Prohibited uses

Groq must **not** be used for:

- MIMIC, n2c2, or other restricted clinical data without written permission
- Any identifiable patient information
- Measuring local M3 latency, memory, energy, or edge deployment
- Silently replacing the approved local model
- Selecting results based on which model performs best after repeated unplanned trials
- Generating or fabricating citations
- Evaluating its own outputs as the sole judge
- The current BM25 / context baseline pilot (Context Baseline Pilot 1)
- Oracle Gate 1 (local MLX only; do not restart or replace it with Groq)

## 6. Current experiment (Context Baseline Pilot 1)

Continue and complete Context Baseline Pilot 1 using **only**:

`mlx-community/Qwen2.5-1.5B-Instruct-4bit`

Run it locally through MLX on the M3 MacBook Air. Do **not** call Groq during:

- Long same-patient context
- Repository-head truncation
- Random context
- BM25 retrieval
- Accuracy calculation
- Retrieval evaluation
- Local latency or memory measurement

This preserves comparability with Oracle Gate 1.

## 7. Loading the key (approved Groq experiments only)

When an approved Groq experiment exists, load from the project root, for example:

```python
from pathlib import Path
from dotenv import load_dotenv
import os

ROOT = Path(__file__).resolve().parents[N]  # project root Context_as_Computation
load_dotenv(ROOT / ".env")
key = os.environ.get("GROQ_API_KEY")
if not key:
    raise RuntimeError("GROQ_API_KEY is missing; expected in project-root .env")
```

Do not log `key`. Do not pass it on the process command line. Send it only as required by the official Groq client/API over HTTPS to Groq.
