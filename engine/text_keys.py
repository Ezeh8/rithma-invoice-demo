"""Keys for comparing text cells without caring about capitals or spacing."""


def reference_key(reference: str) -> str:
    """For invoice and PO numbers: "po 1001" and "PO1001" are the same."""
    return "".join(reference.casefold().split())


def item_key(item: str) -> str:
    return " ".join(item.casefold().split())
