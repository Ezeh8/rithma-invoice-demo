"""Checks that need only the bill itself."""

from .models import BillResult, ReasonCode
from .text_keys import item_key


def check_bill_alone(result: BillResult) -> None:
    lines = result.bill.lines
    distinct_items = {item_key(line.item) for line in lines}

    if len(distinct_items) < len(lines):
        result.add_reason(
            ReasonCode.DUPLICATE,
            f"Invoice {result.bill.invoice_number} lists the same item more than once.",
        )
    if len(distinct_items) > 1:
        result.add_reason(
            ReasonCode.SEVERAL_ITEMS_ON_BILL,
            f"This needs your rules: the invoice has {len(distinct_items)} different items.",
        )
    if result.bill.is_credit_note:
        result.add_reason(
            ReasonCode.CREDIT_NOTE, "This needs your rules: this looks like a credit note."
        )
    if any(line.has_retention_or_cis for line in lines):
        result.add_reason(
            ReasonCode.RETENTION_OR_CIS,
            "This needs your rules: the bill is marked for retention or CIS.",
        )
