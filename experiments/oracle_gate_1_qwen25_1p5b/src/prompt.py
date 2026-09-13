"""Single fixed prompt for Oracle Gate 1. Do not vary this template during the gate."""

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


def build_user_prompt(item: dict) -> str:
    documents = DOC_SEPARATOR.join(d["text"] for d in item["best_available_documents"])
    return USER_TEMPLATE.format(
        documents=documents,
        question=item["question"],
        answer_a=item["answer_a"],
        answer_b=item["answer_b"],
        answer_c=item["answer_c"],
        answer_d=item["answer_d"],
        answer_e=item["answer_e"],
    )


def build_messages(item: dict) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(item)},
    ]
