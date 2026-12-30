"""The old engine's 101 test bills, with new expected results written from the
new rules. The old answers are in the fixture as expected_verdict."""

import json
from pathlib import Path

import pytest

from engine.models import ReasonCode, Status
from engine.name_comparer import NameAnswer, no_judge
from engine.run_checks import run_checks

from .builders import codes, judge_that_says

OLD_BILLS = json.loads((Path(__file__).parent / "fixtures/old_engine_bills.json").read_text())

FLAGGED = Status.FLAGGED
RULES = Status.NEEDS_YOUR_RULES

EXPECTED_BY_CASE_TYPE = {
    "clean": (Status.CLEAN, set()),
    "price_variance": (FLAGGED, {ReasonCode.PRICE_DIFFERENT}),
    "duplicate": (
        FLAGGED,
        {ReasonCode.POSSIBLE_DUPLICATE, ReasonCode.PO_OVER_BILLED},
    ),
    "duplicate_after_escalation": (FLAGGED, {ReasonCode.PO_OVER_BILLED}),
    "fuzzy_vendor_match": (FLAGGED, {ReasonCode.PO_MISSING}),
    "validation_failure": (FLAGGED, {ReasonCode.PO_MISSING}),
}
HIGHER = (FLAGGED, {ReasonCode.QUANTITY_HIGHER})
LOWER = (RULES, {ReasonCode.PART_BILLED})
NAME_ONLY_AI_CAN_SETTLE = (FLAGGED, {ReasonCode.PO_MISSING, ReasonCode.SUPPLIER_UNCLEAR})
EXPECTED_BY_BILL = {
    **dict.fromkeys(["BILL-3080", "BILL-3081", "BILL-3082", "BILL-3086"], HIGHER),
    **dict.fromkeys(["BILL-3079", "BILL-3083", "BILL-3084", "BILL-3085"], LOWER),
    **dict.fromkeys(["BILL-3087", "BILL-3089", "BILL-3090"], NAME_ONLY_AI_CAN_SETTLE),
}


def run_old_bills(judge=no_judge):
    bills = [
        {
            "invoice_number": old["bill_id"],
            "supplier": old["vendor_name"],
            "po_number": old.get("linked_po_id") or "",
            "item": old["item_name"],
            "quantity": str(old["qty"]),
            "unit_price": old["rate"],
        }
        for old in OLD_BILLS["bills"]
    ]
    purchase_orders = [
        {
            "po_number": old["po_id"],
            "supplier": old["vendor_name"],
            "item": old["item_name"],
            "quantity": str(old["qty"]),
            "unit_price": old["rate"],
        }
        for old in OLD_BILLS["purchase_orders"]
    ]
    run = run_checks(bills, purchase_orders, judge=judge)
    assert not run.refused_rows
    return {result.bill.invoice_number: result for result in run.bills}


@pytest.fixture(scope="module")
def results():
    return run_old_bills()


@pytest.mark.parametrize("old", OLD_BILLS["bills"], ids=lambda old: old["bill_id"])
def test_old_bill_under_the_new_rules(old, results):
    result = results[old["bill_id"]]
    expected = EXPECTED_BY_BILL.get(old["bill_id"]) or EXPECTED_BY_CASE_TYPE[old["case_type"]]
    assert (result.status, codes(result)) == expected


@pytest.mark.parametrize("bill_id", ["BILL-3088", "BILL-3091", "BILL-3092"])
def test_tidied_names_still_find_the_likely_po(bill_id, results):
    assert results[bill_id].likely_purchase_order is not None


def test_when_the_ai_says_same_a_missing_po_is_still_flagged():
    results = run_old_bills(judge_that_says(NameAnswer.SAME))
    fuzzy = [
        old["bill_id"] for old in OLD_BILLS["bills"] if old["case_type"] == "fuzzy_vendor_match"
    ]
    assert len(fuzzy) == 6
    for bill_id in fuzzy:
        assert codes(results[bill_id]) == {ReasonCode.PO_MISSING}
        assert results[bill_id].likely_purchase_order is not None
