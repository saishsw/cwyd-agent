"""preview_tcga.py: write each flattened TCGA table to a CSV you can open in Excel."""

import csv
import json
from pathlib import Path

from cwyd.ingest.tcga import ENTITIES, flatten_entity

OUT = Path("data") / "tcga" / "preview"                      # inside data/, so git ignores it
OUT.mkdir(parents=True, exist_ok=True)

cases = json.loads((Path("data") / "tcga" / "raw" / "cases.json").read_text())

for table, (path, parent_id) in ENTITIES.items():
    rows = flatten_entity(cases, path, parent_id)
    columns = sorted({key for row in rows for key in row})    # every column that appears in any row
    with open(OUT / f"{table}.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()                                  # first line: column names
        writer.writerows(rows)                                # one line per row; missing keys = empty cell
    print(f"{table:<20} {len(rows):>5} rows  -> {OUT / table}.csv")