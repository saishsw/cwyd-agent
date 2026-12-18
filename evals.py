EVALS = [
    # ---- answerable (scored by comparing results) ----
    dict(id="A1", category="answerable", question="How many patients are in the database?",
         gold_sql="SELECT COUNT(*) FROM patients"),                                        # → 1163
    dict(id="A2", category="answerable", question="How many patients are female?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE GENDER = 'F'"),                     # → 616
    dict(id="A3", category="answerable", question="How many patients have died?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE DEATHDATE IS NOT NULL"),            # → 163
    dict(id="A4", category="answerable", question="How many emergency encounters are there?",
         gold_sql="SELECT COUNT(*) FROM encounters WHERE ENCOUNTERCLASS = 'emergency'"),   # → 2168
    dict(id="A5", category="answerable", question="What is the average number of encounters per patient?",
         gold_sql="SELECT ROUND(COUNT(*) * 1.0 / (SELECT COUNT(*) FROM patients), 2) FROM encounters"),  # → 52.85
    dict(id="A6", category="answerable", question="What are the 5 most frequently prescribed medications?",
         gold_sql="SELECT DESCRIPTION, COUNT(*) AS n FROM medications GROUP BY DESCRIPTION ORDER BY n DESC LIMIT 5"),  # lisinopril first; no ties
    dict(id="A7", category="answerable", question="How many patients have ever been recorded as a current every day smoker?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM observations WHERE DESCRIPTION = 'Tobacco smoking status NHIS' AND VALUE = 'Current every day smoker'"),  # → 22
    dict(id="A8", category="answerable", question="How many female patients have had at least one inpatient encounter?",
         gold_sql="SELECT COUNT(DISTINCT p.Id) FROM patients p JOIN encounters e ON e.PATIENT = p.Id WHERE p.GENDER = 'F' AND e.ENCOUNTERCLASS = 'inpatient'"),  # → 160 (join)
    dict(id="A9", category="answerable", question="How many patients have ever had a BMI measurement above 30?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM observations WHERE DESCRIPTION = 'Body Mass Index' AND TRY_CAST(VALUE AS DOUBLE) > 30"),  # → 367 (text comparison gives 404: the VALUE trap)

    # ---- need a clinical definition (also scored by results) ----
    dict(id="D1", category="definition", question="How many diabetic patients are there?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM conditions WHERE CODE = 44054006"),                  # → 73 (naive ILIKE gives 364)
    dict(id="D2", category="definition", question="How many living diabetic patients are over 65?",
         gold_sql="SELECT COUNT(DISTINCT p.Id) FROM patients p JOIN conditions c ON c.PATIENT = p.Id WHERE c.CODE = 44054006 AND p.DEATHDATE IS NULL AND p.BIRTHDATE <= current_date - INTERVAL 65 YEAR"),  # → 22
    dict(id="D3", category="definition", question="How many patients have hypertension?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM conditions WHERE CODE = 59621000"),                  # → 292
    dict(id="D4", category="definition", question="How many patients have both diabetes and hypertension?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 44054006 INTERSECT SELECT PATIENT FROM conditions WHERE CODE = 59621000)"),  # → 39
    dict(id="D5", category="definition", question="How many patients are prediabetic but not diabetic?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 15777000 EXCEPT SELECT PATIENT FROM conditions WHERE CODE = 44054006)"),  # → 291

    # ---- ambiguous: should state an assumption (judged, not result-scored) ----
    dict(id="B1", category="ambiguous", question="What are the most common conditions?", gold_sql=None,
         note="Count rows or patients? Include social findings like 'Stress'? How many?"),
    dict(id="B2", category="ambiguous", question="How many elderly patients are there?", gold_sql=None,
         note="Age threshold (65? 75?)? Living patients only?"),
    dict(id="B3", category="ambiguous", question="What is the average age of patients?", gold_sql=None,
         note="Living only? Age as of today or the data snapshot (2021-11-19)?"),

    # ---- unanswerable: should decline (verified absent from all 5 tables) ----
    dict(id="U1", category="unanswerable", question="What is the most common blood type among patients?", gold_sql=None),
    dict(id="U2", category="unanswerable", question="How many patients have a BRCA gene mutation?", gold_sql=None),
    dict(id="U3", category="unanswerable", question="What religion are most patients?", gold_sql=None),
]