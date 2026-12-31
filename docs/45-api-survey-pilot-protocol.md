# 45: API documentation survey, pilot protocol (phase 116)

**Question.** When the reply to a write call is lost, what does the public documentation of a real API
let the caller prove afterwards?

**Order of work.** This file was written before any API in the frame was looked at. Only category names
and counts had been printed. Its SHA-256 was recorded in `reports/api-survey-pilot/freeze.txt` before the
draw. Later changes, if any, go in Section 7 and nowhere else.

**What the coder already knew.** The coder is an AI model (Claude) that has seen the documentation of
many popular APIs in training. The paper already cites the Stripe and Adyen key contracts. Neither is
excluded from the frame. Codes must rest on a page opened in this phase, never on memory.

---

## 1. Frame

The [APIs.guru OpenAPI directory](https://apis.guru), file `https://api.apis.guru/v2/list.json`,
fetched 2026-12-31, SHA-256 `dfac835d2d1f13dfdb82723d72be1acf567df53c1b710bf6d68e28b795696e66`,
upstream commit `f04b8d0bcd39c52e1cf3ad7a5fe744709832ae49` (2026-04-20). It has 2,529 entries from 677
providers.

It was chosen because it is public, can be pinned to a commit, has category labels, and gives a machine
readable list of endpoints. That lets a rule choose the endpoint.

**What the frame cannot represent**

- APIs without an OpenAPI file: GraphQL, SOAP, gRPC, SDK-only, and most MCP tools.
- Partner, bank and enterprise APIs whose documentation needs a login.
- Popularity or traffic. A small service counts as much as a large one.
- Large providers. One API per provider is drawn, so a cloud vendor with hundreds of APIs counts once.
- Recent change. The directory is volunteer-maintained, and entries can be years old.
- APIs documented only in other languages (criterion E4).
- What APIs *do*. This measures what documentation *says*.

A share computed from this sample is a share of the sample. The strata have equal size by design, so
even a larger study needs weights before it can speak for the frame.

## 2. Draw

**Seed:** `aep-phase-116-2026-12-31`. **Rank** of an item is the SHA-256 of `seed|item`, smallest first.

| Stratum | Directory categories |
|---|---|
| S1 money | payment, financial |
| S2 business | ecommerce, customer_relation, marketing, enterprise, project_management, time_management, support, forms |
| S3 communication | messaging, email, telecom, social, collaboration |
| S4 infrastructure | cloud, hosting, developer_tools, security, iot, storage, backend, monitoring, tools |
| S5 other | every other category, and entries with none |

An entry with several categories goes to the first stratum in the table that matches. Four endpoints per
stratum, 20 in total.

1. In each stratum, rank the providers. Take them in order. A provider already used is skipped.
2. Within a provider, rank its APIs in that stratum. Take the first that passes the machine criteria.
3. Within that API, rank the eligible operations (`METHOD path`). Take the first.

**Machine criteria (script)**

- M1. The entry is not marked as an unofficial specification.
- M2. The operation is `POST` and not marked deprecated.
- M3. No word of the operation's path or operation id is on the exclusion list in
  `scripts/api_survey_sample.py`. The list removes reads (search, validate, preview), session calls
  (login, token), batches, and calls that set, change or delete an existing thing.

**Manual criteria (checked before coding, every rejection logged with its reason)**

- E1. The provider still runs the service. Rejected if the domain no longer resolves or the provider
  says it has ended.
- E2. The provider's current documentation still has the operation, and it creates something or causes an
  action at the provider. If not, take the next operation of the same API, at most five, then the next
  provider.
- E3. It is a hosted service. Self-hosted software, local devices and sample APIs are rejected.
- E4. The documentation is in English.

**A page that cannot be opened is not a reason to replace an endpoint.** If the service exists but its
documentation needs a login, blocks automated readers, or shows nothing without a browser, the endpoint
stays in the sample and is coded `CANNOT_CODE`. Replacing it would hide the answer to one of the pilot's
questions.

## 3. Evidence rules

- Only pages published by the provider count, including a specification file on the provider's own site or
  repository. The directory's copy is used to choose the endpoint. It is not evidence.
- Pages to look at for each endpoint: its reference page, the matching list or get operation, and any
  provider page on idempotency, errors, retries, timeouts, consistency and pagination that is linked from
  the documentation or its index. Then stop.
- `robots.txt` is read first and obeyed. One request at a time, with a pause. No login, no key, no call to
  the API itself.
- Every code has a URL, the date opened and a quote of at most 25 words.
- For `SILENT` there is nothing to quote. The quote column then holds the closest passage found, and
  `pages_checked` lists where the coder looked.

## 4. Codebook

The caller sent the call and got no reply. The caller knows only what it had **before** the call: the
request, and any value it chose. An identifier that exists only in the lost reply does not count.

**`SILENT` and `NO` are different.** `NO` needs a sentence or a documented rule that says no. `SILENT`
means the pages were opened and say nothing. `CANNOT_CODE` means the pages could not be read.

All examples below are invented.

### V1 `key`: does this call accept an idempotency key?

| Code | Meaning | Example |
|---|---|---|
| `REQUIRED` | The call is refused without one | "Requests without `Request-Id` are rejected." |
| `OPTIONAL` | Accepted, and a repeat with the same key has no second effect | "Send `Idempotency-Key` to retry safely." |
| `NO` | The documentation says repeats create duplicates or keys are not supported here | "Calling this twice creates two orders." |
| `SILENT` | Nothing found | |

A key documented for other calls but not clearly for this one is `SILENT`, with a note.

### V2 `key_retention`: how long is the key remembered?

`BOUNDED` (a time is given; write it in the note), `UNBOUNDED` ("keys never expire"), `SILENT`, or `NA`
when V1 is not `REQUIRED` or `OPTIONAL`.

### V3 `reference`: can the caller attach its own value, stored with the result?

| Code | Meaning | Example |
|---|---|---|
| `UNIQUE` | The provider refuses a second one with the same value | "`order_ref` must be unique per merchant." |
| `NOT_UNIQUE` | Stored, and repeats are allowed | "`tag` can be used on several messages." |
| `UNSTATED` | Stored, uniqueness not mentioned | "`external_id`: your identifier." |
| `NO` | The documentation says there is none | |
| `SILENT` | No such field found | |

A name, address or path chosen by the caller counts if it can be fresh for this call. A free text field
that is stored and returned, such as a description, counts as `UNSTATED`.

### V4 `reference_search`: can a documented read find the result by that value?

`YES` (a filter, or a get by that value), `LIST_ONLY` (no filter, but a documented list returns the value,
so the caller can scan), `NO`, `SILENT`, or `NA` when V3 is `NO` or `SILENT`.

### V5 `prove_applied`: can a documented read prove that the call took effect?

| Code | Meaning | Example |
|---|---|---|
| `YES` | A read finds the result by a value the caller chose for this call (V4 is `YES` or `LIST_ONLY`) | Get order by `order_ref` |
| `MATCH_ONLY` | A read shows results that look like ours, but another call could have made them | List of payments with amount and time |
| `NO` | A read exists, but the documentation says it does not show this | "Drafts are not listed." |
| `SILENT` | No read that would show the result is documented | |

### V6 `prove_not_applied`: can a documented read prove that the call did not take effect?

| Code | Meaning | Example |
|---|---|---|
| `YES` | A read would show the result if it existed, **and** the documentation says when it is up to date | "New orders are visible immediately." |
| `IF_FRESH` | A read would show the result, but nothing says how soon | A list of orders, no word on delay |
| `NO` | The documentation says the read can miss a result, with no limit | "Results may be delayed." |
| `SILENT` | No read that would show the result is documented | |

### V7 `visibility_delay`: does the documentation say how soon a read shows the result?

`IMMEDIATE`, `BOUNDED` (a time is given), `UNBOUNDED` (a delay is admitted, with no limit), `SILENT`.

### V8 `aggregate`: is there a readable number that this call moves?

A balance, a total count, a quota used, a sequence number. `NEVER_FALLS` (documented as only rising),
`CAN_FALL` (others can lower it, such as a balance or a count of things that can be deleted), `UNSTATED`,
`SILENT`.

### V9 `timeout_advice`: what should the caller do after no reply, or after a 5xx reply?

`RETRY_WITH_KEY`, `RETRY`, `CHECK_FIRST`, `DO_NOT_RETRY`, `CONTACT`, `SILENT`. Advice about rate limits
(429) only is `SILENT`. If two apply, take the one for a missing reply.

## 5. From codes to the four AEP classes

A script does this, so two coders with the same codes get the same class. Rules are tried in order.

| # | Condition | Class |
|---|---|---|
| 0 | any of V5, V6, V8 is `CANNOT_CODE` | `CANNOT_CODE` |
| 1 | V5 `YES` and V6 proves absence | `AUTHORITATIVE_READBACK` |
| 2 | V5 `YES` | `POSITIVE_ONLY_READBACK` |
| 3 | V6 proves absence, or V8 is `NEVER_FALLS` and V7 is `IMMEDIATE` or `BOUNDED` | `NEGATIVE_ONLY_READBACK` |
| 4 | V5 is `SILENT` or `NO`, and V8 is `SILENT` | `NO_READBACK` |
| 5 | anything else | `FITS_NONE` |

"V6 proves absence" has two readings, and both are always reported:

- **strict:** V6 is `YES`. The documentation itself supports the claim.
- **lenient:** V6 is `YES` or `IF_FRESH`. The caller assumes that reads are fresh. In rule 3, V7 may then
  also be `SILENT`.

An idempotency key does not change the class. The classes describe what a read can show, and a key works
by sending again. It is reported beside the class.

## 6. Agreement and the GO rule

Fixed here, before any endpoint was coded and before the author's codes exist.

**Measures,** by `scripts/api_survey_agreement.py`: percent agreement, Cohen's kappa and Gwet's AC1 for
each variable, and for the strict and lenient class. AC1 is included because kappa is unstable when one
code, such as `SILENT`, dominates. 95% intervals come from resampling endpoints.

**GO** needs all of these:

| # | Condition |
|---|---|
| G1 | At least 16 of 20 endpoints can be coded by both coders |
| G2 | Strict class: agreement at least 80% and AC1 at least 0.60 |
| G3 | At least 7 of the 9 variables have agreement of at least 80% |
| G4 | The author's median time is at most 30 minutes per endpoint |
| G5 | In the author's codes, no single class holds more than 85% of coded endpoints under **both** readings |

**NO-GO** if fewer than 12 endpoints can be coded by both, or strict class agreement is below 60%, or G5
fails.

**Otherwise REVISE:** fix the codebook where the coders disagreed, draw 10 new endpoints with the next
ranks, code them blind again, and apply the same rule once. A second miss is NO-GO.

Disagreements are discussed only after the script has run. The first-round numbers are the ones reported.

## 7. Changes after the freeze

Sections 1 to 6 are unchanged since the freeze. All entries are from 2026-12-31. Entries 1 to 6 were
made during the draw and screening. Entry 7 was made before the author's codes existed.

1. **Source of the specification files.** The directory's web server refused the Python client (Cloudflare
   code 1010), and the script made about 2,500 refused requests before it ended. It should have stopped at
   the first. The files now come from the project's own GitHub archive at the commit pinned in Section 1.
   Fourteen that the archive lacks or that do not parse come from its `gh-pages` branch, commit
   `aa43d9ae7f9594c1d5413f2596f3ef83ea9f3809`. The script changed only in how it reads files. The rule, seed,
   categories and word list did not change.
2. **Moved operations.** An operation that is still documented under a new path counts as the same one. The
   selection log gives the new path.
3. **Calls that change an existing thing** are rejected under E2, in the sense of M3, when the word list
   missed them.
4. **M2 also applies to the current documentation.** One operation is deprecated there but not in the
   directory's copy.
5. **A page whose certificate cannot be verified** counts as one that cannot be opened.
6. **A read-only operation behind a blocked page** was rejected on the directory's text (Viator).
7. **Agreement** is computed on endpoints that both coders could code. G1 covers the others. For AC1, the
   number of categories is the codes of the variable plus `CANNOT_CODE`, and five for the class.
