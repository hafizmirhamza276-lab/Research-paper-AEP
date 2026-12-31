# Coder A, summary (SEALED)

**Stop here if you have not finished your own sheet.**

Coder A is an AI model (Claude). Codes, links, dates and quotes: `coder-a-codes.csv`. Pages opened: `fetch-log.csv`.

## Class per endpoint

| id | provider | strict | lenient | key |
|---|---|---|---|---|
| E01 | Big Red Cloud | POSITIVE_ONLY_READBACK | AUTHORITATIVE_READBACK | SILENT |
| E02 | PocketSmith | POSITIVE_ONLY_READBACK | AUTHORITATIVE_READBACK | SILENT |
| E03 | Taxamo | CANNOT_CODE | CANNOT_CODE | CANNOT_CODE |
| E04 | Sinao | POSITIVE_ONLY_READBACK | AUTHORITATIVE_READBACK | SILENT |
| E05 | Apacta | FITS_NONE | NEGATIVE_ONLY_READBACK | SILENT |
| E06 | Royal Mail Click & Drop | POSITIVE_ONLY_READBACK | AUTHORITATIVE_READBACK | SILENT |
| E07 | Qualpay | NO_READBACK | NO_READBACK | SILENT |
| E08 | Codat (Sync for Commerce) | FITS_NONE | NEGATIVE_ONLY_READBACK | OPTIONAL |
| E09 | X (Twitter) | FITS_NONE | NEGATIVE_ONLY_READBACK | SILENT |
| E10 | SIGNL4 | NO_READBACK | NO_READBACK | SILENT |
| E11 | WinSMS | CANNOT_CODE | CANNOT_CODE | CANNOT_CODE |
| E12 | ClickSend | FITS_NONE | NEGATIVE_ONLY_READBACK | SILENT |
| E13 | Open Build Service (openSUSE) | POSITIVE_ONLY_READBACK | AUTHORITATIVE_READBACK | SILENT |
| E14 | Runscope (BlazeMeter API Monitoring) | CANNOT_CODE | CANNOT_CODE | CANNOT_CODE |
| E15 | OpenAPI Generator Online | NO_READBACK | NO_READBACK | SILENT |
| E16 | Api2Pdf | FITS_NONE | FITS_NONE | SILENT |
| E17 | Handwrytten | POSITIVE_ONLY_READBACK | AUTHORITATIVE_READBACK | SILENT |
| E18 | Getty Images | POSITIVE_ONLY_READBACK | AUTHORITATIVE_READBACK | SILENT |
| E19 | Stream Chat | NO_READBACK | NO_READBACK | SILENT |
| E20 | OSF (Open Science Framework) | POSITIVE_ONLY_READBACK | AUTHORITATIVE_READBACK | SILENT |

**strict:** POSITIVE_ONLY_READBACK 8, FITS_NONE 5, NO_READBACK 4, CANNOT_CODE 3

**lenient:** AUTHORITATIVE_READBACK 8, NEGATIVE_ONLY_READBACK 4, NO_READBACK 4, CANNOT_CODE 3, FITS_NONE 1

## Codes per question

| question | counts |
|---|---|
| key | SILENT 16, CANNOT_CODE 3, OPTIONAL 1 |
| key_retention | NA 16, CANNOT_CODE 3, BOUNDED 1 |
| reference | UNSTATED 9, SILENT 8, CANNOT_CODE 3 |
| reference_search | NA 8, LIST_ONLY 6, CANNOT_CODE 3, YES 2, SILENT 1 |
| prove_applied | YES 8, SILENT 5, MATCH_ONLY 4, CANNOT_CODE 3 |
| prove_not_applied | IF_FRESH 12, SILENT 5, CANNOT_CODE 3 |
| visibility_delay | SILENT 17, CANNOT_CODE 3 |
| aggregate | SILENT 9, CAN_FALL 6, CANNOT_CODE 3, UNSTATED 2 |
| timeout_advice | SILENT 13, CANNOT_CODE 3, RETRY 2, RETRY_WITH_KEY 1, CONTACT 1 |

## Cells where coder A hesitated

| cell | doubt |
|---|---|
| E01 aggregate | `Count` has no description. It could be the page or the total |
| E04 reference_search | `search` and `filters` may cover `metadata`. The page does not say |
| E12 reference | An email address is chosen by the caller but cannot be fresh for one call |
| E13 aggregate | `count` in a directory listing has no description |
| E16 reference | A file name is sent, but nothing says it is stored |
| E16 aggregate | The balance page does not say that this call uses credit |
| E18 reference | `download_notes` is meant for some customers only |
| E19 timeout_advice | The advice is for status 500. A missing reply is not mentioned |
| E20 timeout_advice | "Report it" applies to 5xx errors that are consistent |

These should lead to clearer codebook rules if the study goes on.
