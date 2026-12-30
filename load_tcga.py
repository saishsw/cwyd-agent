"""load_tcga.py: GDC TCGA-HNSC open-access data -> data/tcga/tcga.duckdb."""

import json
from pathlib import Path

import duckdb

SILVER = Path("data") / "tcga" / "silver"        
DB_PATH = Path("data") / "tcga" / "tcga.duckdb"
RAW = Path("data") / "tcga" / "raw"
PLACEHOLDERS = {"not reported", "unknown"}      # profiled from the real data; compared in lowercase
# Our config-driven approach
ENTITIES = {
    "cases":             ("",                             "case_id"),
    "demographics":      ("demographic",                  "case_id"),
    "diagnoses":         ("diagnoses",                    "case_id"),
    "treatments":        ("diagnoses.treatments",         "diagnosis_id"),
    "pathology_details": ("diagnoses.pathology_details",  "diagnosis_id"),
    "exposures":         ("exposures",                    "case_id"),
    "follow_ups":        ("follow_ups",                   "case_id"),
    "molecular_tests":   ("follow_ups.molecular_tests",   "follow_up_id"),
}

def clean(value):
    """Placeholder strings -> None (SQL NULL). Everything else unchanged."""
    if isinstance(value, str):
        text = value.strip()                            # remove stray spaces
        if text.lower() in PLACEHOLDERS:
            return None
        return text
    return value

def scalars(record: dict) -> dict:
    """Simple values as-is; lists of plain values joined into one string; nested records dropped."""
    row = {}
    for k, v in record.items():
        if isinstance(v, dict):
            continue                                    # nested record -> its own table
        if isinstance(v, list):
            if v and all(not isinstance(x, (dict, list)) for x in v): # the list isnt empty and every item is a plain value not list or dict - isinstance
                row[k] = "; ".join(str(x) for x in v)        # join the items with "; "
            continue                                    # a list of records -> its own table
        row[k] = v
    return row

def as_list(value) -> list:
    """GDC gives a dict for one-to-one records (demographic), a list for one-to-many, or None if missing. The point is to normalize into a list."""
    if value is None:
        return []                  # what makes a for-loop run zero times?
    if isinstance(value, dict):
        return [value]                  # wrap one dict so it looks like a list of one
    return value

def flatten_entity(cases: list, path: str, parent_id: str) -> list[dict]:
    rows = []
    for case in cases:
        level = [(case, case)]                          # pairs of (record, its parent)
        for key in (path.split(".") if path else []):                     # "diagnoses.treatments" -> ["diagnoses", "treatments"]
            new_level = []
            for rec, _ in level:
                for child in as_list(rec.get(key)):
                    new_level.append((child, rec))        # (the child, the record it came from)
            level = new_level
        for rec, parent in level:
            row = {k: clean(v) for k, v in scalars(rec).items()}
            row["case_id"] = case["case_id"]                       # every row links back to its patient
            if parent_id != "case_id":
                row[parent_id] = parent[parent_id]                   # e.g. a treatment also gets its diagnosis_id
            rows.append(row)
    return rows

def load(cases: list) -> None:
    """Flatten every entity, save it as silver .jsonl, and load it into DuckDB as a table."""
    SILVER.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    for table, (path, parent_id) in ENTITIES.items():
        rows = flatten_entity(cases, path, parent_id)
        f = SILVER / f"{table}.jsonl"
        with open(f, "w") as out:
            for row in rows:
                out.write(json.dumps(row) + "\n")                                     # one row as JSON text, plus a newline
        con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_json_auto('{f}', sample_size=-1)")
        n = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]                           # count rows in the new table
        print(f"{table:<20} {len(rows):>5} flattened   {n:>5} in DuckDB")

    con.execute("""CREATE OR REPLACE VIEW patients AS
        SELECT c.case_id, c.submitter_id, c.primary_site, c.disease_type, d.* EXCLUDE (case_id)
        FROM cases c LEFT JOIN demographics d USING (case_id)""")
    con.close()

if __name__ == "__main__":
    cases = json.loads((RAW / "cases.json").read_text())
    load(cases)