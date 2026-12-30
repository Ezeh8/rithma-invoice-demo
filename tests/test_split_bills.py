"""One order billed in several parts. PO-1 is either 10 boards at £20 or, for a
fixed-price job, 1 at £5,000."""

import itertools

import pytest

from engine.models import ReasonCode, Status
from engine.name_comparer import NameAnswer
from engine.run_checks import run_checks

from .builders import bill_row, codes, codes_per_bill, judge_that_says, po_row, supplier_row

CLEAN, FLAGGED, RULES = Status.CLEAN, Status.FLAGGED, Status.NEEDS_YOUR_RULES
JOB = po_row(quantity="1", unit_price="£5,000")


def run_parts(parts: list[dict], po: dict, **options):
    rows = [bill_row(invoice_number=f"INV-{n}", **part) for n, part in enumerate(parts, start=1)]
    return run_checks(rows, [po], **options)


def by_amount(*amounts: str, po: dict = JOB):
    return run_parts([{"quantity": "1", "unit_price": amount} for amount in amounts], po)


def by_quantity(*quantities: str, po: dict | None = None):
    return run_parts([{"quantity": quantity} for quantity in quantities], po or po_row())


def statuses(run):
    return [result.status for result in run.bills]


@pytest.mark.parametrize("amounts", list(itertools.permutations(["3000", "1500", "500"])))
def test_amounts_that_complete_a_fixed_price_order_are_clean_in_any_order(amounts):
    run = by_amount(*amounts)
    assert statuses(run) == [CLEAN] * 3
    assert run.bills[1].notes == [
        "Part 2 of 3 in this file. The bills cover all of PO-1 (£5,000.00)."
    ]


@pytest.mark.parametrize("quantities", [("6", "4"), ("4", "6"), ("2.5", "7.5")])
def test_quantities_that_complete_an_order_are_clean(quantities):
    assert statuses(by_quantity(*quantities)) == [CLEAN, CLEAN]


def test_first_part_by_amount_shows_what_is_left():
    [result] = by_amount("£3,000").bills
    assert result.status is RULES
    assert codes(result) == {ReasonCode.PART_BILLED}
    assert result.reasons[0].message == (
        "This needs your rules: PO-1 looks part billed. The bills so far cover "
        "£3,000.00 of £5,000.00, which leaves £2,000.00. It could also be a lower price."
    )


def test_first_part_by_quantity_shows_what_is_left():
    [result] = by_quantity("6").bills
    assert codes(result) == {ReasonCode.PART_BILLED}
    assert result.reasons[0].message == (
        "This needs your rules: PO-1 looks part billed. "
        "The bills so far cover 6 of 10, which leaves 4."
    )


def test_parts_that_go_over_the_order_are_all_flagged():
    run = by_amount("3000", "2500")
    assert codes_per_bill(run) == [{ReasonCode.PO_OVER_BILLED}] * 2
    assert statuses(run) == [FLAGGED, FLAGGED]
    assert run.bills[0].reasons[0].message == (
        "The bills on PO-1 come to £5,500.00. That is £500.00 more than the £5,000.00 ordered."
    )


def test_part_bill_after_a_full_bill_flags_only_the_extra_one():
    assert statuses(by_quantity("10", "4")) == [CLEAN, FLAGGED]


def test_equal_halves_need_a_person_because_they_look_like_a_duplicate():
    run = by_amount("2500", "2500")
    assert codes_per_bill(run) == [{ReasonCode.PART_BILLED}, {ReasonCode.POSSIBLE_DUPLICATE}]
    assert statuses(run) == [RULES, FLAGGED]
    assert "only if invoice INV-2 is not a duplicate" in run.bills[0].reasons[0].message
    assert "cover all of PO-1" in run.bills[1].notes[0]


def test_pennies_lost_when_splitting_an_amount_are_not_an_overcharge():
    assert statuses(by_amount("1666.66", "1666.67", "1666.68")) == [CLEAN] * 3
    assert statuses(by_amount("3000", "2000.05")) == [FLAGGED, FLAGGED]


def test_one_unit_missing_is_never_rounded_away():
    cheap = po_row(quantity="1000", unit_price="0.005")
    parts = [{"quantity": quantity, "unit_price": "0.005"} for quantity in ("600", "399")]
    assert statuses(run_parts(parts, cheap)) == [RULES, RULES]


def test_wrong_price_on_one_part_is_flagged_without_upsetting_the_other():
    parts = [{"quantity": "6", "unit_price": "22"}, {"quantity": "4"}]
    assert codes_per_bill(run_parts(parts, po_row())) == [{ReasonCode.PRICE_DIFFERENT}, set()]


def test_quantity_order_billed_by_amount_is_not_passed_but_is_explained():
    parts = [{"quantity": "1", "unit_price": "120"}, {"quantity": "1", "unit_price": "80"}]
    run = run_parts(parts, po_row())
    assert statuses(run) == [FLAGGED, FLAGGED]
    assert "may have been split by amount" in run.bills[0].notes[0]


def test_second_bill_at_a_corrected_price_is_over_billed():
    """The old engine's adversarial case: one order, billed in full twice."""
    run = run_parts([{"unit_price": "18"}, {}], po_row())
    assert ReasonCode.PO_OVER_BILLED in codes(run.bills[1])


def test_two_parts_on_one_invoice_number_are_still_a_duplicate_item():
    run = run_checks([bill_row(quantity="6"), bill_row(quantity="4")], [po_row()])
    assert codes_per_bill(run) == [{ReasonCode.DUPLICATE}]


def test_repeated_row_does_not_distort_the_total():
    rows = [
        bill_row(quantity="6"),
        bill_row(invoice_number="INV-2", quantity="4"),
        bill_row(invoice_number="INV-2", quantity="4"),
    ]
    assert codes_per_bill(run_checks(rows, [po_row()])) == [set(), {ReasonCode.DUPLICATE}]


def test_credit_note_does_not_count_towards_the_total():
    run = by_quantity("6", "4", "-4")
    assert codes_per_bill(run) == [set(), set(), {ReasonCode.CREDIT_NOTE}]


def test_another_supplier_cannot_complete_the_order():
    parts = [{"quantity": "6"}, {"quantity": "4", "supplier": "Kestrel Steel"}]
    listed = [supplier_row(), supplier_row(supplier="Kestrel Steel")]
    first, second = run_parts(parts, po_row(), supplier_rows=listed).bills
    assert codes(first) == {ReasonCode.PART_BILLED}
    assert {
        ReasonCode.PO_OTHER_SUPPLIER,
        ReasonCode.QUANTITY_LOWER,
        ReasonCode.SECOND_BILL_ON_PO,
    } <= codes(second)


def test_supplier_name_the_ai_matched_can_complete_the_order():
    parts = [{"quantity": "6"}, {"quantity": "4", "supplier": "Oakdene Tmbr"}]
    run = run_parts(parts, po_row(), judge=judge_that_says(NameAnswer.SAME))
    assert statuses(run) == [CLEAN, CLEAN]


@pytest.mark.parametrize(
    "already_billed, amount, status",
    [
        ("£3,000", "2000", CLEAN),
        ("£3,000", "1000", RULES),
        ("£3,000", "2500", FLAGGED),
        ("£3,000", "5000", FLAGGED),
        ("0", "5000", CLEAN),
        ("", "5000", CLEAN),
    ],
)
def test_already_billed_counts_bills_from_earlier_months(already_billed, amount, status):
    run = by_amount(amount, po=JOB | {"already_billed": already_billed})
    assert statuses(run) == [status]


def test_already_billed_works_for_quantity_orders():
    assert statuses(by_quantity("4", po=po_row(already_billed="120"))) == [CLEAN]


@pytest.mark.parametrize(
    "cell, problem",
    [("some", "Already billed is not a number."), ("-5", "Already billed cannot be negative.")],
)
def test_bad_already_billed_value_is_refused(cell, problem):
    [refused] = run_checks([], [po_row(already_billed=cell)]).refused_rows
    assert refused.message == f"Purchase orders row 2: {problem}"


def test_second_bill_on_a_po_with_several_lines_needs_your_rules():
    rows = [bill_row(), bill_row(invoice_number="INV-2", item="Pine Board")]
    run = run_checks(rows, [po_row(), po_row(item="Pine Board")])
    assert codes(run.bills[1]) == {ReasonCode.SEVERAL_LINES_ON_PO, ReasonCode.SECOND_BILL_ON_PO}
    assert statuses(run) == [RULES, RULES]


@pytest.mark.parametrize("po_number, shown", [("1001", "PO 1001"), ("PO-1001", "PO-1001")])
def test_po_is_named_naturally(po_number, shown):
    run = run_parts([{"quantity": "6", "po_number": po_number}], po_row(po_number=po_number))
    assert f"your rules: {shown} looks part billed" in run.bills[0].reasons[0].message


def test_totals_are_true_when_the_billed_price_is_wrong():
    """Pound totals would be misleading here, so quantity orders show quantities."""
    [one_at_120] = run_parts([{"quantity": "1", "unit_price": "120"}], po_row()).bills
    assert "cover 1 of 10, which leaves 9." in one_at_120.reasons[-1].message
    parts = [{"quantity": "6", "unit_price": "22"}, {"quantity": "6"}]
    over = run_parts(parts, po_row()).bills[1]
    assert over.reasons[0].message == (
        "The bills on PO-1 come to 12. That is 2 more than the 10 ordered."
    )


def test_lower_price_on_a_single_unit_is_not_passed_as_clean():
    [result] = by_amount("4800").bills
    assert result.status is RULES
    assert result.reasons[0].message.endswith("It could also be a lower price.")
