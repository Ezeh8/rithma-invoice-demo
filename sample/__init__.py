"""Fictional bills, purchase orders and suppliers for the "Try sample data" button."""

import csv
from pathlib import Path

from engine.models import RunResult
from engine.name_comparer import NameJudge
from engine.run_checks import run_checks
from engine.saved_name_answers import saved_answers_judge

SAMPLE_DIR = Path(__file__).parent
SAVED_ANSWERS_FILE = SAMPLE_DIR.parent / "data" / "saved_name_answers.json"


def check_sample_data(judge: NameJudge | None = None) -> RunResult:
    return run_checks(
        _read_rows("bills.csv"),
        _read_rows("purchase_orders.csv"),
        _read_rows("suppliers.csv"),
        judge=judge or saved_answers_judge(SAVED_ANSWERS_FILE),
    )


def _read_rows(file_name: str) -> list[dict[str, str]]:
    with (SAMPLE_DIR / file_name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))
