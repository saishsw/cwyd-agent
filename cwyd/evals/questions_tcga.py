"""TCGA-HNSC eval set. Placeholder: the real questions (with verified gold SQL) are written next."""

EVALS = [
    dict(id="T1", category="answerable", question="How many patients are in the dataset?",
         gold_sql="SELECT COUNT(*) FROM patients"),
]
