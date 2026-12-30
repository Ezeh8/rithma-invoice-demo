"""Prepares engine results for the page: grouped by status, with each bill line
beside its purchase order line. Only the last 4 digits of an account leave here."""

from dataclasses import dataclass
from decimal import Decimal

from engine.models import (
    BankCheck,
    BankDetails,
    BillLine,
    BillResult,
    PurchaseOrderLine,
    RunResult,
    Status,
)
from engine.supplier_names import names_match
from engine.text_keys import item_key
from engine.wording import plain_number, pounds

NOTHING = "None"
RULES_PREFIX = "This needs your rules: "


@dataclass(frozen=True)
class ComparedField:
    label: str
    on_bill: str
    on_po: str
    differs: bool


@dataclass(frozen=True)
class Comparison:
    po_heading: str
    fields: list[ComparedField]


@dataclass(frozen=True)
class PresentedBill:
    invoice_number: str
    supplier: str
    value: Decimal
    reasons: list[str]
    notes: list[str]
    bank_check: str
    comparisons: list[Comparison]


@dataclass(frozen=True)
class PresentedRun:
    checked_count: int
    value_to_review: Decimal
    flagged: list[PresentedBill]
    needs_your_rules: list[PresentedBill]
    clean: list[PresentedBill]
    refused_messages: list[str]


def present_run(run: RunResult) -> PresentedRun:
    def with_status(status: Status) -> list[PresentedBill]:
        return [_present_bill(result) for result in run.bills if result.status is status]

    return PresentedRun(
        checked_count=run.checked_count,
        value_to_review=run.value_to_review,
        flagged=with_status(Status.FLAGGED),
        needs_your_rules=with_status(Status.NEEDS_YOUR_RULES),
        clean=with_status(Status.CLEAN),
        refused_messages=[row.message for row in run.refused_rows],
    )


def find_bill(run: PresentedRun, invoice_number: str) -> PresentedBill:
    bills = [*run.flagged, *run.needs_your_rules, *run.clean]
    return next(bill for bill in bills if bill.invoice_number == invoice_number)


def _present_bill(result: BillResult) -> PresentedBill:
    rows_shown_once = {
        (item_key(line.item), line.po_number, line.quantity, line.unit_price): line
        for line in result.bill.lines
    }
    return PresentedBill(
        invoice_number=result.bill.invoice_number,
        supplier=result.bill.supplier,
        value=result.value,
        reasons=[_reason_text(result, reason) for reason in result.reasons],
        notes=result.notes,
        bank_check=result.bank_check.value,
        comparisons=[_compare(result, line) for line in rows_shown_once.values()],
    )


def _reason_text(result: BillResult, reason) -> str:
    """The section heading already says "needs your rules", so do not repeat it there."""
    if result.status is not Status.NEEDS_YOUR_RULES:
        return reason.message
    text = reason.message.removeprefix(RULES_PREFIX)
    return text[:1].upper() + text[1:]


def _compare(result: BillResult, line: BillLine) -> Comparison:
    po_line = _po_line_for(result, line)
    is_likely = po_line is not None and po_line is result.likely_purchase_order
    fields = [
        ComparedField("PO number", line.po_number or NOTHING, NOTHING, True),
        ComparedField("Supplier", line.supplier, NOTHING, False),
        ComparedField("Item", line.item, NOTHING, False),
        ComparedField("Quantity", plain_number(line.quantity), NOTHING, False),
        ComparedField("Price before VAT", pounds(line.unit_price), NOTHING, False),
    ]
    if po_line:
        fields = [
            ComparedField("PO number", line.po_number or NOTHING, po_line.po_number, is_likely),
            ComparedField(
                "Supplier",
                line.supplier,
                po_line.supplier,
                not names_match(line.supplier, po_line.supplier),
            ),
            ComparedField(
                "Item", line.item, po_line.item, item_key(line.item) != item_key(po_line.item)
            ),
            ComparedField(
                "Quantity",
                plain_number(line.quantity),
                plain_number(po_line.quantity),
                line.quantity != po_line.quantity,
            ),
            ComparedField(
                "Price before VAT",
                pounds(line.unit_price),
                pounds(po_line.unit_price),
                line.unit_price != po_line.unit_price,
            ),
        ]
    return Comparison(
        "Likely PO" if is_likely else "On the PO", [*fields, _bank_field(result, line)]
    )


def _po_line_for(result: BillResult, line: BillLine) -> PurchaseOrderLine | None:
    same_item = [po for po in result.purchase_orders if item_key(po.item) == item_key(line.item)]
    candidates = [*same_item, *result.purchase_orders, result.likely_purchase_order]
    return candidates[0]


def _bank_field(result: BillResult, line: BillLine) -> ComparedField:
    return ComparedField(
        "Bank account",
        _last_four(line.bank_details),
        f"{_last_four(result.listed_bank_details)} (supplier list)"
        if result.listed_bank_details
        else BankCheck.NOT_CHECKED.value,
        result.bank_check is BankCheck.DIFFERENT,
    )


def _last_four(details: BankDetails) -> str:
    return f"Ends {details.account_last_four}" if details.account_number else NOTHING
