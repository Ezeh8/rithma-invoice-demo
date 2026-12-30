import pytest

from engine.models import ReasonCode, Status
from engine.run_checks import run_checks

from .builders import bill_row, check_one, codes, codes_per_bill, po_row


def assert_needs_your_rules(result, expected_codes):
    assert codes(result) == expected_codes
    assert result.status is Status.NEEDS_YOUR_RULES
    assert all(reason.message.startswith("This needs your rules") for reason in result.reasons)


def test_several_items_under_one_invoice_number():
    rows = [bill_row(), bill_row(item="Pine Board", po_number="PO-2")]
    run = run_checks(rows, [po_row(), po_row(item="Pine Board", po_number="PO-2")])
    [result] = run.bills
    assert_needs_your_rules(result, {ReasonCode.SEVERAL_ITEMS_ON_BILL})


def test_several_lines_on_one_po():
    po_lines = [po_row(), po_row(item="Pine Board", quantity="3")]
    [result] = run_checks([bill_row()], po_lines).bills
    assert_needs_your_rules(result, {ReasonCode.SEVERAL_LINES_ON_PO})


@pytest.mark.parametrize(
    "changes", [{"quantity": "-10"}, {"unit_price": "-£20.00"}, {"credit_note": "yes"}]
)
def test_credit_note(changes):
    assert_needs_your_rules(check_one(bill_row(**changes)), {ReasonCode.CREDIT_NOTE})


@pytest.mark.parametrize("credit_first", [True, False])
def test_credit_note_reusing_its_invoice_number_is_not_a_duplicate(credit_first):
    rows = [bill_row(), bill_row(quantity="-10")]
    if credit_first:
        rows.reverse()
    found = codes_per_bill(run_checks(rows, [po_row()]))
    assert sorted(found, key=len) == [set(), {ReasonCode.CREDIT_NOTE}]


@pytest.mark.parametrize("cell", ["yes", "Yes", "Y", "CIS 20%"])
def test_retention_or_cis(cell):
    result = check_one(bill_row(retention_or_cis=cell))
    assert_needs_your_rules(result, {ReasonCode.RETENTION_OR_CIS})


@pytest.mark.parametrize("cell", ["", "no", "N", "n/a"])
def test_no_retention_or_cis(cell):
    assert check_one(bill_row(retention_or_cis=cell)).status is Status.CLEAN
