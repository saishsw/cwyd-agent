"""audit.py: check docs/definitions.md against the actual data. No API calls.

Every check compares a claim in the docs with what the database says. Exit code 1 if any check fails,
so this can run in CI and catch docs going stale when the data changes."""

import re
import sys
from pathlib import Path

import duckdb

DB_PATH = Path("data") / "cwyd.duckdb"
DOC = Path("docs") / "definitions.md"

results = []   # (passed: bool, check: str, detail: str)


def check(passed: bool, name: str, detail: str = "") -> None:
    results.append((passed, name, detail))


def main() -> int:
    text = DOC.read_text()
    con = duckdb.connect(str(DB_PATH), read_only=True)
    q = lambda sql, params=None: con.execute(sql, params or []).fetchall()

    # 1. Every `table.column` the docs mention exists in the schema.
    tables = {r[0] for r in q("SELECT table_name FROM information_schema.tables")}
    refs = {ref for span in re.findall(r"`([^`]+)`", text) for ref in re.findall(r"\b(\w+)\.(\w+)\b", span)}
    for table, column in sorted(refs):
        cols = {r[0] for r in q("SELECT column_name FROM information_schema.columns WHERE table_name = ?", [table])}
        check(table in tables and column in cols, f"column {table}.{column} exists",
              "" if column in cols else f"columns are: {sorted(cols)[:8]}...")

    # 2. Every condition code in the docs appears in the data (and how many patients have it).
    for code in sorted(set(re.findall(r"CODE = (\d+)", text))):
        n = q("SELECT COUNT(DISTINCT PATIENT) FROM conditions WHERE CODE = ?", [int(code)])[0][0]
        check(n > 0, f"condition code {code} appears in data", f"{n} patients")

    # 3. Every observation code ('39156-5' style) appears in the data.
    for code in sorted(set(re.findall(r"CODE '([\d-]+)'", text))):
        n = q("SELECT COUNT(*) FROM observations WHERE CODE = ?", [code])[0][0]
        check(n > 0, f"observation code {code} appears in data", f"{n} rows")

    # 4. Every quoted DESCRIPTION exists, in conditions or observations.
    for desc in sorted(set(re.findall(r"DESCRIPTION = '([^']+)'", text))):
        n = q("""SELECT (SELECT COUNT(*) FROM conditions WHERE DESCRIPTION = ?)
                      + (SELECT COUNT(*) FROM observations WHERE DESCRIPTION = ?)""", [desc, desc])[0][0]
        check(n > 0, f"description '{desc}' exists", f"{n} rows")

    # 5. Example social findings exist in conditions.
    for desc in sorted(set(re.findall(r"'([^']+ \(finding\))'", text))):
        n = q("SELECT COUNT(*) FROM conditions WHERE DESCRIPTION = ?", [desc])[0][0]
        check(n > 0, f"finding '{desc}' exists in conditions", f"{n} rows")

    # 6. Documented smoking values match the data exactly (none missing, none undocumented).
    documented = set(re.findall(r"'([^']+ smoker)'", text))
    actual = {r[0] for r in q("SELECT DISTINCT VALUE FROM observations WHERE DESCRIPTION = 'Tobacco smoking status NHIS'")}
    check(documented == actual, "smoking values match the data",
          f"undocumented: {sorted(actual - documented)}; missing from data: {sorted(documented - actual)}")

    # 7. Type claim: observations.VALUE is TEXT.
    if "is stored as TEXT" in text:
        t = q("SELECT data_type FROM information_schema.columns WHERE table_name = 'observations' AND column_name = 'VALUE'")[0][0]
        check(t == "VARCHAR", "observations.VALUE is stored as text", f"actual type: {t}")

    # 8. Snapshot date claim matches the latest date in the data.
    m = re.search(r"snapshot ends (\d{4}-\d{2}-\d{2})", text)
    if m:
        latest = q("""SELECT strftime(max(d), '%Y-%m-%d') FROM (
                        SELECT max(DATE)::DATE AS d FROM observations UNION ALL
                        SELECT max(START)::DATE FROM encounters UNION ALL
                        SELECT max(START) FROM conditions)""")[0][0]
        check(latest == m.group(1), "snapshot date matches latest record", f"docs: {m.group(1)}, data: {latest}")

    # 9. Numeric claim: the naive LIKE '%diabetes%' inflates the count "about 5x".
    m = re.search(r"inflating counts about (\d+)x", text)
    if m:
        naive = q("SELECT COUNT(DISTINCT PATIENT) FROM conditions WHERE DESCRIPTION ILIKE '%diabetes%'")[0][0]
        exact = q("SELECT COUNT(DISTINCT PATIENT) FROM conditions WHERE CODE = 44054006")[0][0]
        ratio = naive / exact
        check(abs(ratio - int(m.group(1))) < 1, f"'about {m.group(1)}x' inflation claim", f"{naive} vs {exact} = {ratio:.1f}x")

    # 10. Definition completeness: no patient has a diabetes-related diagnosis but lacks code 44054006.
    missed = q("""SELECT COUNT(DISTINCT PATIENT) FROM conditions
                  WHERE DESCRIPTION ILIKE '%diabet%' AND DESCRIPTION NOT ILIKE '%prediabet%'
                    AND PATIENT NOT IN (SELECT PATIENT FROM conditions WHERE CODE = 44054006)""")[0][0]
    check(missed == 0, "diabetes definition covers all diabetes-related diagnoses",
          f"{missed} patients have a diabetic complication but no 44054006")

    con.close()
    for passed, name, detail in results:
        print(f"{'PASS' if passed else 'FAIL'}  {name:<58} {detail}")
    failed = sum(not p for p, _, _ in results)
    print(f"\n{len(results) - failed}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())