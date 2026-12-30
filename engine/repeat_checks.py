"""Checks that compare a bill with the bills before it in the same run."""

from collections import defaultdict
from collections.abc import Iterable

from .models import BillLine, BillResult, ReasonCode
from .supplier_names import supplier_key
from .text_keys import item_key, reference_key


def check_for_repeats(results: Iterable[BillResult]) -> None:
    """Of two bills that clash, the later one in the file gets the reason."""
    earlier_lines_by_po: dict[str, list[BillLine]] = defaultdict(list)
    for result in results:
        # A credit note reduces a bill, so it does not use up the PO.
        if result.bill.is_credit_note:
            continue
        lines_with_po = [line for line in result.bill.lines if line.po_number]
        for line in lines_with_po:
            _check_line(result, line, earlier_lines_by_po[reference_key(line.po_number)])
        for line in lines_with_po:
            earlier_lines_by_po[reference_key(line.po_number)].append(line)


def _check_line(result: BillResult, line: BillLine, earlier_lines: list[BillLine]) -> None:
    if not earlier_lines:
        return
    copy = next((e for e in earlier_lines if _billing_facts(e) == _billing_facts(line)), None)
    if copy:
        result.add_reason(
            ReasonCode.POSSIBLE_DUPLICATE,
            f"Invoice {copy.invoice_number} has the same supplier, PO, item, quantity and price.",
        )
    else:
        result.add_reason(
            ReasonCode.SECOND_BILL_ON_PO,
            f"This needs your rules: invoice {earlier_lines[0].invoice_number} "
            f"already uses PO {line.po_number}.",
        )


def _billing_facts(line: BillLine) -> tuple:
    return (supplier_key(line.supplier), item_key(line.item), line.quantity, line.unit_price)
