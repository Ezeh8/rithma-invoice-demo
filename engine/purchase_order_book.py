"""Looks up purchase orders and answers simple questions about one order."""

from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal

from .models import BillLine, BillResult, PurchaseOrderLine
from .supplier_names import names_match
from .text_keys import item_key, reference_key


class PurchaseOrderBook:
    """All purchase order lines in the run, ready to look up."""

    def __init__(self, lines: Iterable[PurchaseOrderLine]):
        self._lines = list(lines)
        self._by_number: dict[str, list[PurchaseOrderLine]] = defaultdict(list)
        for line in self._lines:
            self._by_number[reference_key(line.po_number)].append(line)

    def find(self, po_number: str) -> list[PurchaseOrderLine]:
        return self._by_number.get(reference_key(po_number), [])

    def with_item(self, item: str) -> list[PurchaseOrderLine]:
        return [line for line in self._lines if item_key(line.item) == item_key(item)]


def is_fixed_price(po_line: PurchaseOrderLine) -> bool:
    return po_line.quantity == 1


def is_part_of_fixed_price(line: BillLine, po_line: PurchaseOrderLine) -> bool:
    return (
        is_fixed_price(po_line)
        and line.quantity <= 1
        and amount_against_order(line, po_line) < po_line.value
    )


def is_for_this_order(result: BillResult, line: BillLine, po_line: PurchaseOrderLine) -> bool:
    """Only the right supplier billing the right item can use up an order."""
    same_supplier = names_match(line.supplier, po_line.supplier) or (
        po_line.supplier in result.confirmed_supplier_names
    )
    return same_supplier and item_key(line.item) == item_key(po_line.item)


def amount_against_order(line: BillLine, po_line: PurchaseOrderLine) -> Decimal:
    """How much of the order a bill line uses up. po_balance.py explains why
    the two kinds of order differ."""
    price = line.unit_price if is_fixed_price(po_line) else po_line.unit_price
    return line.quantity * price
