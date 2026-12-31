import urllib.request
import zipfile
from pathlib import Path

import duckdb

DATA_URL = "https://mitre.box.com/shared/static/aw9po06ypfb9hrau4jamtvtz0e5ziucz.zip"
DATA_DIR = Path("data")
CSV_DIR = DATA_DIR / "csv"
TABLES = ["patients", "encounters", "conditions", "medications", "observations"]
DB_PATH = DATA_DIR / "cwyd.duckdb"

def missing_csvs():
    return [t for t in TABLES if not (CSV_DIR / f"{t}.csv").exists()]

def download():
    if not missing_csvs():
        print("Data already present, skiping download.")
        return

    DATA_DIR.mkdir(exist_ok=True) # create data/ if missing
    zip_path = DATA_DIR / "synthea.zip" # This is the name that we assign to the zip folder
    print(f"Downloading {DATA_URL} ...")
    urllib.request.urlretrieve(DATA_URL, zip_path) # save the zip to data/synthea.zip
    zipfile.ZipFile(zip_path).extractall(DATA_DIR) # unpack; the zip's csv/ folder becomes data/csv/

    still_missing = missing_csvs()
    if still_missing:
        raise FileNotFoundError(
            f"Missing after unzip: {still_missing} in {CSV_DIR}. Zip layout may have changed."
        )

def load():
    """Load each CSV into its own DuckDB table"""
    con = duckdb.connect(str(DB_PATH)) # opens the file, creating it if needed
    for t in TABLES:
        csv_path = CSV_DIR / f"{t}.csv"
        con.execute(f"CREATE OR REPLACE TABLE {t} AS SELECT * FROM read_csv_auto('{csv_path}')") # Creates or replaces the duckDB database
        n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]   # fetchone() -> (count,)
        print(f"{t:<14}{n:>8,} rows")

    con.close()

if __name__ == "__main__":
    download()
    load()