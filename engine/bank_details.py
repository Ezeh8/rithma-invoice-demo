"""Compares the bank details on a bill with the supplier list."""

from collections.abc import Iterable

from .models import BankCheck, BankDetails, BillResult, ReasonCode, SupplierRecord
from .supplier_names import supplier_key


def check_bank_details(result: BillResult, suppliers: Iterable[SupplierRecord]) -> None:
    names = {result.bill.supplier, *result.confirmed_supplier_names}
    keys = {supplier_key(name) for name in names}
    listed = [
        supplier.bank_details for supplier in suppliers if supplier_key(supplier.name) in keys
    ]
    if not listed:
        return

    result.listed_bank_details = listed[0]
    line_checks = {_check_against_list(line.bank_details, listed) for line in result.bill.lines}
    if BankCheck.DIFFERENT in line_checks:
        result.bank_check = BankCheck.DIFFERENT
        result.add_reason(
            ReasonCode.BANK_DETAILS_DIFFERENT,
            "The bank details are different from the ones on your supplier list. "
            "Call the supplier on a number you already trust before you pay.",
        )
    elif line_checks == {BankCheck.MATCHES}:
        result.bank_check = BankCheck.MATCHES


def _check_against_list(on_bill: BankDetails, listed: list[BankDetails]) -> BankCheck:
    checks = {_compare(on_bill, details) for details in listed}
    for outcome in (BankCheck.MATCHES, BankCheck.DIFFERENT):
        if outcome in checks:
            return outcome
    return BankCheck.NOT_CHECKED


def _compare(on_bill: BankDetails, on_list: BankDetails) -> BankCheck:
    pairs = [
        (on_bill.sort_code, on_list.sort_code),
        (on_bill.account_number, on_list.account_number),
    ]
    if any(billed and known and billed != known for billed, known in pairs):
        return BankCheck.DIFFERENT
    if all(billed and known for billed, known in pairs):
        return BankCheck.MATCHES
    # Half the details is not enough to say they match.
    return BankCheck.NOT_CHECKED
