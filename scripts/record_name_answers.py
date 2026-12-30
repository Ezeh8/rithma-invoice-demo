"""Asks Sonnet about every pair in data/name_pairs.json and saves the answers.

This makes real, paid API calls (one per pair). Run it from the project root:
    uv run --env-file .env python -m scripts.record_name_answers
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

import anthropic

from engine.name_comparer import NameCheckUnavailable
from engine.sonnet_judge import MODEL, sonnet_judge

DATA_DIR = Path(__file__).parent.parent / "data"


def main() -> None:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        sys.exit("ANTHROPIC_API_KEY is not set. Add it to .env first.")

    judge = sonnet_judge(anthropic.Anthropic(api_key=api_key))
    pairs = json.loads((DATA_DIR / "name_pairs.json").read_text())
    saved = []
    all_as_expected = True
    for pair in pairs:
        try:
            answer = judge(pair["name_a"], pair["name_b"]).value
        except NameCheckUnavailable as problem:
            sys.exit(f"Stopped, nothing saved. Sonnet gave no answer: {problem}")
        as_expected = answer == pair["expected"]
        all_as_expected = all_as_expected and as_expected
        verdict = "ok" if as_expected else f"EXPECTED {pair['expected']}"
        print(f"{pair['name_a']} / {pair['name_b']}: {answer} ({verdict})")
        saved.append(
            {
                "name_a": pair["name_a"],
                "name_b": pair["name_b"],
                "answer": answer,
                "model": MODEL,
                "asked_on": date.today().isoformat(),
            }
        )
    if not all_as_expected:
        sys.exit("Nothing saved. Decide which side is right before the sample uses these.")
    (DATA_DIR / "saved_name_answers.json").write_text(json.dumps(saved, indent=2) + "\n")


if __name__ == "__main__":
    main()
