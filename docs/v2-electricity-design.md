# v2 design: UK electricity invoices

Scope: UK electricity bills only (brown, green, solar and mixed tariffs).
Development set: `data/uk_electricity/dev/` (12 invoices, 5 layouts). Answer key: `tests/ground_truth_uk_electricity_dev.csv`.
Unseen set: `data/uk_electricity/unseen/` (35 invoices, locked). It is not opened until the code is frozen.

This document is a draft. The sections below are filled in as decisions are made.

## What has to be right

The goal is a correct emission, not a perfect copy of the invoice. The emission is kWh x factor; the price is never part of it. So the fields are split into three levels:

| Level | Fields | If a value cannot be confirmed |
|---|---|---|
| 1. Critical | import kWh, unit, energy type (electricity), billing period | the invoice goes to review |
| 2. Market-based evidence | REGO statement and its scope | market-based is left empty and goes to review; the invoice is still processed with its location-based emission |
| 3. Information | payable total, VAT, standing charge, supplier, invoice number, account number, export kWh | kept if read, left empty if not, a flag if inconsistent; never stops the invoice |

Why the billing period is critical: it picks the factor year and the reporting year, and it is how a duplicate invoice is found.
The price and the line amounts are not critical, but they are used as evidence: when kWh x rate gives the amount printed on the invoice, the kWh are confirmed (rules 2 and 5). A wrong kWh breaks that arithmetic; a wrong total does not change the emission.

## Findings from the dev set

### Where the L1 quantities came from (checked 13 Nov 2026)

In the baseline the local model read 12,450, 15,400 and 7,680 kWh for the three L1 invoices. The answer key says 460, 480 and 440.
On all three invoices the consumption is in a meter table:

```
METER TYPE PREV CURR USED (KWH) RATE (P) AMOUNT (£)
E19M-004921 Actual 12,450 12,910 460 26.50p £121.90
```

| Invoice | PREV | CURR | USED | Read by the model |
|---|---|---|---|---|
| D-01 | 12,450 | 12,910 | 460 | 12,450 (PREV) |
| D-02 | 15,400 | 15,880 | 480 | 15,400 (PREV) |
| D-03 | 7,680 | 8,120 | 440 | 7,680 (PREV) |

The model took the first number of the row, which is the previous meter reading. The price plausibility check caught all three (about 1p per kWh) and sent them to review.

The meter row checks itself:
- CURR - PREV = USED: 12,910 - 12,450 = 460
- USED x RATE = AMOUNT: 460 x 26.50p = £121.90 (D-02: 480 x 25.50p = £122.40, D-03: 440 x 25.80p = £113.52)

### Two totals that do not agree (D-02)

D-02 shows "TOTAL AMOUNT DUE £138.45" at the top and "TOTAL PAYABLE £142.19" at the bottom.
The lines add up to £142.19 (£135.42 + £6.77 VAT), so the top figure is wrong. The answer key uses £142.19.

### L5: the readings and the money contradict the consumption (checked 13 Nov 2026)

The L5 statements (D-07 to D-12) print labelled lines: "Previous reading", "Current reading", "Consumption for period", a unit rate, a daily standing charge and one amount for "Electricity usage and standing charge".
On all six, neither the readings nor the money agree with the consumption:

| Invoice | CURR - PREV | Consumption | Usage x rate + days x standing charge | Amount shown |
|---|---|---|---|---|
| D-07 | 24,638 | 263.1 | £76.71 | £69.25 |
| D-08 | 44,716 | 330.5 | £108.94 | £91.08 |
| D-09 | 51,171 | 176.9 | £48.23 | £42.64 |
| D-10 | 70,249 | 286.4 | £86.92 | £77.51 |
| D-11 | 52,898 | 241.8 | £68.77 | £64.87 |
| D-12 | 164 | 164.8 | £44.54 | £39.82 |

The baseline read the consumption correctly on all six, but the invoice gives no way to confirm it. On a real bill a reading difference can differ from the billed kWh when a meter multiplier is printed, when the meter was exchanged (two meter rows) or when the register rolled over. None of these is shown here, and 24,638 / 263.1 is not a whole-number multiplier.
These invoices are synthetic ("illustrative", "fictional training document"). They stay in the dev set as a test of the contradiction case.

### L2 to L4: several lines, solar export and totals (checked 13 Nov 2026)

| Invoice | Lines | Consumption | Every line and the net reconcile | Totals |
|---|---|---|---|---|
| D-04 (L2, smart meter, no readings) | day 210 x 27.20p = £57.12, night 160 x 18.50p = £29.60, standing charge 31 days x 41.30p = £12.80 | 370 | yes, net £99.52, VAT 5% £4.98 | £104.50, one value |
| D-05 (L3, commercial) | day 1,450 x 28.40p = £411.80, night 820 x 19.10p = £156.62, capacity and standing fee 31 days x 120p = £37.20 | 2,270 | yes, net £605.62, VAT 20% £121.12 | £726.74, one value |
| D-06 (L4, solar) | import 11,480 - 11,200 = 280 x 24p = £67.20, export 2,300 - 2,100 = 200 shown as -200 x -15p = -£30.00, standing charge 31 x 45p = £13.95 | 280 | yes, net £51.15, VAT on the import line only £3.36 | £58.40 in the header, £54.51 in the table |

Traps on these layouts: the "31 days" of the standing charge is not kWh; the solar export is printed as -200 kWh; 280 - 200 = 80 is not the consumption.
D-04 also prints a supplier claim ("your 100% renewable tariff saved 84.2 kg CO2 this month"), which is more than the invoice's whole location-based emission (65.49 kg).

VAT (HMRC VAT Notice 701/19, checked on GOV.UK on 13 Nov 2026): 5% for domestic and low use (up to an average of 33 kWh a day or 1,000 kWh a month), 20% for business use above that, and the standing charge is taxed at the same rate as the supply. A temporary 0% rate applies in Great Britain from 1 October 2026 to 30 June 2027; Northern Ireland stays at 5%.
D-01 and D-03 show VAT that is not 5% of their net (£6.94 instead of £6.80, £6.53 instead of £6.35). D-06 charges VAT on the import line only, while the notice says the standing charge carries VAT too.

## Rules from these findings

1. **Consumption comes from the USED column**, not from a meter reading. In a meter table the regex reader finds the header row (`PREV CURR USED`) and reads the columns by their position.
2. **Consumption is confirmed only when the invoice checks itself.** Every check the invoice allows must pass:
   - **Readings:** if previous and current readings are shown, CURR - PREV must equal the consumption exactly. If a multiplier is printed, use (CURR - PREV) x multiplier.
   - **Money:** if a unit rate and a line amount are shown, consumption x rate must equal the amount to the penny. If the line also includes the standing charge, add days x standing charge first.

   If any check fails, the invoice goes to review, and the reason records both numbers (for example `readings_mismatch 24638 vs 263.1`). If no check can be run (no readings, no rate), the kWh are confirmed only when both readers read the same number; otherwise the invoice goes to review.
   Why: two independent numbers on the invoice must agree before we trust either one. A label tells us which number the supplier meant; it does not prove the number is right.
3. **A quantity equal to a meter reading (PREV or CURR) always goes to review**, whichever reader produced it.
4. **Totals never stop an invoice.** The payable total is information (level 3). When the invoice shows two totals that disagree, the one that equals net + VAT is kept and the record says `total_conflict <other> vs <kept>`. When neither equals net + VAT, both are kept and the record says `total_unresolved`.
   Why: the total is not part of the emission. A wrong total does not make the emission wrong, so it is recorded, not reviewed.
5. **Several import lines are added; nothing else is.** Consumption is the sum of the kWh on import lines (unit kWh, positive rate, positive amount). Standing charge or capacity days, CCL lines, export lines, negative lines and meter readings are never added. Every check must pass:
   - each line: kWh x rate = amount (rounded half up to the penny);
   - sum of the lines + standing charge - export credit = net.

   The step from net to the payable total (VAT) is not part of this check; it is information under rule 4 and the VAT note.

   Why: if a line is missing, counted twice, or days are read as kWh, the sum no longer matches the net.
6. **Export is never consumption.** Scope 2 uses the gross electricity bought from the grid, not the import minus the export (GHG Protocol Scope 2 Guidance, chapter 5, Table 5.1). Export kWh are stored in `export_kwh` and never enter Scope 2. A negative consumption, or one equal to import - export, goes to review. Solar used on site is not on the invoice, so the tool cannot report it; the record says `onsite_generation_not_on_invoice`.
7. **Supplier emission claims are ignored** (GHG Protocol Scope 2 Guidance, chapter 6: avoided emissions are reported apart and do not reduce the footprint). The text is recorded as `supplier_claim_ignored` and the number is not used. Such a claim is not REGO evidence.
8. **A value proved by the arithmetic wins over a reader that disagrees.** When the regex consumption comes from priced lines that check themselves and the LLM reads a different number, the invoice is processed with the regex value when all of these hold:
   - the net check passes too (sum of the lines + standing charge - export credit = net), so no line is missing or counted twice;
   - the LLM value does not pass the arithmetic itself (if two different values both check out, a human decides);
   - the conflict is recorded as `llm_disagreed <llm value> vs <regex value>` and counted in every measurement.

   Otherwise a conflict goes to review: a labelled value without a passing check, or an LLM value with no regex value, is never enough on its own.
   Why: two readers that agree are two guesses that match, and both can fall into the same trap. The arithmetic ties three independent numbers on the invoice together, and a wrong number almost never fits it. On D-01 the LLM read 12,450 (the previous reading): 12,450 x 26.50p = £3,299.25, not £121.90, so 460 is kept and the invoice is processed with `llm_disagreed 12450 vs 460`. The v1 policy already allowed a value to be confirmed "by both readers or by the checks"; the v1 rule that every conflict goes to a human came from a time when no reader could check itself.

**VAT is checked by arithmetic only, never by a fixed rate**, because the rate can be 0%, 5% or 20%. VAT that is not net x a rate of 0%, 5% or 20% is recorded as `vat_mismatch <expected> vs <shown>` and does not stop the invoice.

Examples:
- D-01: 12,910 - 12,450 = 460 and 460 x 26.50p = £121.90. Confirmed. Flag `vat_mismatch 6.80 vs 6.94`.
- D-02: £135.42 + £6.77 = £142.19, so £142.19 is kept. Processed with `total_conflict 138.45 vs 142.19`.
- D-05: £411.80 + £156.62 + £37.20 = £605.62. Consumption 2,270 kWh. Without the night line the sum is £449.00, not £605.62, so the invoice would go to review.
- D-06: consumption 280. £67.20 - £30.00 + £13.95 + £3.36 = £54.51, so £54.51 is kept. Processed with `total_conflict 58.40 vs 54.51`. 80 fails both checks (11,480 - 11,200 = 280, and 80 x 24p = £19.20, not £67.20).
- D-07: 24,638 is not 263.1, and £76.71 is not £69.25. Review, with both reasons.

These rules cover all five dev layouts. The Sustainability Manager reviewed them.
Still to verify: the GHG Protocol Scope 2 Guidance wording on data quality (sections 9.3 and 10.3.2), a UK source for meter multipliers, how VAT applies to SEG export payments, whether the 0% VAT period covers standing charges, and whether ESRS E1-5 asks for self-generated energy.

**Price plausibility check:** it uses the sum of the energy lines divided by the kWh, not the payable total, because the total includes VAT at a changing rate and may be one of two conflicting figures.

## Location-based and market-based emissions

Both totals are reported for every invoice (dual reporting, as in the GHG Protocol Scope 2 Guidance).
The rule below was reviewed by the Sustainability Manager. The standards references (GHG Protocol quality criteria, ESRS E1-6) come from secondary sources and must be checked against the primary text before publication.

**Location-based** is computed on every invoice: confirmed kWh x grid factor from `data/emission_factors.csv`.

**Market-based = 0 only when all three hold:**
1. The invoice text says "REGO" and gives the scope ("100%" or a kWh amount).
2. The REGO statement is on this invoice itself (in the tariff or supply section), not only in a footer slogan or a separate document. A statement on the invoice is taken as covering this billing period and this supply. This is an assumption: a full audit also needs the supplier's REGO or fuel mix disclosure for the year.
3. The kWh are confirmed by the consumption rules (for a meter table: rule 2 above).

**Market-based = review** means: no market-based number is written, the reason is recorded, and a human checks the evidence. It does not stop the invoice: when the location-based fields are confirmed, the invoice is processed and its location-based total counts. Market-based goes to review when:
- the tariff has a label without REGO evidence ("green", "100% renewable", "eco", "solar", "mixed");
- a percentage is given without REGO evidence, or only a share of the supply is covered;
- the tariff name and the invoice text contradict each other.

**Market-based = location-based** for tariffs with no green claim (brown tariffs). The residual mix is not available, so the record says `market_basis = grid_average_fallback`. The two totals are equal because of this fallback, not by accident. The code does not use a residual mix until a factor with its source and year is added to `emission_factors.csv`.

**Not zero:** a "Solar Electricity" tariff label without exported energy on the invoice is a supplier label, not on-site generation.

**How the code applies it (`src/uk_emissions.py`):**
- REGO evidence is "REGO" with its scope on the same line: "100%", or a kWh amount at least equal to the confirmed consumption. A smaller share is `rego_partial`, no scope is `rego_without_scope`; both go to market-based review.
- Assumption: the code cannot tell a tariff statement from a footer slogan by the text alone, so condition 2 is approximated by "same line". This is checked by hand on the unseen key.
- Green claim words: green, renewable, eco, wind, zero carbon, low carbon, net zero, carbon neutral, and "solar" only when the invoice has no export (with export it describes the customer's own panel, as on D-06).
- A line with the supplier's own emission claim is never REGO or green evidence; it is flagged `supplier_claim_ignored`.
- Emissions are written only for a processed invoice. A period that crosses a year boundary goes to review (`period_crosses_year`). A period in another year than the factor is flagged `factor_year_differs`.

**Checks that catch a wrong value:**
- `market_based = 0` requires `market_basis = REGO` and the word "REGO" in `evidence_text`, otherwise error.
- `market_based > location_based` goes to review.
- An invoice period that crosses a year boundary goes to review (no pro-rata policy yet).

**Fields kept for the audit trail:** `factor_value`, `factor_source`, `factor_year`, `method` (location or market), `market_basis` (REGO, residual_mix, supplier_specific, grid_average_fallback, unknown), `evidence_text`, `evidence_page`.

**Dev set (answer key):**

| Invoice | Tariff text | Market-based |
|---|---|---|
| D-03 | "100% REGO" in the tariff header, meter row checks itself | 0 |
| D-04 | "100% Renewable", no REGO | review |
| D-07, D-10 | "Green Electricity", no share, no REGO | review |
| D-09, D-12 | "Solar Electricity", no export | review |
| D-11 | "Mixed renewable", no share | review |
| D-01, D-02, D-05, D-06, D-08 | no green claim | same as location-based (`grid_average_fallback`) |

D-03 is the only dev invoice that reaches 0, so the zero path is tested on one invoice only.

Changes needed in `tests/ground_truth_uk_electricity_dev.csv` before the code is measured against it:
- D-04: `market_based_rule` from `zero` to `review` and `kg_co2e_market_based` empty (it is 0 now).
- D-07, D-09, D-10, D-11, D-12: `market_based_rule` from `unknown` to `review`, so the key uses the same words as this document.
- `expected_outcome` stays `process` for all of them: market-based review does not stop the invoice.

**Test factors:** the dev set uses the 2025 grid factor (0.177 kgCO2e/kWh) for all invoices, including periods in 2024-12 and 2026. This is intended for the test run only. Real runs select the factor year from the invoice period, and the 0.177 value is checked against the official DESNZ spreadsheet first.

## The regex reader

**Principle: no layout-specific code.** The patterns describe how UK electricity bills write a value, not how one template looks. There is no "if layout L1" branch. A reader written per layout would do well on the dev set and on known_layouts, and badly on new_layouts.

**What it looks for (critical fields only):**

1. **Billing period:** the one date range on the invoice (`01 Jan 2025 – 31 Jan 2025`). Single dates are the invoice date and the due date. The label is not used, because it changes on every layout (`BILLING PERIOD`, `Period:`, `BILLING WINDOW`, `Billing Cycle:`, `CUSTOMER PERIOD`, `Billing period`) and is sometimes on a different line from the dates. No range, or two different ranges: review.
2. **Energy type:** electricity when the invoice has an electricity marker and no gas marker.
   - Electricity markers: the word "electric" or "electricity", "MPAN", or the 13-digit MPAN core (`12 3456 7890 123`), which may wrap onto the next line.
   - Gas markers: "gas", "m3", "MPRN", "calorific", "cubic".
   - Both or neither: review. "kWh" alone is not a marker, because UK gas is billed in kWh too. The word "electricity" does not appear at all on L1 to L4.
3. **Consumption**, found in two ways:
   - **Priced lines:** a line with a quantity, a rate in pence and an amount in pounds, where quantity x rate = amount to the penny (`460 26.50p £121.90`, `1,450 kWh 28.40 p/kWh £411.80`). Lines about standing charges, capacity, days (`31 days`, `p/day`), CCL or the Climate Change Levy are skipped. A positive line is import and the import lines are added (rule 5). A negative line is export and goes to `export_kwh` (rule 6). These values check themselves.
   - **Labelled consumption:** a consumption word (`consumption`, `usage`, `units used`, `energy used`) followed by a number and kWh (`Consumption for period 263.1 kWh`). This value does not check itself: it needs the checks of rule 2 or the agreement of the LLM.

   If both ways give a value and the values differ: review. A number labelled as a previous or current reading, or in a PREV or CURR column, is never consumption (rule 3).
4. **Unit:** kWh. MWh only when the unit is printed next to the number, and it is converted x 1,000. Any other unit: review.

**Prototype on the dev set (13 Nov 2026, not committed):** import kWh correct on 12 of 12, export 200 kept apart on D-06, energy type and period found on all 12. L1 to L4 (6 invoices) by priced lines that check themselves; L5 (6 invoices) by label only, with `readings_mismatch`, so they go to review as the key expects.
This is not evidence: the patterns were written while looking at the dev set. The evidence is new_layouts.

**Mistakes the prototype made first, and the lesson:**
- "Day" was treated as "days", so the day-rate lines were skipped. A standing charge is recognised by `days`, `/day` or `per day`, never by `day` alone.
- The export line (-200 x -15p = -£30) failed the check because of the signs. The check compares sizes; the sign only says import or export.
- The MPAN core wrapped onto the next line on L1 and L4 and was not found.

**Formats added after the prototype** (tested with invented lines, never unseen invoices): `@` and `=` between the numbers (`1,234 kWh @ 30.10p = £371.43`), a rate in pounds (`£0.25 per kWh`, `£250.00/MWh`), MWh converted x 1,000 when the unit is printed, and the money check on a labelled value (consumption x unit rate + days x daily charge = the usage amount, days taken from the billing period). A MWh quantity with a rate per kWh is not used.
A labelled value is confirmed under rule 2 when at least one check runs and every check passes. When a unit rate is printed but no usage amount is found, the money check cannot run and the invoice goes to review (`amount_check_not_run`). When no check can run, the record says `label_only`.

**Formats not covered yet:** quantities split over two lines.

## Measurement plan (unseen set)

This plan is fixed before the code is written, so the result cannot shape the rules.

**1. Code freeze**
- The code is frozen at one commit, tagged `v2-freeze`, with every test green.
- After the unseen set is opened, the code is not changed for the official run. A bug found later is written down and fixed after the run, never before it.

**2. The unseen answer key** (written after the freeze, before the run)
- The author writes the key by hand, opening each unseen PDF. No AI reads the unseen set.
- It has the same columns as the dev key.
- `expected_outcome` follows rules 1 to 8 applied by hand, not by running the code. An invoice whose readings or money contradict its consumption is `review`, exactly as on the dev set. This also covers the 14 known_layouts invoices on the L5 template. `either` is allowed only with a written reason.
- The same consistency tests as on the dev key are run on the unseen key: the numbers must appear in the text, and the emissions must follow the factor and the market-based rule.
- The key is committed before the run.

**3. Groups**

| Group | Invoices | Layouts | What it shows |
|---|---|---|---|
| known_layouts | 17 | 3 (14 on the L5 template) | new numbers on layouts the code was built on |
| new_layouts | 18 | 4 (15 on one template) | layouts the code has never seen |

Because one template dominates each group, results are reported **per invoice and per layout**. Otherwise 15 invoices from one template would hide the other three layouts.

**4. What is counted** (per group)
- **Silent critical error** (the main metric): the invoice is processed and its kWh, unit, energy type or period differs from the key. A market-based 0 where the key says `review` or `same` is also a silent error.
- Processed and correct.
- Review where the key says review (needed).
- Review where the key says process (unneeded).
- Crashes.
- The `llm_disagreed` count (rule 8), and how many of those the regex got right.
- The `confirmed_by_agreement_only` count, and how many of those are right. A silent error is most likely here.
- The location-based total of the processed invoices against the key.

**5. Predictions** (`docs/v2-predictions.md`, committed after the key and before the run)
- Per group: processed invoices, silent errors, unneeded reviews and `llm_disagreed`.
- Per layout: a one-line expectation and its reason. The L5-template invoices are expected to go to review if they carry the same contradictions as on the dev set.

**6. Success criteria** (fixed now)
- **Pass:** 0 silent critical errors in both groups. This is the only pass criterion.
- Any silent error means v2 missed its main goal. It is reported as such. It is not fixed and re-run on the same set.
- Automation (how many invoices are processed) has no target, because the L5 invoices go to review by rule and a target would be misleading. It is reported against the prediction.

**7. One official run**
- One command. The output is saved in `docs/v2-official-run-output.txt` and the results are written in `docs/v2-results.md`.
- After the run the unseen set is "burned": any new claim needs a new unseen set.

## Review reasons and flags

Every reason and flag the v2 code can write. A reason stops the invoice: it goes to review and gets no emissions. A flag is recorded and does not stop it.

**Reasons that stop the invoice:**

| Reason | Meaning | What a human checks |
|---|---|---|
| `period_not_found`, `period_ambiguous`, `period_invalid` | no date range, two different ranges, or an end before the start | the billing period |
| `period_conflict A vs B` | the LLM read another period | which period is right |
| `period_crosses_year` | the period spans two years; there is no pro-rata rule yet | the kWh to put in each year |
| `gas_marker_found`, `energy_type_unknown` | gas words on the invoice, or no electricity marker | whether it is an electricity invoice |
| `energy_type_conflict X vs electricity` | the LLM read another energy type | the energy type |
| `consumption_not_found` | no priced line and no labelled consumption | the kWh |
| `readings_mismatch X vs Y` | CURR - PREV is not the consumption | the readings, a multiplier, a meter exchange |
| `amount_mismatch X vs Y` | consumption x rate (+ days x daily charge) is not the amount shown | the kWh and the rate |
| `amount_check_not_run` | a unit rate is printed but no usage amount was found | the amount line |
| `net_mismatch X vs Y` | the lines and the other charges do not add up to the net | a missing or doubled line |
| `quantity_is_a_reading X` | the consumption equals a meter reading | the USED value |
| `consumption_conflict X vs Y` | the priced lines and a labelled value differ | which value is the consumption |
| `line_sign_unclear X` | a priced line has mixed signs | import or export |
| `label_ambiguous X vs Y` | several different labelled values | which value is the consumption |
| `label_only` or `net_not_found`, with `llm_missing` or `llm_disagreed X vs Y` | no check could run and the two readers did not agree | the kWh |
| `llm_only X` | only the LLM found a value | the kWh |
| `two_values_check_out X vs Y` | two different values both fit the arithmetic | which value is the consumption |
| `possible_duplicate FILE` | same period and kWh as an earlier invoice in the batch | whether it is a copy |
| `crash ERROR` | the PDF could not be read or the code failed | the file |

**Market-based review** (the invoice is processed, the market-based value stays empty, the evidence goes to the review queue): `green_claim_without_rego`, `rego_without_scope`, `rego_partial`. The human checks the REGO evidence.

**Flags (recorded, never stop the invoice):**
- `llm_disagreed X vs Y`: the arithmetic proved the regex value and the LLM read another number (rule 8). The same text is a reason when no check could run.
- `confirmed_by_agreement_only`: no check could run and both readers read the same number. This is weaker evidence than the arithmetic, so it is counted apart in every measurement.
- `llm_unavailable`: the LLM did not answer; only the arithmetic could confirm values.
- `supplier_claim_ignored`: the supplier's own emission claim (rule 7).
- `onsite_generation_not_on_invoice`: the invoice exports energy; solar used on site is not on it (rule 6).
- `factor_year_differs A vs B`: the period is in another year than the factor.

**Described above but not built in v2:** `vat_mismatch`, `total_conflict`, `total_unresolved` (level 3 information, rule 4 and the VAT note) and the price plausibility check (covered by the line and net checks). They do not affect the critical fields and are not counted in the measurement. The dev key still lists them in `twist` as notes.

## Decided for v2, and left for later

| Point | In v2 | Left for later |
|---|---|---|
| Invoice periods that cross a year boundary | review (`period_crosses_year`) | split the kWh by days between the years |
| UK residual mix factor | not used; brown tariffs fall back to the grid average (`market_basis = grid_average_fallback`) | add a residual mix factor with its source and year |
| All reasons for review | listed in "Review reasons and flags" | - |
| Both readers agreeing on a wrong number | rules 2 and 3 were built together with the regex reader; a value confirmed only by agreement is flagged `confirmed_by_agreement_only` and counted apart | a further check for invoices that print no rate and no readings |
| A gap below 1 kWh between the readings and the consumption (D-12: 164 vs 164.8) | exact match; D-12 goes to review | a tolerance, only with a source for smart meter rounding |
| VAT, two totals, price plausibility | not built (see above) | level 3 flags |
