"""Runs every check on one set of files. Nothing is kept after it returns.

The order of steps:
  1. Read the rows. Unreadable rows are refused and the rest carry on.
  2. Group rows into bills by supplier and invoice number.
  3. Run each check. Every check adds reasons, and none stops the others.
"""

from collections.abc import Iterable

from .bank_details import check_bank_details
from .bill_checks import check_bill_alone
from .models import Bill, BillLine, BillResult, RunResult
from .name_comparer import NameComparer, NameJudge, no_judge
from .po_balance import check_po_balances
from .purchase_order_book import PurchaseOrderBook
from .purchase_order_checks import check_against_purchase_orders
from .reading_rows import Row, read_bills, read_purchase_orders, read_suppliers
from .repeat_checks import check_for_repeats
from .supplier_names import supplier_key
from .text_keys import reference_key


def run_checks(
    bill_rows: Iterable[Row],
    purchase_order_rows: Iterable[Row],
    supplier_rows: Iterable[Row] = (),
    judge: NameJudge = no_judge,
) -> RunResult:
    bill_lines, refused_bills = read_bills(bill_rows)
    po_lines, refused_pos = read_purchase_orders(purchase_order_rows)
    suppliers, refused_suppliers = read_suppliers(supplier_rows)

    book = PurchaseOrderBook(po_lines)
    names = NameComparer(judge, (supplier.name for supplier in suppliers))
    results = [BillResult(bill) for bill in _group_into_bills(bill_lines)]

    for result in results:
        check_bill_alone(result)
        check_against_purchase_orders(result, book, names)
        check_bank_details(result, suppliers)
    check_for_repeats(results)
    check_po_balances(results, book)

    return RunResult(results, [*refused_bills, *refused_pos, *refused_suppliers])


def _group_into_bills(lines: Iterable[BillLine]) -> list[Bill]:
    """A credit note that reuses its invoice's number stays a separate bill."""
    groups: dict[tuple, list[BillLine]] = {}
    for line in lines:
        key = (supplier_key(line.supplier), reference_key(line.invoice_number), line.is_credit_note)
        groups.setdefault(key, []).append(line)
    return [Bill(tuple(group)) for group in groups.values()]
