# How to fill in the sheet

**File:** `blind-sheet.csv`, 20 rows. **Please do not open the folder `sealed/` until you have run the script.**

**The question.** You sent the call. No reply came. You know only what you had before sending: the request,
and any value you chose yourself. What does the documentation let you prove?

**For each row**

1. Note the time. Open the two links. Read the page of the call, the page that lists or gets the result,
   and any page on errors, retries, idempotency or limits.
2. Put one code in each column, using the table below. Do not call the API or make an account.
3. Write the minutes you needed. Use `comment` for doubts.
4. If a page does not open, write `CANNOT_CODE` in all nine columns. Do not look for another way in.

**`SILENT` is not `NO`.** `SILENT`: you looked and found nothing. `NO`: the page says no.
Go by the page, even if you know how the API behaves.

| Column | Codes |
|---|---|
| `key` (idempotency key for this call) | `REQUIRED`, `OPTIONAL`, `NO`, `SILENT` |
| `key_retention` (how long it is remembered) | `BOUNDED`, `UNBOUNDED`, `SILENT`, `NA` if there is no key |
| `reference` (your own value, stored with the result; a free name or text counts) | `UNIQUE` second one refused, `NOT_UNIQUE` repeats allowed, `UNSTATED` stored but uniqueness not mentioned, `NO`, `SILENT` |
| `reference_search` (can you find the result by it) | `YES` filter or get, `LIST_ONLY` a list shows it, `NO`, `SILENT`, `NA` if there is no reference |
| `prove_applied` (can a read prove it happened) | `YES` found by your own value, `MATCH_ONLY` looks like ours but may be another call's, `NO`, `SILENT` no such read |
| `prove_not_applied` (can a read prove it did not) | `YES` and the page says when reads are up to date, `IF_FRESH` a read would show it but nothing on delay, `NO` page admits results can be missing, `SILENT` no such read |
| `visibility_delay` (how soon reads show it) | `IMMEDIATE`, `BOUNDED`, `UNBOUNDED`, `SILENT` |
| `aggregate` (a readable number this call moves: balance, total, quota) | `NEVER_FALLS`, `CAN_FALL`, `UNSTATED`, `SILENT` |
| `timeout_advice` (after no reply or a 5xx) | `RETRY_WITH_KEY`, `RETRY`, `CHECK_FIRST`, `DO_NOT_RETRY`, `CONTACT`, `SILENT` |

**An invented example.** "Create order" takes `order_ref`. The page says nothing about repeats. Orders can be
fetched by `order_ref`. Nothing is said about delay. Codes: `reference` = `UNSTATED`,
`reference_search` = `YES`, `prove_applied` = `YES`, `prove_not_applied` = `IF_FRESH`,
`visibility_delay` = `SILENT`.

More examples: `docs/45-api-survey-pilot-protocol.md`, Section 4.

**When you are done**, from the repository root:

```
python3 scripts/api_survey_agreement.py --check     # finds empty cells and typing errors
python3 scripts/api_survey_agreement.py             # agreement, differences, GO / REVISE / NO-GO
```

Do not change codes after the second command. The first result is the one we report.
