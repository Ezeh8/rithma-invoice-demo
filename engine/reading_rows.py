"""Turns rows of text cells into models. A bad row is refused with a message
and the rest carry on."""

from collections.abc import Callable, Iterable, Mapping

from .models import BankDetails, BillLine, PurchaseOrderLine, RefusedRow, SupplierRecord
from .reading_values import (
    UnreadableValue,
    read_already_billed,
    read_digits,
    read_marker,
    read_price,
    read_quantity,
    read_required_text,
)

Row = Mapping[str, str]

# Row 1 of a spreadsheet holds the column names, so data starts at row 2.
FIRST_DATA_ROW = 2


def read_bills(rows: Iterable[Row]) -> tuple[list[BillLine], list[RefusedRow]]:
    return _read_rows(rows, "Bills", _read_bill_line)


def read_purchase_orders(
    rows: Iterable[Row],
) -> tuple[list[PurchaseOrderLine], list[RefusedRow]]:
    return _read_rows(rows, "Purchase orders", _read_purchase_order_line)


def read_suppliers(rows: Iterable[Row]) -> tuple[list[SupplierRecord], list[RefusedRow]]:
    return _read_rows(rows, "Suppliers", _read_supplier)


def _read_rows[Model](
    rows: Iterable[Row], file_label: str, read_row: Callable[[Row, int], Model]
) -> tuple[list[Model], list[RefusedRow]]:
    models: list[Model] = []
    refused: list[RefusedRow] = []
    for row_number, row in enumerate(rows, start=FIRST_DATA_ROW):
        try:
            models.append(read_row(row, row_number))
        except UnreadableValue as problem:
            message = f"{file_label} row {row_number}: {problem}"
            refused.append(RefusedRow(file_label, row_number, message))
    return models, refused


def _read_bill_line(row: Row, row_number: int) -> BillLine:
    return BillLine(
        row_number=row_number,
        invoice_number=read_required_text(_cell(row, "invoice_number"), "Invoice number"),
        supplier=read_required_text(_cell(row, "supplier"), "Supplier"),
        po_number=_cell(row, "po_number").strip(),
        item=read_required_text(_cell(row, "item"), "Item"),
        quantity=read_quantity(_cell(row, "quantity")),
        unit_price=read_price(_cell(row, "unit_price")),
        bank_details=_read_bank_details(row),
        marked_as_credit_note=read_marker(_cell(row, "credit_note")),
        has_retention_or_cis=read_marker(_cell(row, "retention_or_cis")),
    )


def _read_purchase_order_line(row: Row, row_number: int) -> PurchaseOrderLine:
    quantity = read_quantity(_cell(row, "quantity"))
    unit_price = read_price(_cell(row, "unit_price"))
    if quantity < 0 or unit_price < 0:
        raise UnreadableValue("A purchase order cannot have a negative quantity or price.")
    return PurchaseOrderLine(
        row_number=row_number,
        po_number=read_required_text(_cell(row, "po_number"), "PO number"),
        supplier=read_required_text(_cell(row, "supplier"), "Supplier"),
        item=read_required_text(_cell(row, "item"), "Item"),
        quantity=quantity,
        unit_price=unit_price,
        already_billed=read_already_billed(_cell(row, "already_billed")),
    )


def _read_supplier(row: Row, row_number: int) -> SupplierRecord:
    return SupplierRecord(
        row_number=row_number,
        name=read_required_text(_cell(row, "supplier"), "Supplier"),
        bank_details=_read_bank_details(row),
    )


def _read_bank_details(row: Row) -> BankDetails:
    return BankDetails(
        sort_code=read_digits(_cell(row, "sort_code")),
        account_number=read_digits(_cell(row, "account_number")),
    )


def _cell(row: Row, column: str) -> str:
    return row.get(column) or ""
