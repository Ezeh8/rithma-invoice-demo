"""Expected results for the sample bills, written by hand from the rules.

LP-6417 waits for a recorded Sonnet answer. Until there is one, it correctly
asks for a person. Once Sonnet says "same", it becomes clean.
"""

import json
from pathlib import Path

import pytest

from engine.models import BankCheck, Status
from engine.models import ReasonCode as Code
from engine.name_comparer import NameAnswer, NameCheckUnavailable
from engine.saved_name_answers import pair_key
from sample import check_sample_data

from .builders import codes

NAME_PAIRS_FILE = Path(__file__).parent.parent / "data" / "name_pairs.json"

EXPECTED = {
    "TS-10431": set(),
    "PP-3381": set(),
    "ST-2209": set(),
    "DF-9014": set(),
    "CS-118": set(),
    "CS-131": set(),
    "TS-10467": set(),
    "QC-5562": {Code.PRICE_DIFFERENT},
    "LP-6403": {Code.PRICE_DIFFERENT},
    "HP-1187": {Code.QUANTITY_HIGHER},
    "BP-4410": {Code.BANK_DETAILS_DIFFERENT},
    "FT-8821": {Code.DUPLICATE},
    "TS-10482": {Code.POSSIBLE_DUPLICATE, Code.PO_OVER_BILLED},
    "ST-2240": {Code.PO_MISSING},
    "OB-7758": {Code.PO_NOT_FOUND},
    "PP-3390": {
        Code.PO_OTHER_SUPPLIER,
        Code.QUANTITY_LOWER,
        Code.SECOND_BILL_ON_PO,
    },
    "QC-5580": {Code.ITEM_DIFFERENT},
    "HX-0214": {Code.SUPPLIER_UNCLEAR},
    "LP-6417": {Code.SUPPLIER_UNCLEAR},
    "CS-140": {Code.PO_OVER_BILLED},
    "CS-152": {Code.PO_OVER_BILLED},
    "OB-7741": {Code.PART_BILLED},
    "WE-0081": {Code.RETENTION_OR_CIS},
    "FT-8840": {Code.SEVERAL_ITEMS_ON_BILL, Code.SEVERAL_LINES_ON_PO},
    "BP-CN09": {Code.CREDIT_NOTE},
}


@pytest.fixture(scope="module")
def run():
    return check_sample_data()


def test_sample_has_25_bills_with_the_expected_reasons(run):
    assert run.checked_count == 25
    assert {result.bill.invoice_number: codes(result) for result in run.bills} == EXPECTED


def test_sample_covers_every_reason(run):
    assert set.union(*(codes(result) for result in run.bills)) == set(Code)


def test_sample_totals(run):
    assert run.count(Status.CLEAN) == 7
    assert run.count(Status.FLAGGED) == 14
    assert run.count(Status.NEEDS_YOUR_RULES) == 4


def test_sample_shows_likely_po_and_all_three_bank_outcomes(run):
    by_invoice = {result.bill.invoice_number: result for result in run.bills}
    assert by_invoice["ST-2240"].likely_purchase_order.po_number == "PO-4515"
    assert by_invoice["OB-7758"].likely_purchase_order.po_number == "PO-4518"
    assert by_invoice["WE-0081"].bank_check is BankCheck.NOT_CHECKED
    assert {result.bank_check for result in run.bills} == set(BankCheck)


def test_sample_shows_one_row_that_could_not_be_read(run):
    [refused] = run.refused_rows
    assert refused.message == "Bills row 29: Price is not a number."


def test_sample_once_sonnet_gives_the_answers_we_expect():
    expected_answers = {
        pair_key(pair["name_a"], pair["name_b"]): NameAnswer(pair["expected"])
        for pair in json.loads(NAME_PAIRS_FILE.read_text())
    }

    def judge(name_a, name_b):
        try:
            return expected_answers[pair_key(name_a, name_b)]
        except KeyError:
            raise NameCheckUnavailable from None

    by_invoice = {r.bill.invoice_number: r for r in check_sample_data(judge).bills}
    assert by_invoice["LP-6417"].status is Status.CLEAN
    assert by_invoice["LP-6417"].notes == [
        "AI matched Larkrindle Paper Merchants to Larkrindle Paper Ltd."
    ]
    assert codes(by_invoice["HX-0214"]) == {Code.SUPPLIER_UNCLEAR}
