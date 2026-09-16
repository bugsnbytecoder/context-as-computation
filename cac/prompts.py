from __future__ import annotations

PROMPT_ID = "oracle_gate1_fixed_v1"

SYSTEM_PROMPT = (
    "You are answering a multiple-choice question using only the documents provided. "
    "Choose exactly one option among A, B, C, D, or E. "
    "Do not use information that is not in the documents."
)

USER_TEMPLATE = """--------------BEGIN DOCUMENTS--------------
{documents}
--------------END DOCUMENTS--------------

Question:
{question}

Options:
A: {answer_a}
B: {answer_b}
C: {answer_c}
D: {answer_d}
E: {answer_e}

Reply with one sentence in this exact form:
The correct answer is X: <option text>
where X is A, B, C, D, or E.
"""

DOC_SEPARATOR = "\n\n-------------- NEW DOCUMENT --------------\n\n"

LLAMA_PROMPT_ID = "llama32_3b_mcq_v1"

LLAMA_SYSTEM_PROMPT = (
    "You are answering a multiple-choice question using only the documents provided. "
    "Choose exactly one option among A, B, C, D, or E. "
    "Do not use information that is not in the documents. "
    "Do not write hidden reasoning, analysis tags, or a scratchpad. "
    "Reply with the required answer sentence only."
)

LLAMA_USER_TEMPLATE = """--------------BEGIN DOCUMENTS--------------
{documents}
--------------END DOCUMENTS--------------

Question:
{question}

Options:
A: {answer_a}
B: {answer_b}
C: {answer_c}
D: {answer_d}
E: {answer_e}

Reply with one sentence in this exact form:
The correct answer is X: <option text>
where X is A, B, C, D, or E.
"""

TEMPLATES = {
    PROMPT_ID: {
        "system": SYSTEM_PROMPT,
        "user": USER_TEMPLATE,
        "separator": DOC_SEPARATOR,
    },
    LLAMA_PROMPT_ID: {
        "system": LLAMA_SYSTEM_PROMPT,
        "user": LLAMA_USER_TEMPLATE,
        "separator": DOC_SEPARATOR,
    },
}


def render_user_prompt(item: dict, documents: str, prompt_id: str = PROMPT_ID) -> str:
    tmpl = TEMPLATES[prompt_id]["user"]
    return tmpl.format(
        documents=documents,
        question=item["question"],
        answer_a=item["answer_a"],
        answer_b=item["answer_b"],
        answer_c=item["answer_c"],
        answer_d=item["answer_d"],
        answer_e=item["answer_e"],
    )


def build_messages(item: dict, documents: str, prompt_id: str = PROMPT_ID) -> list[dict[str, str]]:
    spec = TEMPLATES[prompt_id]
    return [
        {"role": "system", "content": spec["system"]},
        {"role": "user", "content": render_user_prompt(item, documents, prompt_id)},
    ]
