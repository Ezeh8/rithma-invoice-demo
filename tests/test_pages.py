import csv

import pytest
from fastapi.testclient import TestClient

from sample import SAMPLE_DIR
from web.app import app


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def results_page(client):
    return client.post("/sample").text


def test_start_page_opens_without_login_and_has_the_sample_button(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "Try sample data" in page.text


def test_opening_the_sample_address_does_not_run_the_check(client):
    page = client.get("/sample").text
    assert "Try sample data" in page
    assert "bills to review" not in page


def test_results_show_totals_reasons_and_explanation(results_page):
    assert "of bills to review" in results_page
    assert "It is not money lost." in results_page
    assert "The price is higher than the PO: £52.50 each, not £48.00, before VAT." in results_page
    assert "Bills row 29: Price is not a number." in results_page
    assert "Likely PO" in results_page
    assert "Want us to run this for you every month?" in results_page


def test_only_the_last_four_digits_of_accounts_reach_the_page(results_page):
    for file_name in ("bills.csv", "suppliers.csv"):
        with (SAMPLE_DIR / file_name).open(encoding="utf-8") as file:
            for row in csv.DictReader(file):
                assert row["account_number"] not in results_page
                assert row["sort_code"] not in results_page
    assert "Ends 6618" in results_page
    assert "Ends 1035 (supplier list)" in results_page


def test_every_bill_is_on_the_page(results_page):
    with (SAMPLE_DIR / "bills.csv").open(encoding="utf-8") as file:
        invoices = {row["invoice_number"] for row in csv.DictReader(file)} - {"LP-6419"}
    assert len(invoices) == 25
    assert all(f"Invoice {invoice}," in results_page for invoice in invoices)


def test_page_loads_nothing_from_other_sites(client, results_page):
    assert "http://" not in results_page and "https://" not in results_page
    assert "default-src 'none'" in client.get("/").headers["content-security-policy"]


@pytest.mark.parametrize(
    "path",
    [
        "style.css",
        "fonts/Aujournuit-Regular.woff2",
        "fonts/LibreFranklin-Variable.woff2",
        "fonts/Absans-Regular.woff2",
    ],
)
def test_static_files_are_served(client, path):
    assert client.get(f"/static/{path}").status_code == 200
