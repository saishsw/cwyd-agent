from pathlib import Path
import duckdb

from cwyd.config import RESULTS_DB, TRACES_DB

EXCLUDED_RUNS = {
    "20261218-150342": "agent on older code (keyword-only search, no final-step nudge)", #cwyd_v1 mimic run
    
}
EVAL_SET_START = "20261226-000000"

con = duckdb.connect(str(RESULTS_DB), read_only=True)
con.execute(f"ATTACH '{TRACES_DB}' AS t (READ_ONLY)")      # query both files in one SQL statement
excluded = ", ".join(f"'{r}'" for r in EXCLUDED_RUNS) or "''"

# "runs" = valid, included runs: not excluded, and at least one question that didn't hit an API failure.
con.execute(f"""
    CREATE TEMP VIEW runs AS
    SELECT run_id, bot FROM results
    WHERE run_id NOT IN ({excluded}) AND run_id >= '{EVAL_SET_START}'
    GROUP BY run_id, bot
    HAVING COUNT(*) FILTER (WHERE status != 'llm_error') > 0""") # only runs with at least one question without an API error
con.execute("""
    CREATE TEMP VIEW r AS
    SELECT * FROM results WHERE run_id IN (SELECT run_id FROM runs) AND status != 'llm_error'""") # make sure API errors don't drag down the bot's accuracy


TABLES_PRESENT = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}


def show(title: str, sql: str, needs: str | None = None) -> None:
    print(f"\n## {title}")
    if needs and needs not in TABLES_PRESENT:              # e.g. no judgments yet (judge disabled with CWYD_JUDGE_MODEL=none)
        print(f"(no {needs} table yet: skipped)")
        return
    print(con.sql(sql))


show("1. Execution accuracy per bot (mean and range across runs)", """
    WITH per_run AS (
        SELECT bot, run_id, 100.0 * COUNT(*) FILTER (WHERE correct) / COUNT(*) AS acc
        FROM r WHERE correct IS NOT NULL GROUP BY bot, run_id)
    SELECT p.bot, COUNT(*) AS runs, ROUND(AVG(acc), 1) AS mean_acc_pct,
           ROUND(MIN(acc), 1) AS min_pct, ROUND(MAX(acc), 1) AS max_pct,
           (SELECT ROUND(AVG(input_tokens + output_tokens)) FROM r WHERE r.bot = p.bot) AS avg_tokens,
           (SELECT ROUND(AVG(latency_s), 1) FROM r WHERE r.bot = p.bot) AS avg_latency_s
    FROM per_run p GROUP BY p.bot ORDER BY mean_acc_pct""")

show("2. Declines, deterministic (final SQL is empty), all included runs", """
    SELECT bot,
           COUNT(*) FILTER (WHERE category = 'unanswerable' AND sql = '')        AS correct_declines,
           COUNT(*) FILTER (WHERE category = 'unanswerable')                     AS unanswerable_attempts,
           COUNT(*) FILTER (WHERE category IN ('answerable', 'definition') AND sql = '') AS false_declines,
           COUNT(*) FILTER (WHERE status = 'sql_error')                          AS final_sql_errors
    FROM r GROUP BY bot ORDER BY bot""")

show("3. LLM judge (judged runs only)", """
    SELECT bot, COUNT(DISTINCT run_id) AS judged_runs,
           COUNT(*) FILTER (WHERE category = 'ambiguous' AND stated_assumption) AS assumptions_stated,
           COUNT(*) FILTER (WHERE category = 'ambiguous')                       AS ambiguous_judged,
           COUNT(*) FILTER (WHERE category = 'unanswerable' AND judge_declined) AS judge_declines,
           COUNT(*) FILTER (WHERE judge_declined = sql_empty)                   AS agrees_with_sql_check,
           COUNT(*)                                                             AS judged
    FROM judgments WHERE run_id IN (SELECT run_id FROM runs) GROUP BY bot ORDER BY bot""", needs="judgments")

show("4. Judge vs. SQL-check disagreements, all judged runs incl. excluded (read these by hand)", """
    SELECT bot, run_id, id, judge_declined, sql_empty, left(reasoning, 90) AS reasoning
    FROM judgments WHERE judge_declined != sql_empty ORDER BY bot, run_id, id""", needs="judgments")

# One agent question = all trace rows sharing (bot, question, ts): save_trace stamps them with one timestamp.
show("5. Agent self-correction (all logged agent questions, from traces)", """
    WITH sql_steps AS (
        SELECT bot, question, ts, step, result LIKE '{"ok": false%' AS err
        FROM t.traces WHERE tool = 'run_sql' AND bot IS NOT NULL),
    per_q AS (
        SELECT bot, question, ts,
               MIN(step) FILTER (WHERE err)     AS first_err,
               MAX(step) FILTER (WHERE NOT err) AS last_ok
        FROM sql_steps GROUP BY bot, question, ts),
    limits AS (
        SELECT bot, COUNT(*) AS step_limit_hits FROM t.traces WHERE tool = 'step_limit' AND bot IS NOT NULL GROUP BY bot),
    steps AS (
        SELECT bot, ROUND(AVG(n), 1) AS avg_steps FROM
          (SELECT bot, question, ts, MAX(step) AS n FROM t.traces WHERE bot IS NOT NULL GROUP BY ALL) GROUP BY bot)
    SELECT p.bot, COUNT(*) AS questions_with_sql,
           COUNT(*) FILTER (WHERE first_err IS NOT NULL)                       AS hit_sql_error,
           COUNT(*) FILTER (WHERE first_err IS NOT NULL AND last_ok > first_err) AS recovered,
           ANY_VALUE(s.avg_steps) AS avg_steps,
           COALESCE(ANY_VALUE(l.step_limit_hits), 0) AS step_limit_hits
    FROM per_q p LEFT JOIN limits l USING (bot) LEFT JOIN steps s USING (bot)
    GROUP BY p.bot ORDER BY p.bot""")

show("6. Per-question correctness (correct / runs) - where each bot fails", """
    PIVOT (SELECT id, bot, COUNT(*) FILTER (WHERE correct)::VARCHAR || '/' || COUNT(*) AS score
           FROM r WHERE correct IS NOT NULL GROUP BY id, bot)
    ON bot USING first(score) ORDER BY id""")

if EXCLUDED_RUNS:
    print("\nExcluded runs:")
    for run_id, why in EXCLUDED_RUNS.items():
        print(f"  {run_id}: {why}")
con.close()