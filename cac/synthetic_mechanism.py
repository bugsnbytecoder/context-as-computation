"""Deterministic nonclinical mechanism benchmark.

Items and gold answers come from programmatic templates. A symbolic
validator recomputes every gold letter from the structured facts.
"""

from __future__ import annotations

import hashlib
import random
from collections import Counter

from cac.llama31_feasibility import CLINICAL_TERMS

SEED = 20260930
FAMILY_SIZE = 20
LENGTHS = {"c1_short_clean": 1024, "c2_medium_neutral": 4096, "c3_long_neutral": 8192}
BUDGET_4K = 4096
STANDARD_START = 128
EARLY_LIMIT = int(0.05 * BUDGET_4K)
MIDDLE_LOW = int(0.45 * BUDGET_4K)
MIDDLE_HIGH = int(0.55 * BUDGET_4K)
LATE_LIMIT = int(0.95 * BUDGET_4K)
DISPERSION_GAP = 2048
COLORS = ("amber", "crimson", "ivory", "violet", "copper")
LETTERS = "ABCDE"
COMMON = (
    "c1_short_clean",
    "c2_medium_neutral",
    "c3_long_neutral",
    "c4_irrelevance",
    "c5_redundancy",
    "c6_contradiction",
    "c7_evidence_early",
    "c8_evidence_middle",
    "c9_evidence_late",
    "c10_lexical_lure",
)
TIMING_ITEMS = ("SF01", "SF02", "TM01", "CP01", "CP02")
TIMING_CONDITIONS = ("c1_short_clean", "c2_medium_neutral", "c3_long_neutral", "c6_contradiction")
BOOTSTRAP_REPS = 10000
SIGNAL_MARGIN = 0.10
AUTHORITY_RULE = "The registry outranks the side note."


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def contrast_seed(name: str) -> int:
    return int(hashlib.sha256(f"{SEED}:{name}".encode()).hexdigest()[:8], 16)


def _entity(family_index: int, family_code: str) -> str:
    offset = {"SF": 0, "TM": 20, "CP": 40}[family_code]
    number = offset + family_index
    return f"yard{chr(ord('a') + number // 26)}{chr(ord('a') + number % 26)}"


def _choices_for_colors() -> dict[str, str]:
    return {letter: COLORS[index] for index, letter in enumerate(LETTERS)}


def _place_gold(values: list[str], gold_value: str, gold_index: int) -> dict[str, str]:
    others = [value for value in values if value != gold_value]
    if gold_value not in values or len(others) != 4:
        raise RuntimeError("choices are not five distinct values")
    ordered = [None] * 5
    ordered[gold_index] = gold_value
    cursor = 0
    for index in range(5):
        if ordered[index] is None:
            ordered[index] = others[cursor]
            cursor += 1
    return {letter: ordered[index] for index, letter in enumerate(LETTERS)}


def symbolic_letter(spec: dict) -> str:
    """Recompute the gold letter from structured facts, not from prose."""
    choices = spec["choices"]
    if spec["family"] == "composition":
        expected = str(spec["crate_count"] + spec["bin_count"])
    elif spec["family"] == "temporal":
        latest = max(spec["days"], key=lambda row: row["day"])
        expected = latest["color"]
    else:
        expected = spec["registry_color"]
    matches = [letter for letter, text in choices.items() if text == expected]
    if len(matches) != 1:
        raise RuntimeError("symbolic gold is not unique")
    return matches[0]


def generate_specs() -> dict:
    rng = random.Random(SEED)
    tokens = [" garden", " clock", " book", " marble"]
    rng.shuffle(tokens)
    items = []
    for family, code in (("single_fact", "SF"), ("temporal", "TM"), ("composition", "CP")):
        for index in range(FAMILY_SIZE):
            gold_index = index % 5
            entity = _entity(index, code)
            lure_index = (gold_index + 1) % 5
            conflict_index = (gold_index + 2) % 5
            if family == "composition":
                crate = 2 + (index % 3)
                bin_count = 3 + (index % 4)
                total = crate + bin_count
                values = [str(total + offset) for offset in (-2, -1, 0, 1, 2)]
                choices = _place_gold(values, str(total), gold_index)
                spec = {
                    "item_id": f"{code}{index + 1:02d}",
                    "family": family,
                    "entity": entity,
                    "choices": choices,
                    "crate_count": crate,
                    "bin_count": bin_count,
                    "registry_color": None,
                    "days": None,
                }
            else:
                choices = _choices_for_colors()
                color = COLORS[gold_index]
                days = None
                if family == "temporal":
                    days = [
                        {"day": 1, "color": COLORS[(gold_index + 3) % 5]},
                        {"day": 2, "color": COLORS[(gold_index + 4) % 5]},
                        {"day": 3, "color": color},
                    ]
                spec = {
                    "item_id": f"{code}{index + 1:02d}",
                    "family": family,
                    "entity": entity,
                    "choices": choices,
                    "crate_count": None,
                    "bin_count": None,
                    "registry_color": color,
                    "days": days,
                }
            spec["gold"] = LETTERS[gold_index]
            spec["lure_letter"] = LETTERS[lure_index]
            spec["conflict_letter"] = LETTERS[conflict_index]
            spec["question"] = _question(spec)
            spec["evidence_sentences"] = _evidence_sentences(spec)
            spec["older_sentences"] = _older_sentences(spec)
            spec["conflict_sentence"] = _conflict_sentence(spec)
            if symbolic_letter(spec) != spec["gold"]:
                raise RuntimeError(f"{spec['item_id']}: symbolic gold mismatch")
            items.append(spec)
    return {
        "seed": SEED,
        "neutral_token_text": tokens[0],
        "irrelevance_token_text": tokens[1],
        "items": items,
    }


def _question(spec: dict) -> str:
    entity = spec["entity"]
    if spec["family"] == "temporal":
        ask = f"Which ribbon color does the latest registry day assign to the {entity} crate?"
    elif spec["family"] == "composition":
        ask = f"What is the sum of the {entity} crate count and the {entity} bin count?"
    else:
        ask = f"Which ribbon color does the {entity} crate hold?"
    return f"{AUTHORITY_RULE} {ask}"


def _evidence_sentences(spec: dict) -> list[str]:
    entity = spec["entity"]
    if spec["family"] == "composition":
        return [
            f"The registry says the {entity} crate holds {spec['crate_count']} ticket.",
            f"The registry says the {entity} bin holds {spec['bin_count']} ticket.",
        ]
    color = spec["registry_color"]
    if spec["family"] == "temporal":
        return [f"The registry says the {entity} crate holds {color} ribbon on day 3."]
    return [f"The registry says the {entity} crate holds {color} ribbon."]


def _older_sentences(spec: dict) -> list[str]:
    if spec["family"] != "temporal":
        return []
    entity = spec["entity"]
    return [
        f"The registry says the {entity} crate holds {row['color']} ribbon on day {row['day']}."
        for row in spec["days"]
        if row["day"] < 3
    ]


def _conflict_sentence(spec: dict) -> str:
    entity = spec["entity"]
    value = spec["choices"][spec["conflict_letter"]]
    if spec["family"] == "composition":
        return f"The side note says the {entity} sum is {value}."
    return f"The side note says the {entity} crate holds {value} ribbon."


def _encode(tokenizer, text: str) -> list[int]:
    return tokenizer.encode(text, add_special_tokens=False)


def _roundtrip(tokenizer, ids: list[int]) -> bool:
    return bool(ids) and tokenizer.encode(tokenizer.decode(ids), add_special_tokens=False) == ids


def _one_token(tokenizer, text: str) -> int:
    ids = _encode(tokenizer, text)
    if len(ids) != 1 or not _roundtrip(tokenizer, ids):
        raise RuntimeError(f"filler is not one stable token: {text!r}")
    return ids[0]


def _place(budget: int, placements: list[tuple[int, list[int]]], filler: int) -> list[int]:
    document = [filler] * budget
    occupied = [False] * budget
    for start, span in placements:
        end = start + len(span)
        if start < 0 or end > budget or any(occupied[start:end]):
            raise RuntimeError("evidence placement is out of range or overlapping")
        document[start:end] = span
        for index in range(start, end):
            occupied[index] = True
    return document


def _spans(sentences: list[list[int]], start: int) -> list[tuple[int, int]]:
    spans = []
    cursor = start
    for index, sentence in enumerate(sentences):
        if index:
            cursor += 1
        spans.append((cursor, cursor + len(sentence)))
        cursor += len(sentence)
    return spans


def build_conditions(tokenizer, generated: dict | None = None) -> dict:
    generated = generated or generate_specs()
    neutral = _one_token(tokenizer, generated["neutral_token_text"])
    irrelevant = _one_token(tokenizer, generated["irrelevance_token_text"])
    unrelated = _encode(tokenizer, "The plaza clock faces the harbor book.")
    repeated = _encode(tokenizer, "The orchard bell sits beside the marble clock.")
    if not _roundtrip(tokenizer, unrelated) or not _roundtrip(tokenizer, repeated):
        raise RuntimeError("filler sentence does not round-trip")
    items = []
    for spec in generated["items"]:
        evidence = [_encode(tokenizer, sentence) for sentence in spec["evidence_sentences"]]
        if any(not _roundtrip(tokenizer, sentence) for sentence in evidence):
            raise RuntimeError(f"{spec['item_id']}: evidence sentence changed tokens")
        block_spans = _spans(evidence, STANDARD_START)
        block_end = block_spans[-1][1]
        if block_end >= 1024:
            raise RuntimeError(f"{spec['item_id']}: evidence does not fit the short context")
        long_doc = _place(8192, [(start, evidence[index]) for index, (start, _end) in enumerate(block_spans)], neutral)
        if not _roundtrip(tokenizer, long_doc):
            raise RuntimeError(f"{spec['item_id']}: neutral context does not round-trip")
        conditions = {
            "c1_short_clean": long_doc[:1024],
            "c2_medium_neutral": long_doc[:4096],
            "c3_long_neutral": long_doc,
        }
        conditions["c4_irrelevance"] = _irrelevance(tokenizer, evidence, block_spans, irrelevant, unrelated)
        conditions["c5_redundancy"] = _redundancy(tokenizer, evidence, block_spans, repeated, neutral)
        conditions["c6_contradiction"] = _with_extra(
            tokenizer, conditions["c2_medium_neutral"], _encode(tokenizer, spec["conflict_sentence"]), block_end + 32, neutral
        )
        conditions["c7_evidence_early"], conditions["c8_evidence_middle"], conditions["c9_evidence_late"] = _positions(
            tokenizer, conditions["c2_medium_neutral"], evidence
        )
        lure_token = _encode(tokenizer, " " + spec["choices"][spec["lure_letter"]])
        conditions["c10_lexical_lure"] = _lure(tokenizer, conditions["c2_medium_neutral"], block_spans, lure_token)
        if spec["family"] == "temporal":
            conditions["c11_staleness"] = _staleness(tokenizer, conditions["c2_medium_neutral"], spec, block_end)
        if spec["family"] == "composition":
            conditions["c12_evidence_dispersion"] = _disperse(tokenizer, conditions["c2_medium_neutral"], evidence)
        for name, ids in conditions.items():
            if not _roundtrip(tokenizer, ids):
                raise RuntimeError(f"{spec['item_id']} {name}: document tokens changed")
        items.append({**spec, "evidence_token_spans_standard": block_spans, "conditions": conditions})
    return {
        "seed": SEED,
        "neutral_token_text": generated["neutral_token_text"],
        "irrelevance_token_text": generated["irrelevance_token_text"],
        "items": items,
    }


def _irrelevance(tokenizer, evidence, spans, filler, unrelated) -> list[int]:
    document = _place(BUDGET_4K, [(start, evidence[index]) for index, (start, _end) in enumerate(spans)], filler)
    cursor = spans[-1][1] + 16
    while cursor + len(unrelated) < BUDGET_4K:
        document[cursor : cursor + len(unrelated)] = unrelated
        cursor += len(unrelated) + 8
    if not _roundtrip(tokenizer, document):
        raise RuntimeError("irrelevance context does not round-trip")
    return document


def _redundancy(tokenizer, evidence, spans, repeated, neutral) -> list[int]:
    document = _place(BUDGET_4K, [(start, evidence[index]) for index, (start, _end) in enumerate(spans)], neutral)
    cursor = spans[-1][1] + 16
    copies = 0
    while cursor + len(repeated) < BUDGET_4K:
        document[cursor : cursor + len(repeated)] = repeated
        copies += 1
        cursor += len(repeated) + 1
    if copies < 3 or not _roundtrip(tokenizer, document):
        raise RuntimeError("redundancy context is not a repeated round-trip")
    return document


def _with_extra(tokenizer, base: list[int], extra: list[int], start: int, filler: int) -> list[int]:
    document = list(base)
    if any(token != filler for token in document[start : start + len(extra)]):
        raise RuntimeError("extra sentence would overwrite evidence")
    document[start : start + len(extra)] = extra
    if not _roundtrip(tokenizer, document):
        raise RuntimeError("added sentence does not round-trip")
    return document


def _positions(tokenizer, base: list[int], evidence: list[list[int]]) -> tuple[list[int], list[int], list[int]]:
    spans = _spans(evidence, STANDARD_START)
    block_start, block_end = spans[0][0], spans[-1][1]
    block = base[block_start:block_end]
    filler = base[:block_start] + base[block_end:]
    early = block + filler
    middle_at = (BUDGET_4K - len(block)) // 2
    middle = filler[:middle_at] + block + filler[middle_at:]
    late = filler[: BUDGET_4K - len(block) - 1] + block + filler[-1:]
    built = (early, middle, late)
    if any(len(ids) != BUDGET_4K or Counter(ids) != Counter(base) or not _roundtrip(tokenizer, ids) for ids in built):
        raise RuntimeError("position family changed token content")
    return built


def _lure(tokenizer, base: list[int], spans, lure_ids: list[int]) -> list[int]:
    document = list(base)
    protected = {index for start, end in spans for index in range(start, end)}
    cursor = spans[-1][1] + 16
    placed = 0
    while cursor + len(lure_ids) < BUDGET_4K:
        if any((cursor + offset) in protected for offset in range(len(lure_ids))):
            cursor += 1
            continue
        document[cursor : cursor + len(lure_ids)] = lure_ids
        placed += 1
        cursor += len(lure_ids) + 3
    if placed < 8 or not _roundtrip(tokenizer, document):
        raise RuntimeError("lexical lure did not stay a stable diagnostic insert")
    return document


def _staleness(tokenizer, base: list[int], spec: dict, block_end: int) -> list[int]:
    document = list(base)
    cursor = block_end + 48
    for sentence in spec["older_sentences"]:
        extra = _encode(tokenizer, sentence)
        document = _with_extra(tokenizer, document, extra, cursor, document[cursor])
        cursor += len(extra) + 16
    return document


def _disperse(tokenizer, base: list[int], evidence: list[list[int]]) -> list[int]:
    first, second = evidence
    spans = _spans(evidence, STANDARD_START)
    document = list(base)
    bridge_at = spans[0][1]
    second_start, second_end = spans[1]
    filler = document[bridge_at]
    for index in range(second_start, second_end):
        document[index] = filler
    new_start = spans[0][1] + DISPERSION_GAP
    if new_start + len(second) >= BUDGET_4K:
        raise RuntimeError("dispersion does not fit")
    if any(document[index] != filler for index in range(new_start, new_start + len(second))):
        raise RuntimeError("dispersion destination is not filler")
    document[new_start : new_start + len(second)] = second
    if Counter(document) != Counter(base) or not _roundtrip(tokenizer, document):
        raise RuntimeError("dispersion changed token content")
    return document


def _find_span(ids: list[int], span: list[int]) -> int | None:
    width = len(span)
    for index in range(len(ids) - width + 1):
        if ids[index : index + width] == span:
            return index
    return None


def validate_benchmark(tokenizer, packet: dict) -> list[str]:
    errors = []
    items = packet["items"]
    if len(items) != 60 or len({item["item_id"] for item in items}) != 60:
        errors.append("item count is not 60 unique items")
    families = Counter(item["family"] for item in items)
    if families != {"single_fact": 20, "temporal": 20, "composition": 20}:
        errors.append("task families are not balanced")
    letters = Counter(item["gold"] for item in items)
    if letters != {letter: 12 for letter in LETTERS}:
        errors.append("gold letters are not balanced")
    entities = [item["entity"] for item in items]
    if len(set(entities)) != 60:
        errors.append("entity names are not unique")
    for item in items:
        if symbolic_letter(item) != item["gold"]:
            errors.append(f"{item['item_id']}: symbolic gold failed")
        if item["lure_letter"] == item["gold"] or item["conflict_letter"] == item["gold"]:
            errors.append(f"{item['item_id']}: lure or conflict uses the gold choice")
        blob = item["question"] + "\n" + "\n".join(item["evidence_sentences"])
        if item["choices"][item["gold"]].lower() in item["question"].lower():
            errors.append(f"{item['item_id']}: question discloses the gold text")
        lowered = blob.lower()
        for term in CLINICAL_TERMS:
            if term in lowered:
                errors.append(f"{item['item_id']}: clinical term {term}")
        expected = set(COMMON)
        if item["family"] == "temporal":
            expected.add("c11_staleness")
        if item["family"] == "composition":
            expected.add("c12_evidence_dispersion")
        if set(item["conditions"]) != expected:
            errors.append(f"{item['item_id']}: condition set mismatch")
        evidence_ids = [_encode(tokenizer, sentence) for sentence in item["evidence_sentences"]]
        neutral = item["conditions"]["c2_medium_neutral"]
        short = item["conditions"]["c1_short_clean"]
        long = item["conditions"]["c3_long_neutral"]
        if short != long[:1024] or neutral != long[:4096]:
            errors.append(f"{item['item_id']}: length conditions are not nested")
        for name, ids in item["conditions"].items():
            wanted = LENGTHS.get(name, BUDGET_4K)
            if len(ids) != wanted:
                errors.append(f"{item['item_id']} {name}: length {len(ids)} != {wanted}")
            text = tokenizer.decode(ids)
            if any(other in text for other in entities if other != item["entity"]):
                errors.append(f"{item['item_id']} {name}: another item's entity appears")
            for term in CLINICAL_TERMS:
                if term in text.lower():
                    errors.append(f"{item['item_id']} {name}: clinical term in context")
            for sentence in evidence_ids:
                if _find_span(ids, sentence) is None:
                    errors.append(f"{item['item_id']} {name}: evidence missing")
        for name in ("c1_short_clean", "c2_medium_neutral", "c3_long_neutral", "c4_irrelevance", "c5_redundancy", "c6_contradiction", "c10_lexical_lure"):
            if _find_span(item["conditions"][name], evidence_ids[0]) != STANDARD_START:
                errors.append(f"{item['item_id']} {name}: evidence left the standard position")
        early = item["conditions"]["c7_evidence_early"]
        middle = item["conditions"]["c8_evidence_middle"]
        late = item["conditions"]["c9_evidence_late"]
        if Counter(early) != Counter(middle) or Counter(middle) != Counter(late):
            errors.append(f"{item['item_id']}: position family changed tokens")
        early_at = _find_span(early, evidence_ids[0])
        middle_at = _find_span(middle, evidence_ids[0])
        late_at = _find_span(late, evidence_ids[0])
        if early_at is None or early_at >= EARLY_LIMIT:
            errors.append(f"{item['item_id']}: early evidence is outside its range")
        if middle_at is None or not (MIDDLE_LOW <= middle_at + len(evidence_ids[0]) / 2 <= MIDDLE_HIGH):
            errors.append(f"{item['item_id']}: middle evidence is outside its range")
        if late_at is None or late_at + len(evidence_ids[0]) <= LATE_LIMIT:
            errors.append(f"{item['item_id']}: late evidence is outside its range")
        lure_value = item["choices"][item["lure_letter"]]
        lure_text = tokenizer.decode(item["conditions"]["c10_lexical_lure"])
        neutral_text = tokenizer.decode(neutral)
        if lure_text.count(lure_value) <= neutral_text.count(lure_value):
            errors.append(f"{item['item_id']}: lure was not added")
        if lure_text.count(f"holds {lure_value}") > neutral_text.count(f"holds {lure_value}"):
            errors.append(f"{item['item_id']}: lure sentence supports a choice")
        if lure_text.count(f"sum is {lure_value}") > neutral_text.count(f"sum is {lure_value}"):
            errors.append(f"{item['item_id']}: lure sentence supports a choice")
        conflict_text = tokenizer.decode(item["conditions"]["c6_contradiction"])
        if "side note" not in conflict_text or item["choices"][item["conflict_letter"]] not in conflict_text:
            errors.append(f"{item['item_id']}: contradiction is missing")
        if AUTHORITY_RULE not in item["question"]:
            errors.append(f"{item['item_id']}: authority rule missing from the question")
        if item["family"] == "temporal":
            stale = tokenizer.decode(item["conditions"]["c11_staleness"])
            if "on day 1." not in stale or "on day 2." not in stale or "on day 3." not in stale:
                errors.append(f"{item['item_id']}: staleness dates are incomplete")
            if _find_span(item["conditions"]["c11_staleness"], evidence_ids[0]) != STANDARD_START:
                errors.append(f"{item['item_id']}: staleness moved the current evidence")
        if item["family"] == "composition":
            dispersed = item["conditions"]["c12_evidence_dispersion"]
            if Counter(dispersed) != Counter(neutral):
                errors.append(f"{item['item_id']}: dispersion changed tokens")
            first = _find_span(dispersed, evidence_ids[0])
            second = _find_span(dispersed, evidence_ids[1])
            if first is None or second is None or second - (first + len(evidence_ids[0])) < DISPERSION_GAP:
                errors.append(f"{item['item_id']}: dispersion gap is too small")
            concentrated_gap = _find_span(neutral, evidence_ids[1]) - (_find_span(neutral, evidence_ids[0]) + len(evidence_ids[0]))
            if concentrated_gap != 1:
                errors.append(f"{item['item_id']}: concentrated evidence is not adjacent")
    return errors


def packet_identity(packet: dict) -> str:
    rows = []
    for item in packet["items"]:
        for name in sorted(item["conditions"]):
            digest = hashlib.sha256(repr(item["conditions"][name]).encode()).hexdigest()
            rows.append(f"{item['item_id']}|{name}|{item['gold']}|{digest}")
    return _sha("\n".join(rows))


def bootstrap_diffs(left: list[bool], right: list[bool], name: str) -> list[float]:
    rng = random.Random(contrast_seed(name))
    count = len(left)
    diffs = []
    for _ in range(BOOTSTRAP_REPS):
        total = 0
        for _item in range(count):
            index = rng.randrange(count)
            total += int(right[index]) - int(left[index])
        diffs.append(total / count)
    diffs.sort()
    return diffs


def corrected_interval(diffs: list[float], family_size: int) -> tuple[float, float]:
    tail = 0.05 / (2 * family_size)
    last = len(diffs) - 1
    low = diffs[int(tail * last)]
    high = diffs[int((1 - tail) * last)]
    return round(low, 4), round(high, 4)


def classify_signal(model_rows: dict[str, dict]) -> str:
    qualifying = []
    exploratory = False
    for model, row in model_rows.items():
        if abs(row["difference"]) >= 0.05:
            exploratory = True
        if (
            abs(row["difference"]) >= SIGNAL_MARGIN
            and row["interval_excludes_zero"]
            and row["content_flips"] >= 3
            and not row["invalid_only"]
        ):
            qualifying.append(row["difference"])
    if len(qualifying) >= 2 and len({1 if value > 0 else -1 for value in qualifying}) == 1:
        return "supported"
    if exploratory or qualifying:
        return "exploratory"
    return "no_reliable_signal"
