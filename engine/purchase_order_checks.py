"""Finds the purchase order for each bill line and compares the two."""

from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal

from .models import BillLine, BillResult, PurchaseOrderLine, ReasonCode
from .name_comparer import NameAnswer, NameComparer
from .supplier_names import names_look_related, names_match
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


def check_against_purchase_orders(
    result: BillResult, book: PurchaseOrderBook, names: NameComparer
) -> None:
    for line in result.bill.lines:
        po_lines = book.find(line.po_number)
        if not po_lines:
            _report_no_po(result, line, book, names)
            continue
        for po_line in po_lines:
            if po_line not in result.purchase_orders:
                result.purchase_orders.append(po_line)
        _check_supplier(result, line, po_lines[0], names)
        _check_item_quantity_and_price(result, line, po_lines)


def _report_no_po(
    result: BillResult, line: BillLine, book: PurchaseOrderBook, names: NameComparer
) -> None:
    likely = _find_likely_po(result, line, book, names)
    hint = ""
    if likely:
        result.likely_purchase_order = likely
        hint = f" The likely PO is {likely.po_number}. Please confirm it."
    if line.po_number:
        result.add_reason(
            ReasonCode.PO_NOT_FOUND, f"PO {line.po_number} is not on your PO list.{hint}"
        )
    else:
        result.add_reason(ReasonCode.PO_MISSING, f"The bill has no PO number.{hint}")


def _find_likely_po(
    result: BillResult, line: BillLine, book: PurchaseOrderBook, names: NameComparer
) -> PurchaseOrderLine | None:
    same_item = book.with_item(line.item)
    same_supplier = [po for po in same_item if names_match(po.supplier, line.supplier)]
    if not same_supplier:
        # Many suppliers sell the same item, so only ask about similar names.
        related = [po for po in same_item if names_look_related(po.supplier, line.supplier)]
        answers = [(po, names.compare(line.supplier, po.supplier)) for po in related]
        same_supplier = [po for po, answer in answers if answer is NameAnswer.SAME]
        unclear = [po for po, answer in answers if answer is NameAnswer.UNSURE]
        if same_supplier:
            _note_judged_same(result, line, same_supplier[0])
        elif unclear:
            _report_unclear_supplier(result, line, unclear[0])

    if len(same_supplier) > 1:
        same_supplier = [
            po
            for po in same_supplier
            if (po.quantity, po.unit_price) == (line.quantity, line.unit_price)
        ]
    return same_supplier[0] if len(same_supplier) == 1 else None


def _check_supplier(
    result: BillResult, line: BillLine, po_line: PurchaseOrderLine, names: NameComparer
) -> None:
    if names_match(line.supplier, po_line.supplier):
        return
    answer = names.compare(line.supplier, po_line.supplier)
    if answer is NameAnswer.SAME:
        _note_judged_same(result, line, po_line)
    elif answer is NameAnswer.UNSURE:
        _report_unclear_supplier(result, line, po_line)
    else:
        result.add_reason(
            ReasonCode.PO_OTHER_SUPPLIER,
            f"PO {po_line.po_number} belongs to {po_line.supplier}, not {line.supplier}.",
        )


def _check_item_quantity_and_price(
    result: BillResult, line: BillLine, po_lines: list[PurchaseOrderLine]
) -> None:
    po_number = po_lines[0].po_number
    if item_key(line.item) not in {item_key(po_line.item) for po_line in po_lines}:
        ordered = " and ".join(po_line.item for po_line in po_lines)
        result.add_reason(
            ReasonCode.ITEM_DIFFERENT,
            f"The bill is for {line.item}, but PO {po_number} is for {ordered}.",
        )
    if len(po_lines) > 1:
        # Which PO line this bill belongs to would be a guess.
        result.add_reason(
            ReasonCode.SEVERAL_LINES_ON_PO,
            f"This needs your rules: PO {po_number} has {len(po_lines)} lines.",
        )
        return
    if not line.is_credit_note:
        _compare_quantity(result, line, po_lines[0])
        _compare_price(result, line, po_lines[0])


def _compare_quantity(result: BillResult, line: BillLine, po_line: PurchaseOrderLine) -> None:
    billed, ordered = _plain(line.quantity), _plain(po_line.quantity)
    if line.quantity > po_line.quantity:
        result.add_reason(
            ReasonCode.QUANTITY_HIGHER, f"The bill is for {billed}, but the PO is for {ordered}."
        )
    elif line.quantity < po_line.quantity:
        result.add_reason(
            ReasonCode.QUANTITY_LOWER,
            f"This needs your rules: the bill is for {billed} of the {ordered} ordered. "
            "It may be a part delivery.",
        )


def _compare_price(result: BillResult, line: BillLine, po_line: PurchaseOrderLine) -> None:
    if line.unit_price == po_line.unit_price:
        return
    direction = "higher" if line.unit_price > po_line.unit_price else "lower"
    result.add_reason(
        ReasonCode.PRICE_DIFFERENT,
        f"The price is {direction} than the PO: {_pounds(line.unit_price)} each, "
        f"not {_pounds(po_line.unit_price)}, before VAT.",
    )


def _report_unclear_supplier(
    result: BillResult, line: BillLine, po_line: PurchaseOrderLine
) -> None:
    result.add_reason(
        ReasonCode.SUPPLIER_UNCLEAR,
        f"Needs a person: is {line.supplier} the same company as {po_line.supplier}?",
    )


def _note_judged_same(result: BillResult, line: BillLine, po_line: PurchaseOrderLine) -> None:
    result.confirmed_supplier_names.add(po_line.supplier)
    result.add_note(f"AI matched {line.supplier} to {po_line.supplier}.")


def _plain(number: Decimal) -> str:
    text = f"{number:,f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _pounds(amount: Decimal) -> str:
    whole, _, pence = _plain(amount).partition(".")
    return f"£{whole}.{pence.ljust(2, '0')}"
