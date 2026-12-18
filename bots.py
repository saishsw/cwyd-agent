"""bots.py: the baseline bot (CWYD v1 style). The agent is added in Module 8."""

import re                                   

import duckdb

from llm import generate                    
from load_data import DB_PATH, TABLES      
from sql_tool import run_sql               


def schema_text() -> str:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    lines = []
    for t in TABLES:
        cols = con.execute(f"DESCRIBE {t}").fetchall()   # rows: (column_name, column_type, null, key, default, extra)
        lines.append(f"{t}(" + ", ".join(f"{c[0]} {c[1]}" for c in cols) + ")")  # c[0]=name, c[1]=type
    con.close()
    return "\n".join(lines)


BASELINE_SYSTEM = f"""You are a DuckDB SQL expert. Write ONE SQL query that answers the user's question.
Return only the SQL, with no explanation.

Schema:
{schema_text()}"""


def extract_sql(text: str) -> str:
    """Pull SQL out of ```sql ... ``` fences if present; otherwise return the text as-is."""
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    return (m.group(1) if m else text).strip()


def baseline(question: str) -> dict:
    r = generate(question, system=BASELINE_SYSTEM)   
    sql = extract_sql(r.text)
    return {
        "bot": "baseline",                  
        "question": question,
        "sql": sql,
        "result": run_sql(sql),             
        "input_tokens": r.input_tokens,
        "output_tokens": r.output_tokens,
        "latency_s": r.latency_s,
    }


if __name__ == "__main__":
    for q in [
        "How many patients are there?",            
        "How many diabetic patients are there?",   
        "What is the average patient income?",     
    ]:
        out = baseline(q)
        print(f"Q: {q}\n  SQL: {out['sql']}\n  Result: {out['result']}\n")