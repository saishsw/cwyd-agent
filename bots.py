import re                                   

import duckdb

from llm import MODEL_TAG, generate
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
        "bot": "baseline" + MODEL_TAG,      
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

from datetime import datetime
from pathlib import Path

TRACES_DB = Path("data") / "traces.duckdb"   # step-by-step flight recorder (audit log) of everything the agent did while trying to answer a single question.
MAX_STEPS = 8
DOCS_STEP = "2. search_docs for EVERY medical term (conditions, age, BMI, smoking) and follow the definitions exactly.\n"

AGENT_SYSTEM = f"""You answer medical researchers' questions about a synthetic patient database (DuckDB).
Use the tools step by step:
1. list_tables / describe_table to learn the real column names. Never guess a column.
{DOCS_STEP}3. run_sql to test your query. If it returns an error, read it and fix the query.
4. final_answer with the answer, the exact SQL that produced it, every assumption, and confident.
If the data cannot answer the question, do NOT substitute a different column: call final_answer
with sql='' and confident=false, and say what data is missing.
If the question is ambiguous, pick a reasonable interpretation and list it in assumptions."""

AGENT_SYSTEM_NO_DOCS = AGENT_SYSTEM.replace(DOCS_STEP, "") # For the abalation
TOOLS_NO_DOCS = [types.Tool(function_declarations=[d for d in DECLARATIONS if d.name != "search_docs"])] # Tool config without search_docs


EMPTY = {"ok": True, "columns": [], "rows": [], "truncated": False}   # agent decline result

def save_trace(question: str, trace: list, bot: str) -> None: # bot is agent or agent_no_docs
    """Write every step of one question to the traces table."""
    con = duckdb.connect(str(TRACES_DB))
    con.execute("""CREATE TABLE IF NOT EXISTS traces (
        ts TIMESTAMP, question VARCHAR, step INTEGER, tool VARCHAR, args VARCHAR, result VARCHAR)""")
    con.execute("ALTER TABLE traces ADD COLUMN IF NOT EXISTS bot VARCHAR")   # older rows get NULL (= full agent)
    now = datetime.now()
    for step, tool, args, result in trace:
        con.execute("INSERT INTO traces (ts, question, step, tool, args, result, bot) VALUES (?,?,?,?,?,?,?)",
                    [now, question, step, tool, args, result, bot])
    con.close()

def agent(question: str, use_docs: bool = True) -> dict: 
    """Tool-calling loop: up to MAX_STEPS model turns, ending when the model calls final_answer."""
    system = AGENT_SYSTEM if use_docs else AGENT_SYSTEM_NO_DOCS
    tools = TOOLS if use_docs else TOOLS_NO_DOCS
    contents = [types.Content(role="user", parts=[types.Part(text=question)])]   # the history we manage
    trace, final = [], None
    tokens_in = tokens_out = 0
    latency = 0.0

    for step in range(1, MAX_STEPS + 1):
        if step == MAX_STEPS:                               
            contents.append(types.Content(role="user", parts=[types.Part(
                text="This is your last step. Call final_answer now with your best answer and assumptions.")]))
        r = generate(contents, system=system, tools=tools)         # resends the WHOLE history
        tokens_in += r.input_tokens
        tokens_out += r.output_tokens
        latency += r.latency_s

        content = r.raw.candidates[0].content if r.raw.candidates else None
        if content is None or not content.parts:                        
            trace.append((step, "empty", "", ""))
            contents.append(types.Content(role="user", parts=[types.Part(text="Continue. Finish with final_answer.")]))
            continue
        contents.append(content)        # append AS-IS: keeps thought signatures                                        

        calls = [p.function_call for p in content.parts if p.function_call]
        if not calls:                                                    
            trace.append((step, "text", "", r.text[:500]))
            contents.append(types.Content(role="user", parts=[types.Part(text="Use the tools. Finish by calling final_answer.")]))
            continue

        responses = []
        for call in calls:                                               # the model may request several tools at once
            args = dict(call.args or {})
            if call.name == "final_answer":                              # stop condition
                final = args
                if isinstance(final.get("assumptions"), str):           # local models sometimes send one string
                    final["assumptions"] = [final["assumptions"]]
                trace.append((step, "final_answer", json.dumps(args), ""))
                break
            if not use_docs and call.name == "search_docs":
                result = {"error": "search_docs is not available."}
            else:
                result = execute_tool(call.name, args)                    
            trace.append((step, call.name, json.dumps(args), json.dumps(result)[:1000]))
            responses.append(types.Part(function_response=types.FunctionResponse(
                id=call.id, name=call.name, response=result)))           
        if final is not None:
            break
        contents.append(types.Content(role="user", parts=responses))     

    if final is None:                                                    # hit MAX_STEPS without finishing
        trace.append((MAX_STEPS, "step_limit", "", ""))
        final = {"answer": "Stopped: step limit reached.", "sql": "", "assumptions": [], "confident": False}

    save_trace(question, trace, ("agent" if use_docs else "agent_no_docs") + MODEL_TAG)
    sql = (final.get("sql") or "").strip()
    return {                                  
        "bot": ("agent" if use_docs else "agent_no_docs") + MODEL_TAG,
        "question": question,
        "sql": sql,
        "result": run_sql(sql) if sql else EMPTY,   
        "answer": final.get("answer", ""),
        "assumptions": final.get("assumptions", []),
        "confident": final.get("confident", False),
        "declined": sql == "",
        "steps": len({t[0] for t in trace}),
        "input_tokens": tokens_in,
        "output_tokens": tokens_out,
        "latency_s": latency,
    }


if __name__ == "__main__":
    for q in [
        "How many patients are there?",            
        "How many diabetic patients are there?",   
        "What is the average patient income?",     
    ]:
        out = baseline(q)
        print(f"Q: {q}\n  SQL: {out['sql']}\n  Result: {out['result']}\n")