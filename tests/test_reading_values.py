from decimal import Decimal

import pytest

from engine.models import Status
from engine.run_checks import run_checks

from .builders import bill_row, po_row


@pytest.mark.parametrize(
    "column, cell, expected",
    [
        ("quantity", "2.5", "2.5"),
        ("quantity", "1,200", "1200"),
        ("quantity", " 10 ", "10"),
        ("unit_price", "£1,234.50", "1234.50"),
        ("unit_price", "£ 50", "50"),
        ("unit_price", ".75", "0.75"),
        ("unit_price", "-£50", "-50"),
        ("unit_price", "£-50", "-50"),
        ("unit_price", "\u221250", "-50"),
        ("unit_price", "(£50.00)", "-50"),
    ],
)
def test_readable_values(column, cell, expected):
    run = run_checks([bill_row(**{column: cell})], [po_row()])
    assert not run.refused_rows
    assert getattr(run.bills[0].bill.lines[0], column) == Decimal(expected)


NOT_NUMBERS = ["ten", "10 each", "10 5", "1,5", "1,00,0", "1e5", "NaN", "Infinity", "--5", "5-0"]


@pytest.mark.parametrize(
    "column, cell, message",
    [("quantity", cell, "Quantity is not a number.") for cell in [*NOT_NUMBERS, "£5"]]
    + [("unit_price", cell, "Price is not a number.") for cell in [*NOT_NUMBERS, "$5", "££5"]]
    + [
        ("quantity", "", "Quantity is blank."),
        ("quantity", "0", "Quantity is zero."),
        ("unit_price", "  ", "Price is blank."),
        ("unit_price", "£0.00", "Price is zero."),
        ("invoice_number", "", "Invoice number is blank."),
        ("supplier", "", "Supplier is blank."),
        ("item", "", "Item is blank."),
        ("retention_or_cis", "maybe", "Retention or CIS must be yes or no."),
        ("credit_note", "maybe", "Credit note must be yes or no."),
    ],
)
def test_bad_row_is_refused_by_name_and_the_rest_still_run(column, cell, message):
    rows = [bill_row(**{column: cell}), bill_row(invoice_number="INV-2")]
    run = run_checks(rows, [po_row()])
    assert [refused.message for refused in run.refused_rows] == [f"Bills row 2: {message}"]
    assert [result.bill.invoice_number for result in run.bills] == ["INV-2"]
    assert run.bills[0].status is Status.CLEAN


@pytest.mark.parametrize("changes", [{"quantity": "-1"}, {"unit_price": "-£5"}])
def test_negative_purchase_order_is_refused(changes):
    run = run_checks([], [po_row(**changes)])
    [refused] = run.refused_rows
    assert refused.message == (
        "Purchase orders row 2: A purchase order cannot have a negative quantity or price."
    )


def test_blank_supplier_list_name_is_refused():
    run = run_checks([bill_row()], [po_row()], [{"supplier": "", "sort_code": "1"}])
    assert [refused.message for refused in run.refused_rows] == [
        "Suppliers row 2: Supplier is blank."
    ]
