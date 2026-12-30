"""Rows that match perfectly by default. Each test changes only what it is about."""

from engine.models import BillResult, ReasonCode, RunResult
from engine.name_comparer import NameAnswer, NameJudge
from engine.run_checks import run_checks


def bill_row(**changes: str) -> dict[str, str]:
    return {
        "invoice_number": "INV-1",
        "supplier": "Oakdene Timber Ltd",
        "po_number": "PO-1",
        "item": "Oak Board",
        "quantity": "10",
        "unit_price": "20.00",
        "sort_code": "00-11-22",
        "account_number": "01234567",
    } | changes


def po_row(**changes: str) -> dict[str, str]:
    return {
        "po_number": "PO-1",
        "supplier": "Oakdene Timber Ltd",
        "item": "Oak Board",
        "quantity": "10",
        "unit_price": "20.00",
    } | changes


def supplier_row(**changes: str) -> dict[str, str]:
    return {
        "supplier": "Oakdene Timber Ltd",
        "sort_code": "001122",
        "account_number": "01234567",
    } | changes


def judge_that_says(answer: NameAnswer) -> NameJudge:
    return lambda name_a, name_b: answer


def check_one(bill: dict, po: dict | None = None, **options) -> BillResult:
    run = run_checks([bill], [po or po_row()], **options)
    assert not run.refused_rows
    [result] = run.bills
    return result


def codes(result: BillResult) -> set[ReasonCode]:
    return {reason.code for reason in result.reasons}


def codes_per_bill(run: RunResult) -> list[set[ReasonCode]]:
    return [codes(result) for result in run.bills]
