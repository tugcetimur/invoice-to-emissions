# v2 results: the official run on the unseen set

Run once on 3 December 2026, after the code freeze (tag `v2-freeze`), the answer key (b3fcfbb) and the predictions (e75f65c). The raw output is in `docs/v2-official-run-output.txt`. The unseen set is now burned: any new claim needs a new unseen set.

## Result

| | known_layouts | new_layouts | Total |
|---|---|---|---|
| Invoices | 17 | 18 | 35 |
| Outcome matches the key | 17 | 18 | **35** |
| Processed | 3 | 2 | 5 |
| Sent to review | 14 | 16 | 30 |
| **Silent errors** | 0 | 0 | **0** |
| Crashes | 0 | 0 | 0 |

A silent error is a processed invoice with a wrong kWh, unit, energy type or period. All 5 processed invoices match the key on every critical field, on export and on both emissions:

| Invoice | kWh | Period | Location (kg) | Market (kg) | Market basis |
|---|---|---|---|---|---|
| K-01 | 420 | 2025-02 | 74.340 | 74.340 | grid_average_fallback |
| K-02 | 450 (export 80) | 2025-01 | 79.650 | 79.650 | grid_average_fallback |
| K-03 | 420 | 2025-01 | 74.340 | 74.340 | grid_average_fallback |
| N-01 | 420 | 2026-10 | 74.340 | 74.340 | grid_average_fallback |
| N-03 | 390 | 2025-01 | 69.030 | 0 | REGO |

Location-based total: 0.371 tCO2e. Market-based total: 0.302 tCO2e.

## Why the 30 invoices went to review

| Invoices | Count | Reasons |
|---|---|---|
| K-04 to K-17 (L5 template) | 14 | `readings_mismatch` and `amount_mismatch`: the invoice contradicts itself |
| N-02 | 1 | `period_not_found`, `energy_type_unknown` |
| N-04 to N-18 (N3 template) | 15 | `gas_marker_found` ("Natural gas" in the fuel-mix box); also `period_crosses_year` (5), `line_sign_unclear` and `net_not_found` on the export invoices (5), `period_conflict` (2) |

## Predictions against the result

| Prediction | Result |
|---|---|
| 0 silent errors | correct |
| 3 processed in known_layouts, 2 in new_layouts | correct (written as "match the key on 3 of 17 / 2 of 18"; the outcome matched on 17 of 17 and 18 of 18) |
| Invoices with import and export may cause errors | no error: K-02 kept export apart, and the 5 export invoices in new_layouts went to review |

## What the run shows

1. **The LLM alone would have made silent errors.** It read a meter reading on 5 invoices (12910, 15880, 39203, 10909, 41524), a value 100 times too large on 2 (69100, 24900), 9 instead of 390 on 1, and the bill date as the period end on 2. Rule 8 and the review rules stopped every one.
2. **On the N3 template the arithmetic did not run.** The regex read the right kWh on all 15, but 8 were confirmed only by agreement of the two readers (`confirmed_by_agreement_only`). Without the gas marker, N-09, N-12 and N-15 would have been processed on that weaker evidence (with the right values).
3. **One right outcome for another reason.** The key expects `amount_mismatch 246.86 vs 246.85` on N-17 (half-up rounding); the code did not find it and sent the invoice to review for other reasons.
4. **The cost of zero silent errors is a high review rate:** 30 of 35 invoices (86%).

## For v3

- Read the priced line and the readings on the N3 layout, so the arithmetic confirms the values.
- Do not count a fuel-mix line ("Natural gas 43%") as a gas marker.
- Read a credit line after VAT (Smart Export Guarantee) as export.
- A new unseen set for any new claim.
