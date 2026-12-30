from decimal import Decimal

from engine.models import Status
from engine.run_checks import run_checks

from .builders import bill_row, codes_per_bill, po_row


def test_each_bill_is_counted_once_and_refused_rows_are_not_counted():
    rows = [
        bill_row(),
        bill_row(invoice_number="INV-2", po_number="PO-2", unit_price="25", quantity="12"),
        bill_row(invoice_number="INV-3", po_number="PO-3", quantity="4"),
        bill_row(invoice_number="INV-4", quantity="none"),
    ]
    run = run_checks(rows, [po_row(), po_row(po_number="PO-2"), po_row(po_number="PO-3")])
    assert run.checked_count == 3
    assert [run.count(status) for status in Status] == [1, 1, 1]
    assert len(run.refused_rows) == 1
    # 12 x £25 flagged, plus 4 x £20 needing rules. The clean £200 is left out.
    assert run.value_to_review == Decimal("380.00")


def test_repeated_row_is_valued_once_and_credit_counts_as_positive():
    assert run_checks([bill_row(), bill_row()], [po_row()]).value_to_review == Decimal("200.00")
    assert run_checks([bill_row(quantity="-1")], [po_row()]).value_to_review == Decimal("20.00")


def test_nothing_is_remembered_between_runs():
    first = run_checks([bill_row()], [po_row()])
    second = run_checks([bill_row()], [po_row()])
    assert codes_per_bill(first) == codes_per_bill(second) == [set()]
