"""Tidies supplier names, so "Smith & Sons Ltd" and "Smith and Sons" compare equal."""

import re
import unicodedata

# Words that say what kind of company it is, not which company it is.
IGNORED_WORDS = {
    "and", "co", "company", "corp", "corporation", "group", "inc", "incorporated",
    "limited", "llc", "llp", "ltd", "plc",
}  # fmt: skip

RELATED_OPENING_LENGTH = 4


def names_match(name_a: str, name_b: str) -> bool:
    return supplier_key(name_a) == supplier_key(name_b)


def names_look_related(name_a: str, name_b: str) -> bool:
    """A cheap test for whether a pair is worth asking about at all."""
    opening_a = supplier_key(name_a)[:RELATED_OPENING_LENGTH]
    return opening_a == supplier_key(name_b)[:RELATED_OPENING_LENGTH]


def supplier_key(name: str) -> str:
    """The text to compare suppliers by. A name made only of ignored words
    keeps its original text, so "Group Ltd" never equals "Inc Co"."""
    return _tidy(name) or " ".join(name.casefold().split())


def _tidy(name: str) -> str:
    without_accents = unicodedata.normalize("NFKD", name.casefold()).encode("ascii", "ignore")
    words = re.findall(r"[a-z0-9]+", without_accents.decode().replace("'", ""))
    kept = [word for word in words if word not in IGNORED_WORDS]
    # Joined without spaces so "Blue Peak" and "Bluepeak" compare equal;
    # a final "s" is dropped so "Component" and "Components" do too.
    return "".join(_without_plural(word) for word in kept)


def _without_plural(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") else word
