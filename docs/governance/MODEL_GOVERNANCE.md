# Model governance

**Effective:** 2026-09-14  
**Reviewer:** Nirman Khadka (planning record; not a legal opinion)  
**Sources of restriction (keep separate):**

1. **Professor instruction (this project).** Dr. Yunhe Feng instructed Nirman not to use open-source models released by Chinese companies, and asked for alternatives such as Llama, Mistral, GPT-OSS, or other open-weight models.
2. **Texas DIR prohibited technologies.** Published for **state-owned devices and networks** (and personal devices used to conduct state business under the statewide plan). List includes Alibaba, DeepSeek, Baichuan, MiniMax, Moonshot AI, Zhipu/Z.ai, Beijing Academy of Artificial Intelligence, Tencent, and “any subsidiary or affiliate.” Official page: https://dir.texas.gov/information-security/covered-applications-and-prohibited-technologies
3. **UNT System.** UNT System IT Compliance points to the DIR list for System-owned devices and personal devices used for official UNT System business, and to UNT System Regulation 06.5000. Official page: https://technology.untsystem.edu/divisions/citc/it-compliance/prohibited-technologies.php  
   THECB also publishes a Higher Education Research Security Council software/developer list (HB 127 / Texas Education Code §51B.251): https://www.highered.texas.gov/prohibited-software-applications-developers/

This document **does not** decide whether Nirman’s MacBook Air is a state-owned device, whether a particular Hugging Face download is “installation” of a listed technology, or whether a historical local cache must be deleted. Those questions belong to UNT IT Compliance / the institution, not to this repository.

## Historical Qwen record (do not delete)

Qwen2.5 1.5B and 3B (Alibaba / Qwen team; local MLX 4-bit) were used for Stage-1 development and the reserved Task-1 run **before** this professor restriction was recorded.

- Future Qwen (and other disallowed) **execution is stopped**.
- Artifacts, workbook sheets, Zotero notes, commits, and protocol hashes are **retained** for reproducibility.
- Those results are **policy-excluded preliminary evidence**. They are **not** the project’s final compliant evaluation.

Pinned historical readers (verification only; loads blocked):

| ID | Repository | Revision |
|---|---|---|
| qwen25_3b | mlx-community/Qwen2.5-3B-Instruct-4bit | 4f83f8f146fdf28b512a06562b671d7af4fab457 |
| qwen25_1p5b | mlx-community/Qwen2.5-1.5B-Instruct-4bit | 8b403126fc14f14cfc99bb4cfa72ecbc129ea677 |

Dense Retrieval Pilot 1 used `BAAI/bge-small-en-v1.5` (BAAI is on the DIR software list). That embedding load is also blocked for future execution; the completed pilot remains on disk.

## Fail-closed provenance for future experiments

Every **new** executable model configuration must include:

- model developer, parent organization, country or jurisdiction
- official model repository, exact revision, license
- weight source, quantization source
- approval status, approval evidence, policy review date

Execution rejects Qwen, Alibaba, DeepSeek, other catalog hits, and unknown/unverified provenance. Community MLX/GGUF quants are **not** automatically trusted.

Historical configs without these fields still **load** for tests and audit. New MLX inference and weight loads are blocked.

Enforcement: `cac/model_policy.py`, `cac/mlx_infer.py`, `cac/embeddings.py`, `cac/reserved_reader.py` (`make_reserved_reader` without an injected dummy), `cac/run.py` (`prepare_run` when not dry-run).

Dummy backends and injected `DummyReservedReader` remain available so completed-run verification tests do not require prohibited weights.

## Groq

Groq remains unapproved. No Groq model ID is an approved live reader. The Groq adapter still refuses generation.
