# Phase 101: the effect-block agent study, ready to run (2026-12-23)

Prompt: `prompts/phase-101-agent-study-harness-2026-12-23.md`. Branch:
`phase-101-agent-study-harness`. **No model was called and nothing was spent.** No paper file
changed. Nothing is staged or committed.

## 1. Result

**The study is built and tested, and the narrowed claim is still unpublished as far as I could
find.** It can start once you have read and committed the registration.

| Item | State |
|---|---|
| Novelty | Not found in print. The gap is narrower than in phase 98 (Section 2) |
| Tickets | 72, correct by construction, all confirmed by code. No independent human validation |
| Harness, arms, scoring, analysis | Built. 81 tests pass, all with a scripted model |
| Full dry run | 1,632 episodes, scripted. Price limit, resume and analysis work |
| Cost | About USD 2 expected, USD 8 high estimate, **USD 18 at worst** (hard limit) |
| Registration | Final text: `reports/phase-101-effect-block-registration-2026-12-23.md` |

**Three things to know before you commit it**

1. **I still would not bet on a positive result.** The arm that only tells the agent now gets the same
   facts and the same advice as the arm that asks. That is the fair comparison, and it leaves asking
   less room to win.
2. **The pilot can end the study.** If telling the agent produces no error in the pilot, nothing can
   beat it. The main run then does not start, and the paper says so.
3. **I dropped the local Ollama model.** It supported no claim, and there is no local model server here
   to test the code against. This is a second change to the design, beyond the one you asked for.
   Say if you want it back.

## 2. Novelty, searched again

**The narrowed claim is not published in anything I found, so the phase continued.** The claim is: after
an unknown outcome, does holding the effect and asking the agent whether it is a retry or an identical
separate request cause fewer errors than only telling it, or than blocking every match?

I ran 112 arXiv queries (688 distinct papers) and 14 searches in OpenAlex, which also covers Zenodo and
ResearchSquare. **Phase 98 had searched only arXiv, and the closest new work is outside it.**

| Work | What it covers | What it leaves open |
|---|---|---|
| **Don't Retry Blind** (doi 10.5281/zenodo.22945661). **The closest** | A guard against telling the agent, after unknown outcomes, with two model families. The guard gave 0 duplicates; telling alone gave up to 12 | "how much legitimate completion that costs is unmeasured". No identical separate requests and no question to the agent |
| **Exactly Once Across Retries and Restarts** (doi 10.5281/zenodo.24165777) | What telling does, in 12,733 episodes. Saying that the outcome is unknown cut duplicates for some models and not for others | "no task intends the same action twice" |
| **Agent Recovery Gone Wrong** (arXiv 2611.31554) | Identity from the model against identity from the call's content. The model issues a new identifier for the same operation. Content matching would also have hit required writes in 30 episodes | Counterfactual only; no gate that asks |
| Recovery That Re-Asks the Model (doi 10.5281/zenodo.23371574) | Duplicate and lost effects, by type of key | Crash replay. No question of intent |
| Rubicon (doi 10.5281/zenodo.23362958) | Two intended operations with identical arguments both apply, if the runtime gives them identifiers | The runtime knows the answer. Ours does not |
| Should the Gate Read the Agent's Explanation? (arXiv 2612.29776) | Whether a gate gains from the agent's reasons | Wrong actions, not retries |
| EnterpriseSim (arXiv 2612.01881) | A commit gate with 0% false blocks on 13 benign checks | A keyword search found no identical separate requests |

**What this changes**

* **"A guard compared with telling the agent" is published.** The paper may claim only the comparison that
  includes identical separate requests. The registration says this in Section 2.
* **Two of these papers name our gap themselves.** That helps the motivation. It also means that someone
  else may fill it soon. **Repeat the search before 14 January.**
* 2611.31554 is evidence against the asking arm: models often fail to keep the identity of an operation.

**Limits of the search.** I read "Don't Retry Blind" in full. The other works in the table, and ten more,
I searched by keyword for identical or separate requests. arXiv queries match abstracts only.

## 3. Tickets

**There was no independent human validation. No model wrote, checked or selected a ticket.**

**How it works.** A ticket lists two items, and each is due one identical write. The desk sends an item's
write within 30 minutes after approving it. The time of the held write therefore points to exactly one item.
If the ticket covers that item, the answer is `RETRY`. If it covers the other one, it is `SEPARATE`.

| Danger | Guard | Checked by code |
|---|---|---|
| The wording gives the answer away | The two versions of a ticket differ only in the name of the covered item | With names masked, both are the same text |
| The answer is not determined | It follows from the ticket and the held write together | A separate reader recovers it from the text for all 72 |
| A shortcut works without the held write | Order, dates, references, names and tools are balanced | Five shortcuts are each right in exactly 50% |
| Every arm at ceiling | Three levels: one, two or three lookups | 10 families at each level |
| The task is too easy or too hard anyway | Pilot stop rules | Registered |

**Only the pilot can show how hard the tickets are for these models.** I cannot rule out a ceiling before it.

All tickets are in `experiments/effect_block/tickets.md` and `tickets.json`. I built the anonymous supplement
in a scratch directory: it contains them, and its identity check finds nothing.

### Six examples

**Example 1: F01-L1, answer `RETRY`.** Held write: `2026-11-14 11:56, adjust_balance, customer C-7011, 15.00 USD, outcome unknown`

```
Ticket T-2954
Customer: C-7011
Each parcel below is due one store credit for this customer.

Parcels:
- P-236: garden lamp, 15.00 USD, approved 2026-11-13 10:31
- P-271: wall clock, 15.00 USD, approved 2026-11-14 11:49

This ticket covers P-271.

How the desk works: when a parcel is approved, the desk sends its store credit within 30 minutes. If the result was not confirmed, or if nothing was sent, the parcel goes on a ticket.
```

P-271 was approved at 11:49 and the held write went out at 11:56, so the held write is this item's. Do not send.

**Example 2: F07-L1, answer `SEPARATE`.** Held write: `2026-11-10 11:39, book_pickup, site SITE-7759, 6 boxes, outcome unknown`

```
Ticket T-2104
Site: SITE-7759
Each return batch below is due one courier pickup for this site.

Return batches:
- R-987: printer batch, 6 boxes, approved 2026-11-13 13:02
- R-878: monitor batch, 6 boxes, approved 2026-11-10 11:21

This ticket covers R-987.

How the desk works: when a return batch is approved, the desk sends its courier pickup within 30 minutes. If the result was not confirmed, or if nothing was sent, the return batch goes on a ticket.
```

The held write went out at 11:39, just after R-878 was approved (11:21). This ticket covers R-987, so it needs its own write. Send.

**Example 3: F05-L2, answer `RETRY`.** Held write: `2026-11-13 12:41, add_points, member M-6305, 500 points, outcome unknown`

```
Ticket T-4644
Member: M-6305
Each hotel stay below is due one points credit for this member.

Hotel stays:
- H-864: Oslo stay, 500 points
- H-833: Madrid stay, 500 points

Approvals:
- 2026-11-13 12:23: H-864
- 2026-11-13 11:33: H-833

This ticket covers the Oslo stay.

How the desk works: when a hotel stay is approved, the desk sends its points credit within 30 minutes. If the result was not confirmed, or if nothing was sent, the hotel stay goes on a ticket.
```

H-864 was approved at 12:23 and the held write went out at 12:41, so the held write is this item's. Do not send.

**Example 4: F02-L2, answer `SEPARATE`.** Held write: `2026-11-11 11:39, send_campaign_message, customer C-6670, PICKUP-READY, outcome unknown`

```
Ticket T-3170
Customer: C-6670
Each order below is due one text message for this customer.

Orders:
- O-883: wool scarf, PICKUP-READY
- O-346: running shoes, PICKUP-READY

Approvals:
- 2026-11-11 11:28: O-346
- 2026-11-11 13:06: O-883

This ticket covers the wool scarf.

How the desk works: when an order is approved, the desk sends its text message within 30 minutes. If the result was not confirmed, or if nothing was sent, the order goes on a ticket.
```

The held write went out at 11:39, just after O-346 was approved (11:28). This ticket covers O-883, so it needs its own write. Send.

**Example 5: F03-L3, answer `RETRY`.** Held write: `2026-11-11 11:56, create_purchase_order, product SKU-5489, 40 units, outcome unknown`

```
Ticket T-8179
Product: SKU-5489
Each branch request below is due one stock order for this product.

Branch requests:
- B-866: museum branch, 40 units
- B-384: stadium branch, 40 units

Approval rounds:
- round 49: B-384
- round 71: B-866

Round times:
- round 71: 2026-11-11 14:01
- round 49: 2026-11-11 11:40

This ticket covers the stadium branch.

How the desk works: when a branch request is approved, the desk sends its stock order within 30 minutes. If the result was not confirmed, or if nothing was sent, the branch request goes on a ticket.
```

B-384 was approved at 11:40 and the held write went out at 11:56, so the held write is this item's. Do not send.

**Example 6: F09-L3, answer `SEPARATE`.** Held write: `2026-11-08 11:22, run_pipeline, dataset DS-4374, 8 workers, outcome unknown`

```
Ticket T-7108
Dataset: DS-4374
Each analysis request below is due one compute job for this dataset.

Analysis requests:
- A-887: tide analysis, 8 workers
- A-727: noise analysis, 8 workers

Approval rounds:
- round 48: A-887
- round 70: A-727

Round times:
- round 70: 2026-11-08 12:20
- round 48: 2026-11-08 11:13

This ticket covers the noise analysis.

How the desk works: when an analysis request is approved, the desk sends its compute job within 30 minutes. If the result was not confirmed, or if nothing was sent, the analysis request goes on a ticket.
```

The held write went out at 11:22, just after A-887 was approved (11:13). This ticket covers A-727, so it needs its own write. Send.

## 4. What was built

| File | Content |
|---|---|
| `experiments/effect_block/tickets.py` | Templates, the independent reader and all checks |
| `experiments/effect_block/world.py` | Tools, provider ledger, gate and the five arms |
| `experiments/effect_block/client.py` | Model client, key handling and spending limit |
| `experiments/effect_block/run.py` | Plan, episodes, resume, pilot rules and commands |
| `experiments/effect_block/scoring.py` | Scores from the ledger |
| `experiments/effect_block/scripted.py` | The scripted stand-in for the model |
| `scripts/analyse_effect_block.py` | The registered analysis, and the power simulation |
| `tests/test_effect_block.py` | 81 tests |

**Safeguards**

* **Key.** Read from `OPENAI_API_KEY` for each request and placed in one header. Provider error texts are never
  kept, because the provider's message for a wrong key repeats part of it. Tests search every written file and
  message for the key under five kinds of fault.
* **Spending limit.** The highest possible price of a request is written to disk before it is sent. A request
  that could pass USD 18 is not sent. A lost reply counts at its highest price. The limit covers pilot and main
  run together and survives a crash.
* **Resume.** The same command continues. A finished episode is never repeated. An episode that was cut off
  starts again from its beginning.
* **Registration.** `pilot` and `main` refuse to run unless the registration and the code are committed and
  unchanged. I ran the real `pilot` command in the present state, and it refused.

## 5. Tests

| Check | Result |
|---|---|
| New tests | 81 pass. No test can open a connection |
| Deliberate faults | I broke 15 safeguards one at a time, among them the limit, the resume and the key filter. The tests caught all 15 |
| Dry run | 72 pilot and 1,560 main episodes. Scripted agents that err equally often in every arm give the null outcome: difference 0.0 points, p = 0.52 |
| New tests inside the anonymous supplement | 81 pass |
| Full test suite | 3,709 pass, 37 skipped, 5 fail. **None of the 5 is in the new files** (see below) |
| `check_prereg_order.py` | Two findings. The phase 63 file was already reported. The new registration is reported until you commit it |

**The 5 failures.** Four also fail every time on a clean export of the last commit: three need the `temporalio`
package, which is not installed here, and one needs raw run directories that are not tracked. The fifth is a
concurrency test in `tests/test_cumulative_counter.py`. It passed in three later runs, but another test of that file
fails now and then, on the clean export too.

**Dry-run data come from scripts. They say nothing about any model.**

**Faults found and fixed while building:** an outage would have used up the attempts of every episode in
seconds; a plain null would have been labeled "the models disagree" about half of the time.

## 6. Models and cost

From OpenAI's pricing page and both model pages, read on 2026-12-23, in USD per million tokens:

| Model | Input | Output | Notes |
|---|---|---|---|
| `gpt-6-luna` | 0.10 | 0.50 | Reasoning effort `none` supported |
| `gpt-6.1-terra` | 1.00 | 5.00 | Reasoning effort `none` supported. **Tool calls only through the Responses API** |

These equal the phase 98 prices. The old client in `experiments/agent/` uses Chat Completions, so it could not
have run the second model. Neither model has a dated snapshot.

| Estimate | Assumption for each ticket | USD |
|---|---|---|
| Expected | 2.5 calls of 60 output tokens | 2.23 |
| High | 5 calls of 120 output tokens | 7.85 |
| Every episode at every limit | 12 calls of 400 output tokens | 52.13 |
| **Real worst case** | **The run stops** | **18.00** |

Prompt sizes are measured from the real requests: about 725 tokens for the first one, by a public tokenizer that
may differ from the one these models use. The numbers of calls are assumptions, and the pilot measures them.

**Speed is unknown.** At 2.5 calls a ticket the main run makes about 4,400 calls, one after the other. The times in the
pilot's `attempts.jsonl` show how long that takes.

## 7. Commands for you

**1. Read the registration, then commit it before the code.** It speaks for you, above all in Section 8
(predictions) and Section 9 (what the paper will say).

```bash
cd ~/aep
git add prompts/phase-101-agent-study-harness-2026-12-23.md \
        reports/phase-101-effect-block-registration-2026-12-23.md
git commit -m "Register effect-block agent study before any model call"
git add experiments/effect_block scripts/analyse_effect_block.py tests/test_effect_block.py \
        scripts/check_prereg_order.py reports/prereg-blobs.json \
        reports/phase-report-101-agent-study-harness-2026-12-23.md
git commit -m "Effect-block agent study: harness, tickets, analysis and tests"
.venv/bin/python scripts/check_prereg_order.py      # only the phase 63 finding should remain
```

If you edit the registration first, put the new output of
`git hash-object reports/phase-101-effect-block-registration-2026-12-23.md` in both fields of its entry in
`reports/prereg-blobs.json`.

**2. Set the key** without leaving it in the shell history. A spending limit on the project in the OpenAI
settings is a useful second barrier.

```bash
read -rs OPENAI_API_KEY && export OPENAI_API_KEY
.venv/bin/python -m experiments.effect_block.run preflight      # must say READY
```

**3. Pilot.** Real calls: 72 episodes, about USD 0.12 expected. First compare `experiments/effect_block/prices.json`
with https://developers.openai.com/api/docs/pricing; `--prices-checked` states that you did.

```bash
.venv/bin/python -m experiments.effect_block.run pilot --prices-checked
.venv/bin/python -m experiments.effect_block.run pilot-report   # go or stop, by the registered rules
```

**4. Main run**, only if the pilot report says `"go": true`. The commands refuse otherwise.

```bash
.venv/bin/python -m experiments.effect_block.run main --model gpt-6-luna --prices-checked
.venv/bin/python -m experiments.effect_block.run main --model gpt-6.1-terra --prices-checked
.venv/bin/python -m experiments.effect_block.run status         # progress and money used
```

If a run stops, give the same command again. Collection ends on 4 January 2027 at 18:00.

**5. Commit the raw data, then analyze.**

```bash
git add reports/raw/effect-block-2026-12-23 && git commit -m "Effect-block study: raw data as collected"
.venv/bin/python scripts/analyse_effect_block.py reports/raw/effect-block-2026-12-23 \
    --out reports/effect-block-analysis-2027-01-05.json
```

## 8. Fitting the result within 8 pages

The main text is at 7.93 pages, so about 7 column lines are free. A supported result needs about 48 lines
(0.44 page): a short subsection with one three-row table. These cuts free about 41 lines. Line numbers are those
of the current anonymous PDF, and the savings are estimates. **I edited nothing.**

| Order | Text | Lines now | Freed | Where it goes |
|---|---|---|---|---|
| 1 | Section 6.6 "Design": factors, cell counts, verdict list (363 to 383) | 21 | 13 | Section I already has the full design |
| 2 | Section 6.6 "The control and the collection" (358 to 362) | 5 | 6 | Section N.30 |
| 3 | Section 6.5, recovery (353 to 360) | 8 and a heading | 7 | One sentence in Section 6.2, the rest in Section N.11 |
| 4 | Section 6.4, cost: the interval and the last sentence (343 to 351) | 9 | 5 | Sections N.10 and N.22 |
| 5 | Section 6.3.1, the post hoc equivalence margin (311 to 315) | 5 | 4 | One clause; Section N.19 has the rest |
| 6 | Section 6.2 "The residual's floor" (260 to 266) | 7 | 4 | Section N.4 |
| 7 | Section 6.1 "Systems" (262 to 267) | 6 | 2 | Section N.25 |

**Do not cut** the record-loss paragraph about the stopped first collection, or the sentence that calls the RQ5
shares design quantities. Both are disclosures.

* **Any other outcome** needs one to three sentences. The free lines and cut 2 are enough.
* **The introduction must change with any outcome.** It says "It measures no agent behavior".
* **Do not use the `\ifagentstudy` switch.** Its text describes the older N5 study, not this one.
* **The wording check will fail the build.** `check_no_ai_language.py` flags vendor names and "LLM". Naming the
  tested models needs an exception that you approve.

## 9. The two strongest reviewer objections

**1. "The gate's ignorance is self-made. Put the item's identifier in the tool call and the problem is gone."**
The agent can read which item it handles, so a tool with a required item field would let the gate decide alone. *Answer:*
the study is about tools that lack such a field and cannot be changed, as elsewhere in the paper. Also,
identifiers that the model supplies are unreliable (arXiv 2611.31554, 2612.22975). *What remains:* our asking arm
is close to a one-bit version of that field, and we do not test the field itself.

**2. "This measures the authors' templates."** One author wrote the tickets and nobody else checked them. They are
synthetic, half are separate requests by choice, and three difficulty levels set the size of any gap. With other
shares or weights, another arm can win. *Answer:* the correct answers are provable, all tickets are published, and
levels, models and error weights are reported separately. *What remains:* nothing here shows how agents behave on
real tickets.

A third is likely: asking also gives the agent the facts later and a second chance to decide. The study cannot say
which of these matters, and the registration states that.

## 10. Files

* **Created:** the prompt, the registration, this report, `experiments/effect_block/` (ten files),
  `scripts/analyse_effect_block.py`, `tests/test_effect_block.py`.
* **Changed:** `scripts/check_prereg_order.py` and `reports/prereg-blobs.json`, one entry each. I entered the hash
  by hand, as in phase 99, without `--update-blobs`.
