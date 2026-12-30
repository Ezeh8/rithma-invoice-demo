"""The plain data shapes passed between the steps of a check run."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum


@dataclass(frozen=True)
class BankDetails:
    """Kept as text so leading zeros survive, and left out of repr() so full
    numbers cannot reach a log or an error report."""

    sort_code: str = field(default="", repr=False)
    account_number: str = field(default="", repr=False)

    @property
    def account_last_four(self) -> str:
        return self.account_number[-4:]


@dataclass(frozen=True)
class BillLine:
    row_number: int
    invoice_number: str
    supplier: str
    po_number: str
    item: str
    quantity: Decimal
    unit_price: Decimal
    bank_details: BankDetails = BankDetails()
    marked_as_credit_note: bool = False
    has_retention_or_cis: bool = False

    @property
    def is_credit_note(self) -> bool:
        return self.marked_as_credit_note or self.quantity < 0 or self.unit_price < 0


@dataclass(frozen=True)
class PurchaseOrderLine:
    row_number: int
    po_number: str
    supplier: str
    item: str
    quantity: Decimal
    unit_price: Decimal
    # Pounds before VAT, from bills that are not in this run.
    already_billed: Decimal = Decimal(0)

    @property
    def value(self) -> Decimal:
        return self.quantity * self.unit_price


@dataclass(frozen=True)
class SupplierRecord:
    row_number: int
    name: str
    bank_details: BankDetails


@dataclass(frozen=True)
class RefusedRow:
    """A row the engine could not read. It is never counted as a checked bill."""

    file_label: str
    row_number: int
    message: str


class Status(Enum):
    CLEAN = "Clean"
    FLAGGED = "Flagged"
    NEEDS_YOUR_RULES = "Needs your rules"


class ReasonCode(Enum):
    DUPLICATE = "duplicate"
    POSSIBLE_DUPLICATE = "possible_duplicate"
    PRICE_DIFFERENT = "price_different"
    QUANTITY_HIGHER = "quantity_higher"
    PO_MISSING = "po_missing"
    PO_NOT_FOUND = "po_not_found"
    PO_OTHER_SUPPLIER = "po_other_supplier"
    ITEM_DIFFERENT = "item_different"
    BANK_DETAILS_DIFFERENT = "bank_details_different"
    SUPPLIER_UNCLEAR = "supplier_unclear"
    PO_OVER_BILLED = "po_over_billed"

    PART_BILLED = "part_billed"
    QUANTITY_LOWER = "quantity_lower"
    SECOND_BILL_ON_PO = "second_bill_on_po"
    SEVERAL_ITEMS_ON_BILL = "several_items_on_bill"
    SEVERAL_LINES_ON_PO = "several_lines_on_po"
    CREDIT_NOTE = "credit_note"
    RETENTION_OR_CIS = "retention_or_cis"


NEEDS_YOUR_RULES_CODES = frozenset(
    {
        ReasonCode.PART_BILLED,
        ReasonCode.QUANTITY_LOWER,
        ReasonCode.SECOND_BILL_ON_PO,
        ReasonCode.SEVERAL_ITEMS_ON_BILL,
        ReasonCode.SEVERAL_LINES_ON_PO,
        ReasonCode.CREDIT_NOTE,
        ReasonCode.RETENTION_OR_CIS,
    }
)


@dataclass(frozen=True)
class Reason:
    code: ReasonCode
    message: str

    @property
    def needs_your_rules(self) -> bool:
        return self.code in NEEDS_YOUR_RULES_CODES


class BankCheck(Enum):
    MATCHES = "Bank details match"
    DIFFERENT = "Bank details different"
    NOT_CHECKED = "Bank details not checked"


@dataclass(frozen=True)
class Bill:
    """Every row that shares a supplier and an invoice number."""

    lines: tuple[BillLine, ...]

    @property
    def supplier(self) -> str:
        return self.lines[0].supplier

    @property
    def invoice_number(self) -> str:
        return self.lines[0].invoice_number

    @property
    def is_credit_note(self) -> bool:
        return self.lines[0].is_credit_note


@dataclass
class BillResult:
    bill: Bill
    bank_check: BankCheck = BankCheck.NOT_CHECKED
    listed_bank_details: BankDetails | None = None
    # Other names the AI judged to be this supplier.
    confirmed_supplier_names: set[str] = field(default_factory=set)
    reasons: list[Reason] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    purchase_orders: list[PurchaseOrderLine] = field(default_factory=list)
    likely_purchase_order: PurchaseOrderLine | None = None

    def add_reason(self, code: ReasonCode, message: str) -> None:
        reason = Reason(code, message)
        if reason not in self.reasons:
            self.reasons.append(reason)

    def has_reason(self, code: ReasonCode) -> bool:
        return any(reason.code is code for reason in self.reasons)

    def add_note(self, note: str) -> None:
        if note not in self.notes:
            self.notes.append(note)

    @property
    def status(self) -> Status:
        """A known problem outranks an open question, so each bill counts once."""
        if not self.reasons:
            return Status.CLEAN
        if all(reason.needs_your_rules for reason in self.reasons):
            return Status.NEEDS_YOUR_RULES
        return Status.FLAGGED

    @property
    def value(self) -> Decimal:
        """Size of the bill before VAT. A repeated row counts once, and a
        credit note counts as a positive amount."""
        distinct_amounts = {
            (line.item.casefold(), line.quantity, line.unit_price): line.quantity * line.unit_price
            for line in self.bill.lines
        }
        return abs(sum(distinct_amounts.values(), Decimal(0))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )


@dataclass(frozen=True)
class RunResult:
    bills: Sequence[BillResult]
    refused_rows: Sequence[RefusedRow]

    @property
    def checked_count(self) -> int:
        return len(self.bills)

    def count(self, status: Status) -> int:
        return sum(result.status is status for result in self.bills)

    @property
    def value_to_review(self) -> Decimal:
        return sum(
            (result.value for result in self.bills if result.status is not Status.CLEAN),
            Decimal("0.00"),
        )
