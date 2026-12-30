"""Adds up every bill on a purchase order and compares the total with the order.

Suppliers often split one order into several bills. Looking at each bill alone
cannot tell a fair part bill from an overcharge, so this looks at the total.

Two kinds of order are measured differently:
  - A quantity order (10 boards at £20) is measured and reported by quantity.
    A wrong price is a separate reason and does not distort the total.
  - A fixed-price order (such as one £5,000 job) is measured by the amount
    billed, because its parts have no quantity of their own.

The files do not say which kind an order is, so a quantity of 1 is taken to
mean fixed price.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from .models import BillLine, BillResult, PurchaseOrderLine, ReasonCode
from .purchase_order_book import (
    PurchaseOrderBook,
    amount_against_order,
    is_fixed_price,
    is_for_this_order,
)
from .text_keys import item_key, reference_key
from .wording import plain_number, po_label, pounds

ONE_PENNY = Decimal("0.01")


@dataclass(frozen=True)
class BilledLine:
    result: BillResult
    line: BillLine


def check_po_balances(results: Iterable[BillResult], book: PurchaseOrderBook) -> None:
    for po_number, billed_lines in _group_by_po(results).items():
        po_lines = book.find(po_number)
        if not po_lines:
            continue
        counted = (
            [b for b in billed_lines if is_for_this_order(b.result, b.line, po_lines[0])]
            if len(po_lines) == 1
            else []
        )
        _report_uncounted_lines(billed_lines, counted, po_lines)
        if counted:
            _check_balance(counted, po_lines[0])


def _group_by_po(results: Iterable[BillResult]) -> dict[str, list[BilledLine]]:
    """Leaves out credit notes, and rows repeated inside one bill, which are
    already flagged as duplicates."""
    groups: dict[str, list[BilledLine]] = defaultdict(list)
    for result in results:
        if result.bill.is_credit_note:
            continue
        seen = set()
        for line in result.bill.lines:
            po_key = reference_key(line.po_number)
            facts = (po_key, item_key(line.item), line.quantity, line.unit_price)
            if po_key and facts not in seen:
                seen.add(facts)
                groups[po_key].append(BilledLine(result, line))
    return groups


def _report_uncounted_lines(
    billed_lines: list[BilledLine], counted: list[BilledLine], po_lines: list[PurchaseOrderLine]
) -> None:
    """Lines that cannot be added to the total still must not pass unnoticed."""
    for position, billed in enumerate(billed_lines):
        if len(po_lines) == 1 and billed not in counted:
            _report_low_quantity(billed, po_lines[0])
        earlier = [e for e in billed_lines[:position] if e.result is not billed.result]
        if earlier and not (billed in counted and all(e in counted for e in earlier)):
            billed.result.add_reason(
                ReasonCode.SECOND_BILL_ON_PO,
                f"This needs your rules: invoice {earlier[0].line.invoice_number} "
                f"already uses {po_label(billed.line.po_number)}.",
            )


def _report_low_quantity(billed: BilledLine, po_line: PurchaseOrderLine) -> None:
    if billed.line.quantity < po_line.quantity:
        billed.result.add_reason(
            ReasonCode.QUANTITY_LOWER,
            f"This needs your rules: the bill is for {plain_number(billed.line.quantity)} "
            f"of the {plain_number(po_line.quantity)} ordered.",
        )


def _check_balance(counted: list[BilledLine], po_line: PurchaseOrderLine) -> None:
    is_split = len(counted) > 1 or po_line.already_billed > 0
    total = po_line.already_billed + sum(amount_against_order(b.line, po_line) for b in counted)
    left = po_line.value - total
    if abs(left) <= _rounding_allowance(counted, po_line):
        if is_split:
            _report_complete(counted, po_line)
    elif left > 0:
        _report_part_billed(counted, po_line, total, left)
    elif is_split:
        _report_over_billed(counted, po_line, total, -left)
    if left > 0 and _bills_look_split_by_amount(counted, po_line):
        for billed in counted:
            billed.result.add_note(
                f"The amounts on these bills add up to exactly {pounds(po_line.value)}, "
                "so the order may have been split by amount."
            )
    # One bill that is too big on its own is already flagged for its
    # quantity or price.


def _bills_look_split_by_amount(counted: list[BilledLine], po_line: PurchaseOrderLine) -> bool:
    amounts = [billed.line.quantity * billed.line.unit_price for billed in counted]
    return len(counted) > 1 and sum(amounts) + po_line.already_billed == po_line.value


def _report_complete(counted: list[BilledLine], po_line: PurchaseOrderLine) -> None:
    possible_copy = next(
        (b for b in counted if b.result.has_reason(ReasonCode.POSSIBLE_DUPLICATE)), None
    )
    for part_number, billed in enumerate(counted, start=1):
        if possible_copy and billed is not possible_copy:
            billed.result.add_reason(
                ReasonCode.PART_BILLED,
                f"This needs your rules: {po_label(po_line.po_number)} is fully billed only if "
                f"invoice {possible_copy.line.invoice_number} is not a duplicate.",
            )
        earlier = (
            f" This includes {pounds(po_line.already_billed)} billed before."
            if po_line.already_billed
            else ""
        )
        billed.result.add_note(
            f"Part {part_number} of {len(counted)} in this file. The bills cover all of "
            f"{po_label(po_line.po_number)} ({_measure(po_line.value, po_line)}).{earlier}"
        )


def _report_part_billed(
    counted: list[BilledLine], po_line: PurchaseOrderLine, total: Decimal, left: Decimal
) -> None:
    could_be_a_low_price = is_fixed_price(po_line) and total == counted[0].line.unit_price
    caution = " It could also be a lower price." if could_be_a_low_price else ""
    for billed in counted:
        billed.result.add_reason(
            ReasonCode.PART_BILLED,
            f"This needs your rules: {po_label(po_line.po_number)} looks part billed. "
            f"The bills so far cover {_measure(total, po_line)} of "
            f"{_measure(po_line.value, po_line)}, which leaves {_measure(left, po_line)}."
            f"{caution}",
        )


def _report_over_billed(
    counted: list[BilledLine], po_line: PurchaseOrderLine, total: Decimal, over: Decimal
) -> None:
    first = counted[0]
    first_settles_the_order = (
        not po_line.already_billed and amount_against_order(first.line, po_line) == po_line.value
    )
    for billed in counted[1:] if first_settles_the_order else counted:
        billed.result.add_reason(
            ReasonCode.PO_OVER_BILLED,
            f"The bills on {po_label(po_line.po_number)} come to {_measure(total, po_line)}. "
            f"That is {_measure(over, po_line)} more than the {_measure(po_line.value, po_line)} "
            "ordered.",
        )


def _measure(value: Decimal, po_line: PurchaseOrderLine) -> str:
    """Shows part of an order in pounds or in quantity, whichever it is measured by."""
    if is_fixed_price(po_line):
        return pounds(value)
    return plain_number(round(value / po_line.unit_price, 2))


def _rounding_allowance(counted: list[BilledLine], po_line: PurchaseOrderLine) -> Decimal:
    """£5,000 split three ways comes to £5,000.01, which is not an overcharge.
    Quantities add up exactly, so they get no allowance."""
    return len(counted) * ONE_PENNY if is_fixed_price(po_line) and len(counted) > 1 else Decimal(0)
