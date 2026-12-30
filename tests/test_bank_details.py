import pytest

from engine.models import BankCheck, ReasonCode, Status
from engine.name_comparer import NameAnswer

from .builders import bill_row, check_one, codes, judge_that_says, supplier_row


def test_spaces_and_dashes_are_ignored():
    bill = bill_row(sort_code="00 11 22", account_number="0123-4567")
    result = check_one(bill, supplier_rows=[supplier_row()])
    assert result.bank_check is BankCheck.MATCHES


@pytest.mark.parametrize(
    "changes",
    [
        {"account_number": "99999999"},
        {"sort_code": "99-11-22"},
        {"account_number": "1234567"},  # a lost leading zero is a different number
    ],
)
def test_different_details_are_flagged(changes):
    result = check_one(bill_row(**changes), supplier_rows=[supplier_row()])
    assert result.bank_check is BankCheck.DIFFERENT
    assert codes(result) == {ReasonCode.BANK_DETAILS_DIFFERENT}
    assert result.status is Status.FLAGGED


@pytest.mark.parametrize(
    "bill_changes, supplier_rows",
    [
        ({}, []),
        ({}, [supplier_row(supplier="Kestrel Steel")]),
        ({"sort_code": "", "account_number": ""}, [supplier_row()]),
        ({"sort_code": ""}, [supplier_row()]),
    ],
    ids=["no list", "supplier not listed", "none on bill", "half on bill"],
)
def test_not_checked_is_said_and_does_not_flag(bill_changes, supplier_rows):
    result = check_one(bill_row(**bill_changes), supplier_rows=supplier_rows)
    assert result.bank_check.value == "Bank details not checked"
    assert result.status is Status.CLEAN


def test_bank_details_are_checked_under_the_name_the_ai_matched():
    bill = bill_row(supplier="Oakdene Tmbr", account_number="99999999")
    result = check_one(bill, supplier_rows=[supplier_row()], judge=judge_that_says(NameAnswer.SAME))
    assert codes(result) == {ReasonCode.BANK_DETAILS_DIFFERENT}


def test_full_bank_numbers_never_appear_in_printed_results():
    bill = bill_row(account_number="99998888")
    result = check_one(bill, supplier_rows=[supplier_row()])
    printed = repr(result)
    assert "99998888" not in printed and "01234567" not in printed
    assert result.bill.lines[0].bank_details.account_last_four == "8888"
