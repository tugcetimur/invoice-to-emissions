# v2 predictions

Written by the author on 3 December, after the unseen key was committed (b3fcfbb) and before the official run.

## Outcomes
- known_layouts: the code will match the key on 3 of 17 invoices.
- new_layouts: the code will match the key on 2 of 18 invoices.

## Silent errors
- I expect 0 silent errors.

## Where I may be wrong
- I do not expect silent errors, because the code checks the invoice against itself and also compares the regex reader with the LLM.
- Invoices with both import and export may cause errors. This is where I may be wrong.
