import pytest

from engine.models import ReasonCode, Status
from engine.name_comparer import NameAnswer
from engine.run_checks import run_checks

from .builders import (
    bill_row,
    check_one,
    codes,
    codes_per_bill,
    judge_that_says,
    po_row,
    supplier_row,
)


def test_matching_bill_is_clean():
    result = check_one(bill_row(), supplier_rows=[supplier_row()])
    assert result.status is Status.CLEAN
    assert result.reasons == []


def test_capitals_spacing_and_company_endings_do_not_matter():
    bill = bill_row(
        supplier="OAKDENE  TIMBER", po_number="po 1".replace(" ", "-"), item="oak  board"
    )
    assert check_one(bill).status is Status.CLEAN


def test_duplicate():
    run = run_checks([bill_row(), bill_row()], [po_row()])
    assert codes_per_bill(run) == [{ReasonCode.DUPLICATE}]
    assert run.checked_count == 1


def test_same_invoice_number_from_two_suppliers_is_not_a_duplicate():
    other = {"supplier": "Kestrel Steel", "po_number": "PO-2"}
    run = run_checks([bill_row(), bill_row(**other)], [po_row(), po_row(**other)])
    assert codes_per_bill(run) == [set(), set()]


def test_possible_duplicate():
    run = run_checks([bill_row(), bill_row(invoice_number="INV-2")], [po_row()])
    assert codes_per_bill(run) == [
        set(),
        {ReasonCode.POSSIBLE_DUPLICATE, ReasonCode.PO_OVER_BILLED},
    ]
    assert run.bills[1].status is Status.FLAGGED


@pytest.mark.parametrize("price, direction", [("20.01", "higher"), ("19.99", "lower")])
def test_price_different(price, direction):
    result = check_one(bill_row(unit_price=price))
    assert codes(result) == {ReasonCode.PRICE_DIFFERENT}
    assert result.status is Status.FLAGGED
    assert result.reasons[0].message == (
        f"The price is {direction} than the PO: £{price} each, not £20.00, before VAT."
    )


def test_quantity_higher():
    result = check_one(bill_row(quantity="10.5"))
    assert codes(result) == {ReasonCode.QUANTITY_HIGHER}
    assert result.reasons[0].message == "The bill is for 10.5, but the PO is for 10."
    assert result.status is Status.FLAGGED


@pytest.mark.parametrize(
    "po_number, code", [("", ReasonCode.PO_MISSING), ("PO-99", ReasonCode.PO_NOT_FOUND)]
)
def test_missing_or_unknown_po_is_flagged_and_shows_the_likely_po(po_number, code):
    result = check_one(bill_row(po_number=po_number))
    assert codes(result) == {code}
    assert result.status is Status.FLAGGED
    assert result.likely_purchase_order.po_number == "PO-1"


def test_no_likely_po_when_nothing_fits():
    result = check_one(bill_row(po_number="", item="Gravel"))
    assert codes(result) == {ReasonCode.PO_MISSING}
    assert result.likely_purchase_order is None


def test_missing_po_does_not_ask_about_unrelated_suppliers_of_the_same_item():
    result = check_one(bill_row(po_number="", supplier="Kestrel Steel"))
    assert codes(result) == {ReasonCode.PO_MISSING}
    assert result.likely_purchase_order is None


def test_no_likely_po_when_two_fit_equally():
    run = run_checks([bill_row(po_number="")], [po_row(), po_row(po_number="PO-2")])
    assert run.bills[0].likely_purchase_order is None


def test_po_belongs_to_another_supplier():
    listed = [supplier_row(), supplier_row(supplier="Kestrel Steel")]
    result = check_one(bill_row(supplier="Kestrel Steel"), supplier_rows=listed)
    assert ReasonCode.PO_OTHER_SUPPLIER in codes(result)
    assert result.status is Status.FLAGGED


def test_item_different():
    result = check_one(bill_row(item="Pine Board"))
    assert codes(result) == {ReasonCode.ITEM_DIFFERENT}
    assert result.status is Status.FLAGGED


def test_unclear_supplier_needs_a_person():
    result = check_one(bill_row(supplier="Oakdene Wood"), judge=judge_that_says(NameAnswer.UNSURE))
    assert codes(result) == {ReasonCode.SUPPLIER_UNCLEAR}
    assert result.reasons[0].message.startswith("Needs a person")
    assert result.status is Status.FLAGGED


def test_every_reason_is_shown():
    bill = bill_row(
        supplier="Kestrel Steel", item="Pine Board", quantity="12", unit_price="£25",
        account_number="99999999", retention_or_cis="yes",
    )  # fmt: skip
    listed = [supplier_row(), supplier_row(supplier="Kestrel Steel")]
    result = check_one(bill, supplier_rows=listed)
    assert codes(result) == {
        ReasonCode.PO_OTHER_SUPPLIER,
        ReasonCode.ITEM_DIFFERENT,
        ReasonCode.QUANTITY_HIGHER,
        ReasonCode.PRICE_DIFFERENT,
        ReasonCode.BANK_DETAILS_DIFFERENT,
        ReasonCode.RETENTION_OR_CIS,
    }
    assert result.status is Status.FLAGGED
