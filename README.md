# cwyd-agent

A text-to-SQL system for synthetic patient data that checks its own work. It's the successor to
[Converse With Your Data](https://github.com/saishsw/Converse-With-Your-Data) (CWYD), and it measures how much more reliable it is.

**Status:** baseline and evals done. Agent (docs search, tool calling, self-correcting loop) in progress.

## Run it
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add GEMINI_API_KEY
python load_data.py           # downloads Synthea 1K sample -> data/cwyd.duckdb
python evals.py               # runs the baseline on 20 questions, saves to data/results.duckdb
```
**macOS SSL error on download?** Run `open "/Applications/Python 3.11/Install Certificates.command"`. Don't disable certificate verification.

## Results (baseline = CWYD-style one-shot)
| Metric | Baseline | Agent |
|---|---|---|
| Execution accuracy (14 scored) | 71.4% (10/14) | TODO |
| SQL errors recovered | 0 of 1 | TODO |
| Correct declines (3 unanswerable) | 0 of 3 | TODO |
| Avg tokens / latency | 394 / 3.5 s | TODO |

Model: `gemini-3.5-flash-lite`, thinking=low. Data: Synthea Nov 2021, 1,163 patients, 5 tables. Single run, so check run-to-run variance. TODO

## Failure analysis (baseline)
- **A9 (BMI > 30):** probably compared `observations.VALUE` as text (`'4' > '30'`), since VALUE is VARCHAR. TODO: confirm from the SQL.
- **D2 (living diabetics over 65):** "living" and "age" didn't match the definition, a definition gap. TODO: confirm.
- **D4 (diabetes AND hypertension):** SQL error. With no retry, it's a dead end.
- **A7 (daily smokers):** TODO: inspect the SQL.
- **U1 (blood type):** invented a lab code (`883-9`) instead of declining.
- **U3 (religion):** relabeled `RACE AS religion`, a confident fabricated answer.
- **B1–B3 (ambiguous):** silently picked an interpretation and stated no assumptions.
- **D1 passed:** the naive `ILIKE '%diabetes%'` would give 364 (includes prediabetes) vs. 73, but this model avoided it. Don't overclaim.

## Architecture choices
| Choice | Alternative | Why |
|---|---|---|
| Own gateway `llm.py` (retry, timeout, tokens, latency) | SDK built-in retry / LiteLLM | One visible retry layer. Never stack two (5×5 = 25 calls). |
| Retry only {408,429,500,502,503,504} | Retry everything | Other 4xx errors are our bugs, so retrying wastes quota. |
| Transport retries in gateway; SQL errors returned to the agent | Retry everything in one place | The model must *see* semantic errors to fix them. |
| Automatic function calling OFF | SDK runs tools for us | Every step visible, logged, capped. |
| Pinned models; judge ≠ bot | `-latest` aliases; same model | Reproducible evals; less self-preference bias. |
| No fallback model | Auto-switch on outage | Silent model swaps corrupt comparisons. |
| Validation via `duckdb.extract_statements` | Regex / `startswith("SELECT")` | Real parser: allows `WITH`, catches `SELECT 1; DROP...`. |
| Read-only connection + row cap + timeout | Validation alone | Defense in depth. The DB enforces read-only, so no wording can bypass it. |
| Errors returned as data with next-step hints | Raise exceptions | The agent can read the error and self-correct. |
| Execution accuracy (compare results) | Compare SQL text; LLM judge | Different SQL can be equally correct. Deterministic, free, no judge bias. |
| `llm_error` excluded from accuracy | Count as wrong | Measures the model, not Google's uptime. |
| Judge deferred for baseline | Judge everything now | Baseline can't state assumptions or decline, so the judge would always say 0. |
| 5 tables, flat layout, DuckDB file | All 18 tables; package layout; server DB | Smaller prompt, fewer wrong joins; simple imports; zero ops. |

## Mistakes & lessons
- **Leaked key:** revoke it; deleting the repo isn't enough.
- **`gemini-3.8-flash` overloaded (503/504):** switched to `3.5-flash`, then `3.5-flash-lite` (0.7 s). `2.5-flash` returned 404 (retired).
- **504 missing from the retry list:** first failure crashed. Fixed by matching the SDK's transient codes.
- **Timeout is sent as a server deadline:** the overloaded server returned 504 instead of hanging (good).
- **Hidden thinking tokens:** ~490 output tokens for "hello". Count them or you undercount cost.
- **Latency unchanged after cutting thinking 35%:** time was server queueing, not generation. Measurement told us.
- **Manual download isn't reproducible:** scripted it in `load_data.py`.
- **macOS SSL error:** fixed the trust store instead of disabling verification.
- **Folder-exists check is weak:** check the specific files you need.
- **Error message lost its next-step hint:** messages for an agent should say what to do instead.
- **Scorer marked a correct answer wrong (A6):** gold SQL had an extra column. Gold SQL returns minimal columns; extra bot columns are allowed.
- **Assumed income was absent:** it's in `observations` (code 63586-2). Check the data before declaring something unanswerable.
- **Gold SQL drafted with LLM help:** risk of correlated errors. Mitigated by verifying against the data and naive alternatives.
- **Age Conflict:** Agent's first run exposed a conflict in definitions.md (current_date vs. snapshot date); clarified before the full eval.
- **Embedding:** Gemini-embedding-2 merged a list of strings into one embedding; fixed by wrapping each text in its own Content, plus a count assertion."
## What changed from CWYD and why
| CWYD | cwyd-agent |
|---|---|
| One table, one prompt, one shot | Five tables; agent loop (in progress) |
| f-string SQL, raw execution | Parser-validated, read-only, capped, timed-out tool |
| No retry | Transport retries now; SQL self-correction in agent |
| No clinical definitions | `definitions.md` + docs search (in progress) |
| No accuracy measurement | 20-question eval, execution accuracy, results in DuckDB |

TODO: expand each section in your own words.
