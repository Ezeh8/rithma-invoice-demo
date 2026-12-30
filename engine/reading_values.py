"""Turns one text cell into a value, or raises UnreadableValue saying why."""

import re
from decimal import Decimal

# Commas must group thousands. "1,5" is refused, because reading it as 15
# would turn a European-style decimal into a wrong amount.
NUMBER_PATTERN = re.compile(
    r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,12})(?:\.[0-9]{1,6})?|\.[0-9]{1,6}"
)
SIGN_AND_POUND_PATTERN = re.compile(r"(?P<prefix>-?£? ?-?)(?P<digits>.*)")

NO_WORDS = {"", "no", "n", "false", "none", "n/a"}


class UnreadableValue(ValueError):
    """The message is shown to the person who supplied the file."""


def read_required_text(cell: str, column_label: str) -> str:
    text = " ".join(cell.split())
    if not text:
        raise UnreadableValue(f"{column_label} is blank.")
    return text


def read_quantity(cell: str) -> Decimal:
    return _read_non_zero_number(cell, "Quantity", currency_allowed=False)


def read_price(cell: str) -> Decimal:
    return _read_non_zero_number(cell, "Price", currency_allowed=True)


def read_already_billed(cell: str) -> Decimal:
    """Optional, so blank and zero both mean nothing has been billed yet."""
    label = "Already billed"
    if not cell.strip():
        return Decimal(0)
    amount = _read_number(cell, label, currency_allowed=True)
    if amount < 0:
        raise UnreadableValue(f"{label} cannot be negative.")
    return amount


def read_marker(cell: str) -> bool:
    """For yes/no columns. Anything other than a clear no counts as marked, so
    "CIS 20%" reaches a person instead of being ignored."""
    return cell.strip().lower() not in NO_WORDS


def read_digits(cell: str) -> str:
    """Sort codes and account numbers: ignore spaces and dashes only."""
    return re.sub(r"[\s\-\u2010-\u2015]", "", cell)


def _read_non_zero_number(cell: str, column_label: str, currency_allowed: bool) -> Decimal:
    number = _read_number(cell, column_label, currency_allowed)
    if number == 0:
        raise UnreadableValue(f"{column_label} is zero.")
    return number


def _read_number(cell: str, column_label: str, currency_allowed: bool) -> Decimal:
    text = read_required_text(cell, column_label).replace("\u2212", "-")
    # Accounting software often prints credits as (50.00).
    in_brackets = text.startswith("(") and text.endswith(")")
    if in_brackets:
        text = text[1:-1]

    prefix, digits = SIGN_AND_POUND_PATTERN.fullmatch(text).group("prefix", "digits")
    minus_signs = prefix.count("-") + in_brackets
    has_unwanted_pound = "£" in prefix and not currency_allowed
    if minus_signs > 1 or has_unwanted_pound or not NUMBER_PATTERN.fullmatch(digits):
        raise UnreadableValue(f"{column_label} is not a number.")
    number = Decimal(digits.replace(",", ""))
    return -number if minus_signs else number
