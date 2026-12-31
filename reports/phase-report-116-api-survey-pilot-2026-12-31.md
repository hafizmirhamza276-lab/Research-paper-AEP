# Phase 116: pilot survey of real API documentation (2026-12-31)

**Status: ready for your blind coding. No GO or NO-GO yet.** The rule is fixed (Section 5) and needs your codes.

- I found no published answer to the question for real APIs, so I did not stop.
- 17 of 20 endpoints could be coded. The documentation of 3 could not be opened.
- **My coded results are not in this report.** They are in `reports/api-survey-pilot/sealed/`. Please do not
  open that folder before your sheet is done.

**What you need to do:** follow `reports/api-survey-pilot/INSTRUCTIONS.md` and fill in
`reports/api-survey-pilot/blind-sheet.csv`. Then run `python3 scripts/api_survey_agreement.py`.

---

## 1. Has this been answered already?

**No, as far as I found.** The three papers you named:

| Paper | What it measured | Real APIs? |
|---|---|---|
| [2609.15397](https://arxiv.org/abs/2609.15397), Trofimov and Novikov | Which of four standard hints (read-only, destructive, idempotent, open-world) are set on 98,291 tools from 4,838 reachable servers in the official MCP registry. It lists tools and calls none. It finds that no hint can express a key, a status lookup or visibility | MCP tools, hints only. It did not code keys, lookups or documentation |
| [2609.29095](https://arxiv.org/abs/2609.29095), Li (LIMBO) | How often agents duplicate a write, over 25,930 episodes, on **six simulated services** | No. It says its ratio of writes with keys (2 of 11) "flatters many real APIs", with no measurement |
| [2609.10962](https://arxiv.org/abs/2609.10962) | Whether 400 randomly drawn MCP servers start (48.8% do), and what 2,766 tools from the 195 running servers declare. 58.8% of the tools carry no hints | MCP tools, presence of hints only |

The closest other work:

| Work | Overlap |
|---|---|
| [Swamy 2026](https://doi.org/10.5281/zenodo.24165777) | **The nearest.** Collected 30 error texts from the documentation of 13 real providers and classed them by whether they say the outcome is unknown. Error wording only: no lookups, references or keys per endpoint |
| [2612.22975](https://arxiv.org/abs/2612.22975) | Compares record lookups with aggregates on a mock. How often real APIs offer only aggregates is something "we do not measure" |
| [IETF Idempotency-Key draft](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/) | Lists services that use such a key. A list of adopters, with no denominator |
| [2612.30153](https://arxiv.org/abs/2612.30153) | Reviews public statements about 24 payment and shopping agent workflows. The agents, not the APIs |
| [Neumann et al. 2018](https://doi.org/10.1109/tsc.2018.2847344) | Technical features of 500 public REST APIs. **I could read only the abstract.** Check the full text for idempotency before claiming novelty |

**Limits of the search.** arXiv abstracts and OpenAlex. Semantic Scholar and DBLP did not answer. A blog or an
industry survey could have been missed.

The paper's introduction describes APIs that accept no key and differ in what they can confirm afterwards, and
says "We have no data on how common they are". This study would supply data on what their documentation says.

## 2. What was done

| Step | Where |
|---|---|
| Sampling rule, codebook, class mapping, GO rule | `docs/45-api-survey-pilot-protocol.md` |
| Proof of order: hashes taken before the draw and after coding | `reports/api-survey-pilot/freeze.txt` |
| Draw script and ranked candidates | `scripts/api_survey_sample.py`, `reports/api-survey-pilot/candidates.csv` |
| Every kept and rejected candidate, with the reason | `reports/api-survey-pilot/selection-log.csv` |
| Your sheet and instructions | `reports/api-survey-pilot/blind-sheet.csv`, `INSTRUCTIONS.md` |
| Agreement and GO rule | `scripts/api_survey_agreement.py` |
| My codes, with link, date and quote, and a summary | `reports/api-survey-pilot/sealed/` |

**Sample.** The APIs.guru directory (2,529 entries, 677 providers), pinned to a commit. Five domains, four
endpoints each, one API per provider, one write call per API, all by a seeded hash. I screened 31 providers
to keep 20. Of the 11 rejected, 5 services are gone, 5 are self-hosted software or a sample API, and 1 had
only reads.

**The frame cannot represent** APIs without an OpenAPI file (GraphQL, SDK-only, most MCP tools), documentation
behind a login, popularity, or recent change. A cloud vendor with hundreds of APIs counts once.

**Changes after the freeze.** Seven, all in Section 7 of the protocol. The rule, seed and codebook did not
change. Two matter here:

- The directory's web server refused my script, and the script sent about 2,500 refused requests before it
  ended. That was a mistake: it should have stopped at the first refusal. I then used the project's own
  GitHub archive.
- Some calls needed judgement, for example whether "apply an action to a request" creates something. The
  selection log shows each one.

## 3. Is the documentation enough to code?

**Enough to use the codebook, yes.** For 17 endpoints all nine questions got a code from pages I opened.
Every quote was checked by script, word for word, against the saved page.

**Could not be coded: 3 of 20.** One site forbids automated readers, one refuses this network, and one has a
certificate that could not be verified. I did not work around any of them. You may be able to open them.

**Weak spots**

- I hesitated on 9 of 153 codes. They are listed in the sealed summary. Most come from fields that are named
  in the reference but not described.
- `SILENT` depends on where one looks. The protocol fixes which pages to read. Two coders can still miss
  different pages.
- If one code dominates a question, high agreement on it says little. The script therefore also prints kappa
  and AC1.

How often each code occurred is in the sealed summary, because it could influence you.

## 4. Effort for 100 endpoints

| Work | Pilot | For 100 |
|---|---|---|
| My coding, including screening and finding pages | 13 minutes for 20 (31 providers screened) | about 1 to 1.5 hours |
| Your coding | not known yet; the sheet records it | your median x 100. At the 30 minute limit that is 50 hours |
| Money | none spent on data or APIs | none |

**Your time decides the cost.** Coding 30 of the 100 yourself, drawn at random, would cut it by 70% and
still measure agreement.

With 100 endpoints, a share near 50% is known to about 10 points either way. With the 20 here it is about 22,
so **the pilot supports no claim about how common anything is.**

## 5. GO / NO-GO rule

Fixed before any endpoint was coded.

| # | GO needs all of these |
|---|---|
| G1 | At least 16 of 20 endpoints coded by both |
| G2 | Same strict AEP class in at least 80%, and AC1 at least 0.60 |
| G3 | At least 7 of 9 questions with at least 80% agreement |
| G4 | Your median time at most 30 minutes per endpoint |
| G5 | In your codes, no class holds more than 85% under both readings. Otherwise there is nothing to report |

**NO-GO:** fewer than 12 coded by both, or class agreement below 60%, or G5 fails.
**Otherwise REVISE:** fix the codebook, code 10 new endpoints blind, apply the rule once more.

"Strict" means that the documentation itself says when reads are up to date. "Lenient" means that the caller
assumes it. Both are always reported.

## 6. The strongest objection

> "You measured what a volunteer list of mostly small APIs forgets to write down. Silence in the documentation
> does not mean the API lacks the feature, and the APIs that agents really use are barely in your sample."

**Both parts are fair.**

- **Silence.** The claim must stay "what the documentation lets a caller prove". That is still useful: a caller
  cannot rely on a guarantee that nobody wrote down. We must never write "X% of APIs cannot".
- **Sample.** This is the real weakness. If the pilot is GO, I recommend a second frame of widely used APIs,
  fixed before looking, and reporting the two apart.

**A second objection:** one coder is an AI model that also wrote the codebook, and the other designed the four
classes. A third coder who has not read the paper would answer it.

## 7. Limits

- One pass by one coder. Pages were read on 2026-12-31 and can change. The fetch log keeps a hash of each page.
  The pages themselves are only in a temporary folder.
- No API was called, no account or credential was used, no paper text was changed, and no git write command
  was run.
