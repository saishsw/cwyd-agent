"""We are making explore_gdc.py: discover what TCGA-HNSC data the GDC actually has, before writing any loader."""

import json
import re
import requests
from collections import Counter, defaultdict
from pathlib import Path

API = "https://api.gdc.cancer.gov"
PROJECT = "TCGA-HNSC"
RAW = Path("data") / "tcga" / "raw"
PLACEHOLDER = re.compile(r"^(\[.*\]|--|not reported|unknown|not allowed to collect|)$", re.IGNORECASE)
SESSION = requests.Session()


def post(endpoint: str, body: dict) -> dict:
    r = SESSION.post(f"{API}/{endpoint}", json=body, timeout=120)
    r.raise_for_status()          # turn 4xx/5xx responses into an exception
    return r.json()  

def get_bytes(url: str) -> bytes:
    r = SESSION.get(url, timeout=120)
    r.raise_for_status()
    return r.content  

def project_filter(field: str, project: str = PROJECT, extra: list | None = None) -> dict:
    content = [{"op": "in", "content": {"field": field, "value": [project]}}] + (extra or [])
    return {"op": "and", "content": content}

def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)        

    body = {
        "filters": project_filter("project.project_id"),  # only TCGA-HNSC patients
        "expand": "demographic,diagnoses,diagnoses.treatments,diagnoses.pathology_details,exposures,follow_ups,follow_ups.molecular_tests",
        "size": 2000,
        "format": "json",
    }
    resp = post("cases", body)                          # send the request slip to /cases
    cases = resp["data"]["hits"]                        # the list of patients
    total = resp["data"]["pagination"]["total"]         # how many the server says exist
    print(f"{PROJECT}: {len(cases)} cases downloaded, API says total = {total}")

    (RAW / "cases.json").write_text(json.dumps(cases))  # save the raw copy as JSON text

if __name__ == "__main__":
    main()