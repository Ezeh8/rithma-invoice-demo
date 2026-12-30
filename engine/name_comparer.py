"""Decides whether two supplier names are the same company.

Plain rules go first. Only a pair the rules cannot settle goes to the name
judge, which is where the AI sits. No answer always means UNSURE, so a person
looks at it.
"""

from collections.abc import Callable, Iterable
from enum import Enum

from .supplier_names import supplier_key

# Stops one large file from running up a large AI bill.
MAX_JUDGE_QUESTIONS_PER_RUN = 25


class NameAnswer(Enum):
    SAME = "same"
    DIFFERENT = "different"
    UNSURE = "unsure"


class NameCheckUnavailable(Exception):
    """The judge could not give an answer: no key, no saved answer, or an error."""


NameJudge = Callable[[str, str], NameAnswer]


def no_judge(name_a: str, name_b: str) -> NameAnswer:
    raise NameCheckUnavailable("No name judge is set up.")


class NameComparer:
    """Create one per run. It remembers answers so no pair is asked twice."""

    def __init__(self, judge: NameJudge, listed_supplier_names: Iterable[str]):
        self._judge = judge
        self._listed_keys = {supplier_key(name) for name in listed_supplier_names}
        self._judged_pairs: dict[frozenset[str], NameAnswer] = {}

    def compare(self, name_a: str, name_b: str) -> NameAnswer:
        pair = frozenset({supplier_key(name_a), supplier_key(name_b)})
        if len(pair) == 1:
            return NameAnswer.SAME
        # Two separate entries on the supplier list are two separate suppliers.
        if pair <= self._listed_keys:
            return NameAnswer.DIFFERENT
        if pair not in self._judged_pairs:
            self._judged_pairs[pair] = self._ask_judge(name_a, name_b)
        return self._judged_pairs[pair]

    def _ask_judge(self, name_a: str, name_b: str) -> NameAnswer:
        if len(self._judged_pairs) >= MAX_JUDGE_QUESTIONS_PER_RUN:
            return NameAnswer.UNSURE
        try:
            return self._judge(name_a, name_b)
        except NameCheckUnavailable:
            return NameAnswer.UNSURE
