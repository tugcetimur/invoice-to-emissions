# How to write the unseen answer key

The key is `tests/ground_truth_uk_electricity_unseen.csv`. It has one row for each of the 35 unseen invoices, with `invoice_id` and `file_name` filled in. K-01 to K-17 are known_layouts, and N-01 to N-18 are new_layouts.

## Rules
- Write the key after the code freeze (tag `v2-freeze`) and before the official run, as the measurement plan says.
- Write it by hand. Do not run the code or the pipeline on the unseen set, and do not ask an AI to read the invoices.
- Apply rules 1 to 8 from `docs/v2-electricity-design.md` yourself. Write what the rules say should happen, not what you think the code will do.
- After each invoice, run the consistency test. It checks every row whose `expected_outcome` is filled in:
  ```bash
  pytest tests/test_ground_truth_uk_electricity_unseen.py
  ```
- Commit the key before you write the predictions.

## For each invoice, in this order

**1. What is it?**
- `layout`: give each distinct look a short name (for example U1 table, U2 statement). Invoices that share a template get the same name.
- `supplier`, `doc_type` (the title printed on the invoice), `currency`.
- Is it electricity? Look for "electricity", "MPAN" or a 13-digit supply number. If it also has gas words (gas, m3, MPRN, calorific), the outcome is `review`.

**2. Billing period**
- `period_start` and `period_end` as YYYY-MM-DD.
- If there is no date range, or two different ranges: `review`.
- If the period spans two years: `review` (`period_crosses_year`).

**3. Consumption (rules 1, 2, 3, 5 and 6)**
- `import_kwh`: the kWh used in the period. Take it from the USED column or the consumption line, never from a meter reading.
- With several import lines (day and night): add them. Write `derived_quantity` in `twist` and the lines in `source_notes` (for example `1,450 + 820 kWh`).
- `export_kwh`: exported kWh, 0 if none. Never subtract it from `import_kwh`.
- `unit_shown`: kWh or MWh. In MWh, write `import_kwh` in kWh (x 1,000).

**4. Do the checks the invoice allows (rule 2)**

| Check | If it fails, write in `twist` |
|---|---|
| CURR - PREV = consumption (x multiplier if printed) | `readings_mismatch <CURR-PREV> vs <consumption>` |
| each line: kWh x rate = amount, to the penny | `amount_mismatch <calculated> vs <shown>` |
| consumption x rate + days x daily charge = usage amount | `amount_mismatch <calculated> vs <shown>` |
| the lines + standing charge - export credit = net | `net_mismatch <calculated> vs <shown>` |

- One failed check means `review`.
- If no check can be done (no readings, no rate, no amounts), write `no_check` in `twist`. Then `expected_outcome` is `process` only if a careful reader would surely read the same number; otherwise `review` or `either` with a reason.

**5. Money (information only, never stops the invoice)**
- `net_amount`, `vat_amount`, `export_credit`, `invoice_total`, `amount_due`.
- Two totals that disagree: keep the one that equals net + VAT and note `total_conflict <other> vs <kept>`.
- VAT that is not net x 0%, 5% or 20%: note `vat_mismatch <expected> vs <shown>`.

**6. Tariff and market-based (the REGO rule)**

| What the invoice says | `tariff` | `market_based_rule` | `kg_co2e_market_based` |
|---|---|---|---|
| "REGO" with "100%" or a kWh amount for the whole supply, on the invoice | `green_rego` | `zero` | 0 |
| green, renewable, eco, wind or carbon words without REGO | `green_claimed` or `green_label` | `review` | empty |
| "Solar" in the tariff name, no export on the invoice | `solar_label` | `review` | empty |
| mixed renewable | `mixed` | `review` | empty |
| export (SEG) and no green claim | `solar_export` | `same` | = location-based |
| no claim | `standard` | `same` | = location-based |

- `tariff_label`: the tariff text as printed.
- A supplier's own emission claim ("saved 84.2 kg CO2"): note `supplier_claim_ignored`. It is not REGO evidence.

**7. Emissions**
- `kg_co2e_location_based` = `import_kwh` x 0.177, to 3 decimals.
- `kg_co2e_market_based`: from the table above.

**8. Outcome**
- `expected_outcome`:
  - `review` if any stopping reason from "Review reasons and flags" in the design document applies;
  - otherwise `process`;
  - `either` only with a written reason in `source_notes`.
- A market-based review does not stop the invoice: it can still be `process`.
- `source_notes`: anything a reader of the key should know, in one or two sentences.

## Before commit
- Every row has `expected_outcome`.
- The consistency test passes.
- Count per group: how many `process` and how many `review`. You will need these numbers for the predictions.
