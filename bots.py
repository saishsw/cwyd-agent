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

import json

from google.genai import types

from docs_search import search_docs


def _json_safe(obj):
    return json.loads(json.dumps(obj, default=str)) # Converts python objects to JSON-safe copies.


def list_tables() -> dict:
    return {"tables": TABLES}


def describe_table(name: str) -> dict:
    if name not in TABLES:
        return {"error": f"Unknown table '{name}'. Call list_tables to see valid names."}
    con = duckdb.connect(str(DB_PATH), read_only=True)
    cols = [f"{c[0]} {c[1]}" for c in con.execute(f"DESCRIBE {name}").fetchall()] # c[0] is column name and c[1] is column type in the fetchall tuple
    sample = con.execute(f"SELECT * FROM {name} LIMIT 3").fetchall() # grabs three rows from the name table
    con.close()
    return _json_safe({"table": name, "columns": cols, "sample_rows": sample})


def docs_tool(query: str) -> dict:
    return {"results": search_docs(query) or ["No matching documentation."]}


TOOL_FUNCS = {
    "list_tables": lambda a: list_tables(),
    "describe_table": lambda a: describe_table(a.get("name", "")),
    "search_docs": lambda a: docs_tool(a.get("query", "")),
    "run_sql": lambda a: _json_safe(run_sql(a.get("sql", ""))),
}


def execute_tool(name: str, args: dict) -> dict:
    if name not in TOOL_FUNCS:
        return {"error": f"Unknown tool '{name}'."}
    try:
        return TOOL_FUNCS[name](args or {}) # This is the point of the lambda in the TOOL_FUNCS definition
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


DECLARATIONS = [
    types.FunctionDeclaration(
        name="list_tables",
        description="List the tables in the patient database. Call this first.",
    ),
    types.FunctionDeclaration(
        name="describe_table",
        description="Show a table's columns, types and 3 sample rows. Call this before writing SQL "
                    "against a table. Never guess column names.",
        parameters_json_schema={"type": "object",
                                "properties": {"name": {"type": "string", "enum": TABLES}},
                                "required": ["name"]}, # Type is a JSON Object (dict), must have a string name in tables.
    ),
    types.FunctionDeclaration(
        name="search_docs",
        description="Search the clinical definitions: which codes mean a condition (e.g. diabetes), "
                    "how to compute age, how BMI and smoking are stored. Call this for EVERY medical "
                    "term in the question before writing SQL.",
        parameters_json_schema={"type": "object",
                                "properties": {"query": {"type": "string"}},
                                "required": ["query"]},
    ),
    types.FunctionDeclaration(
        name="run_sql",
        description="Run ONE read-only DuckDB SELECT query. Returns up to 100 rows, or an error "
                    "message. If you get an error, fix the query and try again.",
        parameters_json_schema={"type": "object",
                                "properties": {"sql": {"type": "string"}},
                                "required": ["sql"]},
    ),
    types.FunctionDeclaration(
        name="final_answer",
        description="Finish. answer: plain-English answer for a medical researcher. sql: the exact "
                    "query whose result supports the answer, or '' if declining. assumptions: every "
                    "interpretation you made (e.g. 'elderly = 65+'). confident: false if the data "
                    "cannot answer the question (decline) or you are unsure.",
        parameters_json_schema={"type": "object",
                                "properties": {"answer": {"type": "string"},
                                               "sql": {"type": "string"},
                                               "assumptions": {"type": "array", "items": {"type": "string"}},
                                               "confident": {"type": "boolean"}},
                                "required": ["answer", "sql", "assumptions", "confident"]},
    ),
]
TOOLS = [types.Tool(function_declarations=DECLARATIONS)]


if __name__ == "__main__":
    for q in [
        "How many patients are there?",            
        "How many diabetic patients are there?",   
        "What is the average patient income?",     
    ]:
        out = baseline(q)
        print(f"Q: {q}\n  SQL: {out['sql']}\n  Result: {out['result']}\n")