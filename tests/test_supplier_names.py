import json
from types import SimpleNamespace

import anthropic
import pytest

from engine.models import ReasonCode, Status
from engine.name_comparer import (
    MAX_JUDGE_QUESTIONS_PER_RUN,
    NameAnswer,
    NameCheckUnavailable,
    NameComparer,
)
from engine.saved_name_answers import saved_answers_judge
from engine.sonnet_judge import sonnet_judge
from engine.supplier_names import names_match

from .builders import bill_row, check_one, codes, judge_that_says


@pytest.mark.parametrize(
    "name_a, name_b",
    [
        ("Redwood Component Group", "Redwood Components"),
        ("Sterling Hardware Inc", "Sterling Hardware"),
        ("Blue Peak Logistics Ltd", "Bluepeak Logistics"),
        ("ACME, Co.", "Acme"),
        ("Smith & Sons LLP", "Smith and Sons"),
        ("Café Supplies", "Cafe Supplies"),
    ],
)
def test_tidied_names_match(name_a, name_b):
    assert names_match(name_a, name_b)


@pytest.mark.parametrize(
    "name_a, name_b",
    [
        ("Redwood Components", "Redwood Logistics"),
        ("Aurelius Technologies Ltd", "Aurelius Tech"),
        ("Group Ltd", "Inc Co"),
    ],
)
def test_other_names_do_not_match(name_a, name_b):
    assert not names_match(name_a, name_b)


def _fail(name_a, name_b):
    raise NameCheckUnavailable


def _check_abbreviated_supplier(judge):
    return check_one(bill_row(supplier="Oakdene Tmbr"), judge=judge)


def test_ai_same_passes_and_says_so():
    result = _check_abbreviated_supplier(judge_that_says(NameAnswer.SAME))
    assert result.status is Status.CLEAN
    assert result.notes == ["AI matched Oakdene Tmbr to Oakdene Timber Ltd."]


def test_ai_different_is_flagged():
    result = _check_abbreviated_supplier(judge_that_says(NameAnswer.DIFFERENT))
    assert codes(result) == {ReasonCode.PO_OTHER_SUPPLIER}


def test_failed_ai_check_needs_a_person_and_does_not_crash():
    assert codes(_check_abbreviated_supplier(_fail)) == {ReasonCode.SUPPLIER_UNCLEAR}


def test_ai_is_not_asked_when_plain_rules_settle_it():
    def must_not_be_called(name_a, name_b):
        raise AssertionError("The AI was asked")

    assert check_one(bill_row(supplier="Oakdene Timber"), judge=must_not_be_called)


def test_each_pair_is_asked_once_and_questions_are_capped():
    asked = []

    def judge(name_a, name_b):
        asked.append(name_a)
        return NameAnswer.SAME

    names = NameComparer(judge, [])
    names.compare("Supplier 0", "Target")
    answers = [names.compare(f"Supplier {n}", "Target") for n in range(40)]
    assert len(asked) == MAX_JUDGE_QUESTIONS_PER_RUN
    assert answers[-1] is NameAnswer.UNSURE


def test_saved_answers_replay_in_either_order(tmp_path):
    saved = tmp_path / "answers.json"
    saved.write_text(
        json.dumps(
            [{"name_a": "Aurelius Tech", "name_b": "Aurelius Technologies", "answer": "same"}]
        )
    )
    judge = saved_answers_judge(saved)
    assert judge("Aurelius Technologies Ltd", "Aurelius Tech") is NameAnswer.SAME
    with pytest.raises(NameCheckUnavailable):
        judge("Aurelius Tech", "Someone Else")


def _client_returning(*blocks):
    response = SimpleNamespace(content=list(blocks))
    return SimpleNamespace(messages=SimpleNamespace(create=lambda **_: response))


def test_sonnet_answer_is_read_past_its_thinking():
    thinking = SimpleNamespace(type="thinking")
    text = SimpleNamespace(type="text", text='{"answer": "different"}')
    assert sonnet_judge(_client_returning(thinking, text))("A", "B") is NameAnswer.DIFFERENT


@pytest.mark.parametrize("text", ["", "not json", '{"answer": "maybe"}', "{}"])
def test_unreadable_sonnet_answer_is_unavailable(text):
    client = _client_returning(SimpleNamespace(type="text", text=text))
    with pytest.raises(NameCheckUnavailable):
        sonnet_judge(client)("A", "B")


def test_sonnet_error_is_unavailable():
    def create(**_):
        raise anthropic.AnthropicError("bad key")

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    with pytest.raises(NameCheckUnavailable):
        sonnet_judge(client)("A", "B")
