import threading
from pathlib import Path

import duckdb

DB_PATH = Path("data") / "cwyd.duckdb"
MAX_ROWS = 100
TIMEOUT_S = 10

def validate(sql: str) -> str | None:
    try:
        statements = duckdb.extract_statements(sql)
    except duckdb.Error as e:
        return f"SQL Syntax Error: {e}"
    if len(statements) != 1:
        return f"Expected exactly 1 statement, got {len(statements)}. Send a single SELECT query."
    if statements[0].type != duckdb.StatementType.SELECT: # To block DROP, INSERT, UPDATE, etc.
        return f"Only SELECT queries are allowed (got {statements[0].type.name})."
    return None

def run_sql(sql: str) -> dict:
    error = validate(sql) # layer 1: our own check
    if error:
        return {"ok": False, "error": error}

    con = duckdb.connect(str(DB_PATH), read_only=True) # layer 2: the database itself forbids writes
    timer = threading.Timer(TIMEOUT_S, con.interrupt) # layer 3: after TIMEOUT_S seconds, cancel the query

    # Now run the query

    try:
        timer.start()
        cur = con.execute(sql)
        rows = cur.fetchmany(MAX_ROWS + 1) # Only load 101 rows max so we don't overload memory
        columns = [d[0] for d in cur.description] # DuckDB's cur.description is a list of tuples containing metadata for each column; index [0] extracts just the column name.
        return{
            "ok": True,
            "columns": columns,
            "rows": rows[:MAX_ROWS],
            "truncated": len(rows) > MAX_ROWS
        }
    except duckdb.InterruptException:
        return {"ok": False, "error": f"Query exceeded the {TIMEOUT_S}s timeout. Simplify it or add filters."}
    except duckdb.Error as e:
        return {"ok": False, "error": str(e)}
    finally:
        timer.cancel()
        con.close()

if __name__ == "__main__":
    tests = [
        "SELECT COUNT(*) FROM patients",
        "SELECT * FROM observations",
        "DROP TABLE patients",
        "SELECT 1; DROP TABLE patients",
        "SELECT nonexistent FROM patients",
    ]
    for sql in tests:
        r = run_sql(sql)
        if r["ok"]:
            print(f"OK   {sql!r}: {len(r['rows'])} rows, truncated={r['truncated']}, first={r['rows'][0]}")
        else:
            print(f"FAIL {sql!r}: {r['error']}")
    
    
