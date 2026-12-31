# cwyd-agent

A text-to-SQL agent for clinical data (synthetic EHR records and real TCGA cancer data) that checks its own work. It's the successor to
[Converse With Your Data](https://github.com/saishsw/Converse-With-Your-Data) (CWYD), and it measures how much more reliable it is.

A researcher asks a question in plain English. The agent explores the schema, looks up clinical definitions,
writes and tests SQL, fixes its own errors, and returns the answer, the SQL it ran, and the assumptions it made,
or declines when the data can't answer the question.

Data: [Synthea](https://synthea.mitre.org) synthetic patient records (Nov 2021 sample, 1,163 patients, 5 tables), and real
[TCGA-HNSC](https://portal.gdc.cancer.gov/projects/TCGA-HNSC) head and neck cancer data (528 patients, GDC open access).

## Results

**58 scored questions per dataset** (67 total: 35 answerable, 23 needing clinical definitions, 4 ambiguous,
5 unanswerable), one run per configuration. Execution accuracy, with definition-question accuracy in parentheses:

| Dataset, bot model | Baseline (one-shot) | Agent, no docs (ablation) | Full agent |
|---|---|---|---|
| Synthea, `gemini-3.5-flash-lite` | 79.3% (14/23) | 86.2% (17/23) | **98.3%** (23/23) |
| Synthea, `qwen3:8b` (local) | 46.6% (6/23) | 48.3% (3/23) | **66.7%** (17/23) |
| TCGA-HNSC, `qwen3:8b` (local) | 46.6% (0/23) | 37.9% (3/23) | **53.4%** (12/23) |

Correct declines (of 5 unanswerable): baseline 0 everywhere; full agent 4 (Gemini), 5 and 3 (local, Synthea and TCGA); no-docs agent 4 (Gemini).
Cost: the agent uses about 6 to 18 times the baseline's tokens. With the local model, the agents hit the 8-step limit
on 16 to 18 of 67 TCGA questions and returned no SQL for 13 to 15 answerable ones.

**Before and after (TCGA, local model):**
- "What is the median overall survival?" Baseline: `MEDIAN(days_to_death)` = 430 days, which ignores the 304 patients
  still alive. Correct (Kaplan-Meier, censoring-aware): 1,718 days, about 4 times longer.
- "What is the average survival time?" Baseline: `AVG(days_to_death)`. Agent with docs: used the Kaplan-Meier recipe.
- HPV questions: baseline 0/5, full agent 4/5 (it applied "missing HPV is not negative"; 403 of 528 patients have no usable HPV result).

**Earlier pilot (14 scored questions, Gemini)**
| | Baseline (CWYD-style one-shot) | Agent, no docs (ablation) | Full agent |
|---|---|---|---|
| Execution accuracy (14 scored questions) | **69.0%** (64.3–71.4, 3 runs) | **92.9%** (2 runs) | **100%** (2 runs) |
| Correct declines (unanswerable questions) | 0 / 9 | 4 / 6 | 3 / 4 |
| False declines (answerable questions refused) | 0 | 0 | 0 |
| Final SQL errors | 4 / 42 | 0 | 0 |
| Avg tokens per question | 393 | 6,425 | 7,029 (~18×) |
| Avg latency per question | 1.6 s | 4.5 s | 3.1 s |

Model: `gemini-3.5-flash-lite` (thinking=low)

**LLM judge** (`gemini-3.8-flash`, grades only stated assumptions and declines): on the pilot baseline it found
0 of 3 assumptions stated and agreed with the deterministic decline check 7 of 7. The agent's judge runs were cut short
by the free tier's 20 requests/day, and the local batch ran with the judge off (`CWYD_JUDGE_MODEL=none`), so the
headline numbers above use only deterministic checks.

## Key findings

Findings 1-8 come from the Gemini pilot; 9-11 from the 58-question runs.


1. **The baseline's failures are systematic, not random.** A7 (smoking status), A9 (BMI over 30, where
   `observations.VALUE` is text, so a text comparison like `'4' > '30'` is true), D2 (living diabetics over 65)
   and D4 (a SQL error with no retry) failed in 3 of 3 runs. D1 fell into the prediabetes trap in 1 of 3 runs:
   `LIKE '%diabetes%'` returns 364 patients instead of 73.
2. **Ablation: the loop fixes SQL mistakes, and the docs fix definition mistakes.** Without docs, the agent was
   perfect on all 9 general questions and missed only definition questions (D2 once, D5 once).
3. **The agent mostly prevents errors rather than repairing them.** It hit a SQL error in 1 of 39 logged
   questions (and recovered), because it inspects the schema before querying.
4. **The same score can hide different mistakes.** Both no-docs runs scored 92.9% but missed different
   questions. Per-question results matter more than one aggregate.
5. **"0" is not "not recorded."** On "How many patients have a BRCA mutation?", the agent sometimes found no
   matching rows and answered 0 instead of declining. In medicine, absence of evidence isn't evidence of absence.
6. **Prose and evidence can disagree.** On that same question, the judge said the agent declined (its prose said
   the data lacks genetic tests) while its SQL still returned a count. Scoring the SQL result, not the prose,
   caught this.
7. **The agent exposed a conflict in my own docs.** `knowledge/synthea.md` said both "age as of current_date" and
   "the snapshot ends 2021-11-19." The agent chose the snapshot date and stated it as an assumption (18 vs. 22).
   I clarified the docs before the final runs.
8. **The docs audit passes 16/16** (`python -m cwyd.evals.audit`). Every code, column, description and numeric claim in
   `knowledge/synthea.md` matches the data, and the diabetes definition misses no patients.
9. **Retrieval drives clinical accuracy for every model.** On definition questions (baseline, no docs, full agent):
   Synthea Gemini 14, 17, 23 of 23; Synthea local 6, 3, 17; TCGA local 0, 3, 12. Without docs the agent stays near
   the baseline.
10. **The loop helps strong models but costs small ones.** With Gemini, the loop alone fixed 4 of 12 errors without
   hurting plain-SQL questions (32 to 33 of 35), and docs fixed 7 more. With an 8B
   local model, long tool loops made it give up on easy questions (TCGA plain-SQL accuracy fell from 27 to 19 of 35).
   Next step: route simple questions to one-shot and clinical ones to the agent.
11. **Survival is the hardest clinical concept.** With docs, the local agent got the 2-year Kaplan-Meier probability
   and the censoring count right, but still answered "median survival" with a naive percentile of `days_to_death`.

## How it works

```
question -> agent loop (max 8 steps; every step logged to traces.duckdb)
              list_tables / describe_table -> real columns + 3 sample rows
              search_docs                  -> knowledge/*.md via hybrid keyword + embedding search
              run_sql                      -> parser-checked single SELECT, read-only, 100-row cap, 10 s timeout
              final_answer(answer, sql, assumptions, confident)   (sql='' means decline)
```

```
cwyd-agent/
├── cwyd/                      the Python package
│   ├── config.py              which dataset (CWYD_DATASET=synthea|tcga): paths, tables, prompt wording
│   ├── llm.py                 the only gateway to models: Gemini or local Ollama, retries, tokens, latency
│   ├── ingest/                getting data in (extract -> transform -> load)
│   │   ├── synthea.py         download Synthea, load 5 tables into data/cwyd.duckdb
│   │   ├── explore_gdc.py     profile what the GDC has before loading (TCGA discovery)
│   │   └── tcga.py            config-driven GDC flattening, cleaning, 8 tables, integrity checks
│   ├── agent/                 answering questions
│   │   ├── sql_tool.py        run_sql(): defense in depth; errors returned as messages
│   │   ├── docs_search.py     keyword + embedding search merged by reciprocal rank fusion
│   │   └── bots.py            baseline() and the tool-calling agent()
│   └── evals/                 measuring
│       ├── questions_synthea.py / questions_tcga.py   eval sets with verified gold SQL
│       ├── harness.py         run_eval(), results_match(), LLM judge
│       ├── run.py             command-line entry point
│       ├── report.py          every metric, computed in SQL
│       └── audit.py           knowledge docs checked against the data
├── knowledge/                 what the agent retrieves: synthea.md, tcga_hnsc.md
├── scripts/                   one-off helpers (preview_tcga.py)
└── data/                      downloads + databases (gitignored)
```

## Run it

Run everything from the repo root (`python -m` runs a module inside the package).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                                     # add GEMINI_API_KEY

python -m cwyd.ingest.synthea                            # Synthea -> data/cwyd.duckdb
python -m cwyd.ingest.tcga                               # TCGA-HNSC -> data/tcga/tcga.duckdb (+ integrity checks)

python -m cwyd.evals.run baseline agent agent_no_docs    # Synthea evals (add --repeat 3 for variance)
python -m cwyd.evals.report
python -m cwyd.evals.audit

export CWYD_DATASET=tcga                                 # same commands, TCGA data
python -m cwyd.evals.run baseline agent
python -m cwyd.evals.report
```

## Running with a local model

Any model name that doesn't start with `gemini` runs on a local [Ollama](https://ollama.com) model: no rate limits,
and the data never leaves your machine.

```bash
ollama pull qwen3:8b && ollama pull nomic-embed-text
export CWYD_BOT_MODEL=qwen3:8b              # bot (baseline + agent)
export CWYD_EMBED_MODEL=nomic-embed-text    # docs-search embeddings
export CWYD_JUDGE_MODEL=none                # skip the LLM judge (or a local model from a different family)
python -m cwyd.evals.run baseline agent agent_no_docs --repeat 3   # saved as "baseline@qwen3:8b", ...
python -m cwyd.evals.report
```

Execution accuracy, declines (empty SQL), SQL errors, self-correction, tokens and latency are all computed without
the judge; it only grades stated assumptions. Optional: `OLLAMA_NUM_CTX` (default 16384; Ollama's own default would
silently cut off long agent chats) and `OLLAMA_THINK=0` (reasoning off, faster). Local runs use temperature 0.

## Limitations
- **One run per configuration:** 58 scored questions per dataset, so one question is about 1.7 points. Large gaps
  (clinical definitions 0 to 12 of 23) are clear; small ones are not conclusive without repeated runs.
- **Gold SQL was drafted with LLM help:** and verified against the data and naive alternatives: risk of correlated errors.
- **The LLM judge barely ran:** free-tier limits on the judge model. Declines are measured deterministically on every run.
- **Judge history:** `gemini-4-hydrogen` (persistent 503s) → `gemini-2.5-pro` (listed by the API, but 404 "not available to new users") → `gemini-3.8-flash`.
- **One definition was clarified after seeing results:** (see Key findings 7).
- **Synthetic data:** Real EHRs have hundreds of tables, changing code sets, PHI and access-control requirements.
- **Timeouts:** one local agent question hit the 10-minute call timeout; it is recorded as an API failure and excluded.

## Design choices

| Choice | Alternative | Why |
|---|---|---|
| Execution accuracy (compare results) | Compare SQL text; LLM judge | Different SQL can be equally correct. Deterministic, free, no judge bias |
| LLM judge only for assumptions/declines | Judge everything | Use a judge only for what can't be computed. Reasoning field first, yes/no verdicts, no answer key in the prompt |
| Deterministic decline check (`sql=''`) beside the judge | Trust the judge | An independent signal to measure judge agreement |
| Own tool loop, automatic function calling off | LangChain / SDK auto-calling | Every step visible, logged, capped |
| Transport retries in `llm.py`; SQL errors returned to the agent | One retry layer for everything | The model must *see* semantic errors to fix them |
| Parser validation + read-only connection + row cap + timeout | Regex / `startswith("SELECT")` | The model writes the whole query, so parameters can't help. Defense in depth |
| Pinned models, same bot model for all configurations, no fallback | `-latest` aliases; auto-fallback | Change one variable at a time |
| Hybrid retrieval (RRF) | Keyword or embeddings alone | Keyword finds exact codes; embeddings find meaning |
| API failures excluded from accuracy | Count as wrong | Measure the model, not API uptime |
| `EXCLUDED_RUNS` with reasons; traces append-only | Delete old data | Results must come from the reported code, without hiding history |
| No eval answers in the docs | Document "religion isn't recorded" | Avoid eval contamination |

## Mistakes & lessons
- **Leaked key:** revoke it; deleting the repo isn't enough.
- **`gemini-3.8-flash` overloaded (503/504):** switched to `3.5-flash`, then `3.5-flash-lite` (0.7 s). `2.5-flash` returned 404 (retired).
- **504 missing from the retry list:** first failure crashed. Fixed by matching the SDK's transient codes.
- **Timeout is sent as a server deadline:** the overloaded server returned 504 instead of hanging (good).
- **Hidden thinking tokens:** ~490 output tokens for "hello". Count them or you undercount cost.
- **Latency unchanged after cutting thinking 35%:** time was server queueing, not generation. Measurement told us.
- **Manual download isn't reproducible:** scripted it in `cwyd/ingest/synthea.py`.
- **macOS SSL error:** fixed the trust store instead of disabling verification.
- **Folder-exists check is weak:** check the specific files you need.
- **Error message lost its next-step hint:** messages for an agent should say what to do instead.
- **Scorer marked a correct answer wrong (A6):** gold SQL had an extra column. Gold SQL returns minimal columns; extra bot columns are allowed.
- **Assumed income was absent:** it's in `observations` (code 63586-2). Check the data before declaring something unanswerable.
- **Gold SQL drafted with LLM help:** risk of correlated errors. Mitigated by verifying against the data and naive alternatives.
- **Age Conflict:** Agent's first run exposed a conflict in the definitions (current_date vs. snapshot date); clarified before the full eval.
- **Embedding:** Gemini-embedding-2 merged a list of strings into one embedding; fixed by wrapping each text in its own Content, plus a count assertion."