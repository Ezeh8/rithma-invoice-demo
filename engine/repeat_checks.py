"""Finds bills that repeat an earlier bill under a new invoice number."""

from collections.abc import Iterable

from .models import BillLine, BillResult, ReasonCode
from .supplier_names import supplier_key
from .text_keys import item_key, reference_key


def check_for_repeats(results: Iterable[BillResult]) -> None:
    """Of two bills that clash, the later one in the file gets the reason."""
    first_invoice_with: dict[tuple, str] = {}
    for result in results:
        if result.bill.is_credit_note:
            continue
        facts_on_this_bill = {_billing_facts(line) for line in result.bill.lines if line.po_number}
        for facts in facts_on_this_bill:
            if facts in first_invoice_with:
                result.add_reason(
                    ReasonCode.POSSIBLE_DUPLICATE,
                    f"Invoice {first_invoice_with[facts]} has the same supplier, PO, item, "
                    "quantity and price.",
                )
            else:
                first_invoice_with[facts] = result.bill.invoice_number


def _billing_facts(line: BillLine) -> tuple:
    return (
        supplier_key(line.supplier),
        reference_key(line.po_number),
        item_key(line.item),
        line.quantity,
        line.unit_price,
    )
