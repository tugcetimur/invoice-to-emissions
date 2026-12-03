"""The unseen answer key must agree with the unseen invoices and with itself.

I write this key by hand, after the code freeze (tag v2-freeze) and before the
official run (measurement plan in docs/v2-electricity-design.md). These are the same checks
as on the dev key. A row is checked once its expected_outcome is filled in; empty rows are skipped.
"""

import csv
from pathlib import Path

import pdfplumber
import pytest

from tests.test_ground_truth_uk_electricity import FACTOR, RULE_BY_TARIFF, appears

UNSEEN_DIR = Path("data/uk_electricity/unseen")
KEY = Path("tests/ground_truth_uk_electricity_unseen.csv")
GROUP_PREFIX = {"known_layouts": "K", "new_layouts": "N"}

with open(KEY, newline="", encoding="utf-8") as f:
    ROWS = list(csv.DictReader(f))
IDS = [row["invoice_id"] for row in ROWS]


def filled(row):
    if not row["expected_outcome"]:
        pytest.skip("not filled in yet")


def pdf_text(name):
    with pdfplumber.open(UNSEEN_DIR / name) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def test_the_key_has_one_row_per_unseen_invoice():
    in_key = {row["file_name"] for row in ROWS}
    on_disk = {str(path.relative_to(UNSEEN_DIR)) for path in UNSEEN_DIR.glob("*/*.pdf")}
    assert in_key == on_disk, f"only in key: {len(in_key - on_disk)}, only on disk: {len(on_disk - in_key)}"
    assert len(IDS) == len(set(IDS))


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_the_id_names_the_group(row):
    group = row["file_name"].split("/")[0]
    assert row["invoice_id"].startswith(GROUP_PREFIX[group] + "-")


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_the_quantity_and_the_amount_due_appear_in_the_invoice_text(row):
    filled(row)
    text = pdf_text(row["file_name"])
    # A consumption that is the sum of several lines is not printed as one number: write
    # "derived_quantity" in twist and the lines in source_notes.
    if "derived_quantity" not in row["twist"] and float(row["import_kwh"]) > 0:
        assert appears(text, row["import_kwh"]), f"{row['invoice_id']}: import_kwh not found in the text"
    if row["amount_due"]:
        assert appears(text, row["amount_due"]), f"{row['invoice_id']}: amount_due not found in the text"


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_the_location_based_emission_follows_the_factor(row):
    filled(row)
    assert float(row["kg_co2e_location_based"]) == pytest.approx(float(row["import_kwh"]) * FACTOR, abs=0.001)


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_the_market_based_emission_follows_its_rule(row):
    filled(row)
    rule, market = row["market_based_rule"], row["kg_co2e_market_based"]
    if rule == "zero":
        assert float(market) == 0.0
    elif rule == "same":
        assert float(market) == pytest.approx(float(row["kg_co2e_location_based"]), abs=0.001)
    else:
        assert rule == "review" and market == ""


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_the_market_based_rule_follows_the_design(row):
    filled(row)
    assert row["market_based_rule"] == RULE_BY_TARIFF[row["tariff"]]


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_an_invoice_that_contradicts_itself_goes_to_review(row):
    filled(row)
    if "readings_mismatch" in row["twist"] or "amount_mismatch" in row["twist"]:
        assert row["expected_outcome"] == "review"


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_export_is_never_taken_off_the_consumption(row):
    filled(row)
    if float(row["export_kwh"]) > 0:
        assert float(row["import_kwh"]) > 0


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_the_period_the_outcome_and_the_tariff_are_valid(row):
    filled(row)
    assert row["period_start"] <= row["period_end"]
    assert row["expected_outcome"] in {"process", "review", "either"}
    if row["expected_outcome"] == "either":
        assert row["source_notes"], f"{row['invoice_id']}: 'either' needs a written reason in source_notes"
    assert row["tariff"] in RULE_BY_TARIFF
    assert row["unit_shown"] in {"kWh", "MWh"}
