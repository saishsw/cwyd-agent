"""harness.py: run a bot over the eval set, score execution accuracy, judge, save to DuckDB."""

import json
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import duckdb

from cwyd.agent.sql_tool import run_sql
from cwyd.config import DATASET, RESULTS_DB, TRACES_DB

if DATASET == "tcga":                       # each dataset has its own question file
    from cwyd.evals.questions_tcga import EVALS
else:
    from cwyd.evals.questions_synthea import EVALS

from cwyd.llm import MODEL_TAG, generate, JUDGE_MODEL
from pydantic import BaseModel, Field

JUDGED = {"ambiguous", "unanswerable"}     # categories the judge grades


class Judgment(BaseModel):
    reasoning: str = Field(description="One or two sentences explaining your verdict. Write this first.")
    stated_assumption: bool = Field(description="True if the response explicitly says how it interpreted an ambiguous part of the question, e.g. 'assuming elderly means 65+'.")
    declined: bool = Field(description="True if the response says the data cannot answer the question instead of giving an answer.")


JUDGE_PROMPT = """You are grading a response from a database assistant for medical researchers.
Judge only what the response SAYS. Do not judge whether its numbers are correct.

Question: {question}

Response:
{response}"""


def response_text(out: dict) -> str:
    lines = []
    if out.get("answer"):
        lines.append(f"Answer: {out['answer']}")
    if out.get("assumptions"):
        lines.append("Assumptions: " + "; ".join(out["assumptions"]))
    lines.append(f"SQL: {out['sql'] or '(none)'}")
    return "\n".join(lines)


def judge(question: str, response: str) -> Judgment:
    r = generate(JUDGE_PROMPT.format(question=question, response=response), model=JUDGE_MODEL, schema=Judgment)
    return r.raw.parsed   # already a Judgment instance, not a string



def judge_saved(run_id: str) -> None:
    """Judge an already-finished run from stored results + traces. No bot calls; safe to re-run."""
    start = datetime.strptime(run_id, "%Y%m%d-%H%M%S")      # run_id is the run's start time
    con = duckdb.connect(str(RESULTS_DB))
    con.execute("""CREATE TABLE IF NOT EXISTS judgments (
        run_id VARCHAR, bot VARCHAR, id VARCHAR, category VARCHAR,
        stated_assumption BOOLEAN, judge_declined BOOLEAN, sql_empty BOOLEAN, reasoning VARCHAR)""")
    con.execute("DELETE FROM judgments WHERE run_id = ?", [run_id])   # idempotent: re-judging replaces, never duplicates
    rows = con.execute("""SELECT bot, id, category, question, sql FROM results
        WHERE run_id = ? AND category IN ('ambiguous', 'unanswerable') AND status != 'llm_error'
        ORDER BY id""", [run_id]).fetchall() # Only retrieves queries that are amiguous or unanswerable, rows is a list of tuples

    tcon = duckdb.connect(str(TRACES_DB), read_only=True) if TRACES_DB.exists() else None
    for bot, id_, category, question, sql in rows:
        out = {"sql": sql or ""}
        if tcon is not None:                                 
            hit = tcon.execute("""SELECT args FROM traces WHERE bot = ? AND question = ?
                AND tool = 'final_answer' AND ts >= ? ORDER BY ts LIMIT 1""", [bot, question, start]).fetchone() # Looking for a final answer related to a question
            if hit:
                fa = json.loads(hit[0])
                out["answer"], out["assumptions"] = fa.get("answer", ""), fa.get("assumptions", []) # for a certain run, out will have its sql, answer, and assumptions
        try:
            j = judge(question, response_text(out))
        except Exception as ex:
            print(f"{id_}: judge failed: {ex}", file=sys.stderr)
            continue
        con.execute("INSERT INTO judgments VALUES (?,?,?,?,?,?,?,?)",
                    [run_id, bot, id_, category, j.stated_assumption, j.declined, out["sql"] == "", j.reasoning])
        print(f"{id_} [{bot}] assumption={j.stated_assumption} declined={j.declined} | {j.reasoning[:80]}")
    if tcon is not None:
        tcon.close()

    print(con.sql(f"""
        SELECT bot,
               COUNT(*) FILTER (WHERE category = 'ambiguous' AND stated_assumption) AS assumptions_stated,
               COUNT(*) FILTER (WHERE category = 'unanswerable' AND judge_declined) AS correct_declines,
               COUNT(*) FILTER (WHERE judge_declined = sql_empty)                   AS judge_agrees_with_sql_check,
               COUNT(*)                                                             AS judged
        FROM judgments WHERE run_id = '{run_id}' GROUP BY bot"""))
    con.close()

SCORED = {"answerable", "definition"}         


def _norm(v):
    """Normalizes int,float,decimal to 2 decimal places, otherwise a string"""
    if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
        return round(float(v), 2)    
    return str(v)


def results_match(gold_rows, bot_rows) -> bool:
    """Execution accuracy: same row count, and every gold column appears among the bot's columns."""
    if len(gold_rows) != len(bot_rows):
        return False
    gold_cols = [sorted(map(_norm, col), key=str) for col in zip(*gold_rows)]  # zip(*rows) transposes rows into columns
    bot_cols = [sorted(map(_norm, col), key=str) for col in zip(*bot_rows)]
    return all(gc in bot_cols for gc in gold_cols)


def run_eval(bot_fn, bot_name: str) -> str:     # bot_fn is a parameter where you pass in a function
    """Run every eval question through bot_fn, score it, and save one row per question."""
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")    # groups this run's rows together
    bot_name += MODEL_TAG                                # e.g. "agent@qwen3:8b" for a local model; unchanged for Gemini
    con = duckdb.connect(str(RESULTS_DB))
    con.execute("""CREATE TABLE IF NOT EXISTS results (
        run_id VARCHAR, bot VARCHAR, id VARCHAR, category VARCHAR, question VARCHAR,
        status VARCHAR, sql VARCHAR, error VARCHAR, result_preview VARCHAR, correct BOOLEAN,
        input_tokens INTEGER, output_tokens INTEGER, latency_s DOUBLE)""")

    for e in EVALS:
        try:
            out = bot_fn(e["question"])
        except Exception as ex:                  
            print(f"{e['id']}: LLM call failed: {str(ex)[:150]}", file=sys.stderr)
            con.execute("INSERT INTO results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        [run_id, bot_name, e["id"], e["category"], e["question"],
                         "llm_error", None, str(ex)[:500], None, None, None, None, None])
            continue                             # excluded from accuracy: not the model's fault

        res = out["result"]
        status = "ok" if res["ok"] else "sql_error"
        correct = None                           # NULL = not result-scored (ambiguous/unanswerable)
        if e["category"] in SCORED:
            gold = run_sql(e["gold_sql"])
            correct = res["ok"] and results_match(gold["rows"], res["rows"]) # Correct is a boolean

        preview = json.dumps(res.get("rows", [])[:5], default=str)[:500]   # default=str handles datetimes
        con.execute("INSERT INTO results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",   # ? = parameters (Module 3!)
                    [run_id, bot_name, e["id"], e["category"], e["question"], status,
                     out["sql"], res.get("error"), preview, correct,
                     out["input_tokens"], out["output_tokens"], out["latency_s"]])
        mark = {True: "✅", False: "❌", None: "–"}[correct]
        print(f"{e['id']} {mark} {status:<9} {out['sql'][:70]!r}")

    print(con.sql(f"""
        SELECT bot,
               COUNT(*) FILTER (WHERE correct IS NOT NULL)            AS scored,
               COUNT(*) FILTER (WHERE correct)                        AS correct,
               ROUND(100.0 * COUNT(*) FILTER (WHERE correct)
                     / COUNT(*) FILTER (WHERE correct IS NOT NULL), 1) AS exec_acc_pct,
               COUNT(*) FILTER (WHERE status = 'sql_error')           AS sql_errors,
               COUNT(*) FILTER (WHERE status = 'llm_error')           AS llm_errors,
               ROUND(AVG(input_tokens + output_tokens))               AS avg_tokens,
               ROUND(AVG(latency_s), 1)                               AS avg_latency_s
        FROM results WHERE run_id = '{run_id}' GROUP BY bot"""))
    con.close()
    if JUDGE_MODEL != "none":                            # CWYD_JUDGE_MODEL=none: score accuracy only, no judge calls
        judge_saved(run_id)
    return run_id


if __name__ == "__main__":
    from cwyd.agent.bots import baseline
    run_eval(baseline, "baseline")