"""config.py: which dataset the agent works on. Every module reads its paths and wording from here.

Choose with an environment variable:  CWYD_DATASET=synthea (default)  or  CWYD_DATASET=tcga
"""

import os
from pathlib import Path

from cwyd.ingest.synthea import TABLES as SYNTHEA_TABLES

DATASETS = {
    "synthea": {
        "db": Path("data") / "cwyd.duckdb",
        "tables": SYNTHEA_TABLES,
        "docs": [Path("knowledge") / "synthea.md"],
        "description": "a synthetic patient database",
        "doc_topics": "conditions, age, BMI, smoking",
        "doc_hint": "which codes mean a condition (e.g. diabetes), how to compute age, how BMI and smoking are stored",
        "results_db": Path("data") / "results.duckdb",
        "traces_db": Path("data") / "traces.duckdb",
    },
    "tcga": {
        "db": Path("data") / "tcga" / "tcga.duckdb",
        "tables": ["patients", "diagnoses", "treatments", "pathology_details", "exposures", "follow_ups", "molecular_tests"],
        "docs": [Path("knowledge") / "tcga_hnsc.md"],
        "description": "real TCGA head and neck cancer data, 528 patients",
        "doc_topics": "tumor site, HPV status, staging, treatments, smoking, survival",
        "doc_hint": "which sites count as oropharynx, how HPV tests, staging, treatments and survival are recorded",
        "results_db": Path("data") / "tcga" / "results.duckdb",
        "traces_db": Path("data") / "tcga" / "traces.duckdb",
    },
}

DATASET = os.getenv("CWYD_DATASET", "synthea")
if DATASET not in DATASETS:
    raise SystemExit(f"Unknown CWYD_DATASET '{DATASET}'. Use one of: {', '.join(DATASETS)}")
_cfg = DATASETS[DATASET] # Grabs the dict associated with the dataset

DB_PATH = _cfg["db"]
TABLES = _cfg["tables"]
DOCS = _cfg["docs"]
DESCRIPTION = _cfg["description"]
DOC_TOPICS = _cfg["doc_topics"]
DOC_HINT = _cfg["doc_hint"]
RESULTS_DB = _cfg["results_db"]
TRACES_DB = _cfg["traces_db"]