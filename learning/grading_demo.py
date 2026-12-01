"""AI学不倦 · 判分规则节选。整理：李斌。适用 Python 3.10+。"""
from __future__ import annotations

import re


def normalize(text: str) -> str:
    text = (text or "").strip().lower()
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[，。；：、,.!?！？;:\"'“”‘’（）()\[\]【】]", "", text)
    return text


NEGATION = re.compile(r"(不允许|不能|不得|禁止|不可以|不可|没有|无需|未|不)")
NEGATION_EXCEPTIONS = ("不同", "不仅", "不断", "不过", "不但", "不久", "不少", "不久后")
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
CONDITION_RE = re.compile(r"(仅限|只限|仅|只|除非|必须|需要|无需|不得|禁止|允许|可以|不能|不需)")
UNIT_RE = re.compile(r"(元|条|份|个|天|小时|分钟|秒|%|％)")


def has_negation(text: str) -> bool:
    cleaned = normalize(text)
    for phrase in NEGATION_EXCEPTIONS:
        cleaned = cleaned.replace(phrase, "")
    return bool(NEGATION.search(cleaned))


def numbers(text: str) -> set[str]:
    return set(NUMBER_RE.findall(normalize(text)))


def conditions(text: str) -> set[str]:
    return set(CONDITION_RE.findall(normalize(text)))


def units(text: str) -> set[str]:
    return set(UNIT_RE.findall(normalize(text)))


def critical_mismatch(answer: str, expected: str) -> list[str]:
    reasons: list[str] = []
    if has_negation(answer) != has_negation(expected):
        reasons.append("negation")
    expected_nums = numbers(expected)
    if expected_nums and numbers(answer) != expected_nums:
        reasons.append("numbers")
    expected_conditions = conditions(expected)
    if expected_conditions and conditions(answer) != expected_conditions:
        reasons.append("conditions")
    expected_units = units(expected)
    if expected_units and units(answer) != expected_units:
        reasons.append("units")
    return reasons


def grade_fill(answer: str, correct: str, accepted: list[str] | None = None) -> tuple[bool, float, list[str]]:
    """Return (ok, score, reasons) for a fill/short answer.

    Exact matches win. A containment/similarity match is only considered after
    negation and number guards, and is deliberately conservative.
    """
    accepted = [a for a in (accepted or []) if a]
    ans = normalize(answer)
    correct_norm = normalize(correct)
    accepted_norm = [normalize(a) for a in accepted]
    if not ans:
        return False, 0, ["empty"]
    if ans == correct_norm or ans in accepted_norm:
        return True, 100, ["exact"]
    mismatch = critical_mismatch(ans, correct_norm)
    if mismatch:
        return False, 0, mismatch
    # Deliberately no generic fuzzy/containment match. Chinese negation,
    # conditions and units are too easy to flip for edit-distance grading.
    # Equivalent wording belongs in an explicitly approved accepted variant.
    return False, 0, ["no_match"]


def grade_multiblank(blanks: list[dict], answers: dict | list) -> dict:
    """Grade one question with independent blanks.

    blanks: [{"id":"b1","answers":["..."],"accepted":["..."],"required":true}]
    answers: {"b1":"..."} or ["...", "..."] in blank order.
    """
    if isinstance(answers, list):
        answer_map = {str(i): v for i, v in enumerate(answers)}
    else:
        answer_map = answers or {}
    results = []
    correct = 0
    total = 0
    for index, blank in enumerate(blanks):
        bid = str(blank.get("id", f"b{index + 1}"))
        raw = answer_map.get(bid, answer_map.get(str(index), ""))
        expected = blank.get("answer", "")
        accepted = blank.get("accepted") or []
        if not expected and accepted:
            expected = accepted[0]
        total += 1
        ok, score, reasons = grade_fill(str(raw), str(expected), accepted)
        correct += 1 if ok else 0
        results.append({
            "blank_id": bid, "answer": str(raw), "expected": expected,
            "correct": ok, "score": score, "reasons": reasons,
        })
    return {
        "total": total, "correct": correct,
        "score": round(sum(r["score"] for r in results) / max(1, total)),
        "results": results,
    }


if __name__ == "__main__":
    examples = [
        ("否定词", "不允许删除原文", "允许删除原文", [], False),
        ("数量变化", "4 条", "3 条", [], False),
        ("认可的变体", "三个工作日", "3个工作日", ["三个工作日"], True),
    ]
    for label, answer, expected, accepted, wanted in examples:
        passed, score, reasons = grade_fill(answer, expected, accepted)
        if passed != wanted:
            raise RuntimeError(label)
        print(f"{label}：{score:g} 分，判定依据 {', '.join(reasons)}")
    result = grade_multiblank(
        [{"id": "a", "answer": "3 条"}, {"id": "b", "answer": "需要审核"}],
        {"a": "3 条", "b": "不需要审核"},
    )
    if (result["correct"], result["total"]) != (1, 2):
        raise RuntimeError("多空题")
    print(f"多空题：{result['correct']}/{result['total']} 个空正确")
