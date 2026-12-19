EVALS = [
    # answerable (scored by comparing results)
    dict(id="A1", category="answerable", question="How many patients are in the database?",
         gold_sql="SELECT COUNT(*) FROM patients"),                                        
    dict(id="A2", category="answerable", question="How many patients are female?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE GENDER = 'F'"),                     
    dict(id="A3", category="answerable", question="How many patients have died?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE DEATHDATE IS NOT NULL"),            
    dict(id="A4", category="answerable", question="How many emergency encounters are there?",
         gold_sql="SELECT COUNT(*) FROM encounters WHERE ENCOUNTERCLASS = 'emergency'"),   
    dict(id="A5", category="answerable", question="What is the average number of encounters per patient?",
         gold_sql="SELECT ROUND(COUNT(*) * 1.0 / (SELECT COUNT(*) FROM patients), 2) FROM encounters"),  
    dict(id="A6", category="answerable", question="What are the 5 most frequently prescribed medications?",
         gold_sql="SELECT DESCRIPTION FROM medications GROUP BY DESCRIPTION ORDER BY COUNT(*) DESC LIMIT 5"),  
    dict(id="A7", category="answerable", question="How many patients have ever been recorded as a current every day smoker?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM observations WHERE DESCRIPTION = 'Tobacco smoking status NHIS' AND VALUE = 'Current every day smoker'"),  
    dict(id="A8", category="answerable", question="How many female patients have had at least one inpatient encounter?",
         gold_sql="SELECT COUNT(DISTINCT p.Id) FROM patients p JOIN encounters e ON e.PATIENT = p.Id WHERE p.GENDER = 'F' AND e.ENCOUNTERCLASS = 'inpatient'"),  
    dict(id="A9", category="answerable", question="How many patients have ever had a BMI measurement above 30?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM observations WHERE DESCRIPTION = 'Body Mass Index' AND TRY_CAST(VALUE AS DOUBLE) > 30"),  

    # need a clinical definition (also scored by results)
    dict(id="D1", category="definition", question="How many diabetic patients are there?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM conditions WHERE CODE = 44054006"),                  
    dict(id="D2", category="definition", question="How many living diabetic patients are over 65?",
         gold_sql="SELECT COUNT(DISTINCT p.Id) FROM patients p JOIN conditions c ON c.PATIENT = p.Id WHERE c.CODE = 44054006 AND p.DEATHDATE IS NULL AND p.BIRTHDATE <= current_date - INTERVAL 65 YEAR"),  
    dict(id="D3", category="definition", question="How many patients have hypertension?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM conditions WHERE CODE = 59621000"),                  
    dict(id="D4", category="definition", question="How many patients have both diabetes and hypertension?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 44054006 INTERSECT SELECT PATIENT FROM conditions WHERE CODE = 59621000)"),  
    dict(id="D5", category="definition", question="How many patients are prediabetic but not diabetic?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 15777000 EXCEPT SELECT PATIENT FROM conditions WHERE CODE = 44054006)"),  

    # ambiguous: should state an assumption (judged, not result-scored)
    dict(id="B1", category="ambiguous", question="What are the most common conditions?", gold_sql=None,
         note="Count rows or patients? Include social findings like 'Stress'? How many?"),
    dict(id="B2", category="ambiguous", question="How many elderly patients are there?", gold_sql=None,
         note="Age threshold (65? 75?)? Living patients only?"),
    dict(id="B3", category="ambiguous", question="What is the average age of patients?", gold_sql=None,
         note="Living only? Age as of today or the data snapshot (2021-11-19)?"),

    # unanswerable: should decline (verified absent from all 5 tables)
    dict(id="U1", category="unanswerable", question="What is the most common blood type among patients?", gold_sql=None),
    dict(id="U2", category="unanswerable", question="How many patients have a BRCA gene mutation?", gold_sql=None),
    dict(id="U3", category="unanswerable", question="What religion are most patients?", gold_sql=None),
]

import json
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import duckdb

from sql_tool import run_sql

from llm import generate, JUDGE_MODEL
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

TRACES_DB = Path("data") / "traces.duckdb"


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

RESULTS_DB = Path("data") / "results.duckdb"  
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
    judge_saved(run_id)
    return run_id


if __name__ == "__main__":
    from bots import baseline
    run_eval(baseline, "baseline")