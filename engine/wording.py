"""Writes numbers and PO names the way a UK reader expects."""

from decimal import Decimal


def plain_number(number: Decimal) -> str:
    text = f"{number:,f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def pounds(amount: Decimal) -> str:
    whole, _, pence = plain_number(amount).partition(".")
    return f"£{whole}.{pence.ljust(2, '0')}"


def po_label(po_number: str) -> str:
    """Avoids "PO PO-1001" when the number already starts with PO."""
    return po_number if po_number.casefold().startswith("po") else f"PO {po_number}"
