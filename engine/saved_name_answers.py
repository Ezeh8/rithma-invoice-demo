"""Replays supplier-name answers that Sonnet gave earlier, so the sample data
costs nothing per click. scripts/record_name_answers.py writes the file."""

import json
from pathlib import Path

from .name_comparer import NameAnswer, NameCheckUnavailable, NameJudge
from .supplier_names import supplier_key


def saved_answers_judge(answers_file: Path) -> NameJudge:
    answers = {
        _pair_key(entry["name_a"], entry["name_b"]): NameAnswer(entry["answer"])
        for entry in json.loads(answers_file.read_text())
    }

    def judge(name_a: str, name_b: str) -> NameAnswer:
        try:
            return answers[_pair_key(name_a, name_b)]
        except KeyError:
            raise NameCheckUnavailable("No saved answer for this pair.") from None

    return judge


def _pair_key(name_a: str, name_b: str) -> frozenset[str]:
    return frozenset({supplier_key(name_a), supplier_key(name_b)})
