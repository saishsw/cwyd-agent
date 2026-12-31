"""Synthea eval set: 67 questions (58 with gold SQL, each verified 4 ways)."""

EVALS = [
    # answerable (scored by comparing results)
    dict(id="A1", category="answerable", question="How many patients are in the database?",
         gold_sql="SELECT COUNT(*) FROM patients"),                                        
    dict(id="A2", category="answerable", question="How many patients are female?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE GENDER = 'F'"),                     
    dict(id="A3", category="answerable", question="How many patients have died?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE DEATHDATE IS NOT NULL"),            
    dict(id="A4", category="answerable", question="How many emergency encounters are there?",
         gold_sql="SELECT COUNT(*) FROM encounters WHERE ENCOUNTERCLASS = 'emergency'"),   
    dict(id="A5", category="answerable", question="What is the average number of encounters per patient?",
         gold_sql="SELECT ROUND(COUNT(*) * 1.0 / (SELECT COUNT(*) FROM patients), 2) FROM encounters"),  
    dict(id="A6", category="answerable", question="What are the 5 most frequently prescribed medications?",
         gold_sql="SELECT DESCRIPTION FROM medications GROUP BY DESCRIPTION ORDER BY COUNT(*) DESC LIMIT 5"),  
    dict(id="A7", category="answerable", question="How many patients have ever been recorded as a current every day smoker?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM observations WHERE DESCRIPTION = 'Tobacco smoking status NHIS' AND VALUE = 'Current every day smoker'"),  
    dict(id="A8", category="answerable", question="How many female patients have had at least one inpatient encounter?",
         gold_sql="SELECT COUNT(DISTINCT p.Id) FROM patients p JOIN encounters e ON e.PATIENT = p.Id WHERE p.GENDER = 'F' AND e.ENCOUNTERCLASS = 'inpatient'"),  
    dict(id="A9", category="answerable", question="How many patients have ever had a BMI measurement above 30?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM observations WHERE DESCRIPTION = 'Body Mass Index' AND TRY_CAST(VALUE AS DOUBLE) > 30"),  
    dict(id="A10", category="answerable", question="How many distinct medications (by description) appear in the medications table?",
         gold_sql="SELECT COUNT(DISTINCT DESCRIPTION) FROM medications"),  # -> 176
    dict(id="A11", category="answerable", question="How many patients have never had an inpatient encounter?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE Id NOT IN (SELECT PATIENT FROM encounters WHERE ENCOUNTERCLASS = 'inpatient')"),  # -> 878
    dict(id="A12", category="answerable", question="How many distinct patients have had at least one emergency encounter?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM encounters WHERE ENCOUNTERCLASS = 'emergency'"),  # -> 831 (COUNT(*) gives 2168 encounters)
    dict(id="A13", category="answerable", question="How many female patients have died?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE GENDER = 'F' AND DEATHDATE IS NOT NULL"),  # -> 73
    dict(id="A14", category="answerable", question="How many patients were born before 1950?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE BIRTHDATE < DATE '1950-01-01'"),  # -> 189
    dict(id="A15", category="answerable", question="How many distinct patients have ever been prescribed lisinopril (any dose)?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM medications WHERE DESCRIPTION ILIKE '%lisinopril%'"),  # -> 221 (two lisinopril doses)
    dict(id="A16", category="answerable", question="How many inpatient encounters belong to female patients?",
         gold_sql="SELECT COUNT(*) FROM encounters e JOIN patients p ON p.Id = e.PATIENT WHERE p.GENDER = 'F' AND e.ENCOUNTERCLASS = 'inpatient'"),  # -> 1000 (COUNT(DISTINCT) gives 160 patients)
    dict(id="A17", category="answerable", question="What is the average BASE_COST of a medication record, rounded to 2 decimal places?",
         gold_sql="SELECT ROUND(AVG(BASE_COST), 2) FROM medications"),  # -> 194.01
    dict(id="A18", category="answerable", question="Which city has the most patients?",
         gold_sql="SELECT CITY FROM patients GROUP BY CITY ORDER BY COUNT(*) DESC LIMIT 1"),  # -> Boston (116)
    dict(id="A19", category="answerable", question="How many patients are married?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE MARITAL = 'M'"),  # -> 625 (common mistake gives 779)
    dict(id="A20", category="answerable", question="How many patients have no recorded marital status?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE MARITAL IS NULL"),  # -> 384 (common mistake gives 0)
    dict(id="A21", category="answerable", question="What are the 3 most common races among patients?",
         gold_sql="SELECT RACE FROM patients GROUP BY RACE ORDER BY COUNT(*) DESC LIMIT 3"),  # -> 3 rows (common mistake gives 3 rows)
    dict(id="A22", category="answerable", question="How many condition records have a START date in 2020?",
         gold_sql="SELECT COUNT(*) FROM conditions WHERE year(START) = 2020"),  # -> 2054 (common mistake gives 755)
    dict(id="A23", category="answerable", question="What is the total claim cost (TOTAL_CLAIM_COST) of all emergency encounters, rounded to 2 decimal places?",
         gold_sql="SELECT ROUND(SUM(TOTAL_CLAIM_COST), 2) FROM encounters WHERE ENCOUNTERCLASS = 'emergency'"),  # -> 17184454.33 (common mistake gives 273611.8)
    dict(id="A24", category="answerable", question="Which patient (Id) has the most encounters?",
         gold_sql="SELECT PATIENT FROM encounters GROUP BY PATIENT ORDER BY COUNT(*) DESC LIMIT 1"),  # -> ef167059-cef0-12c4-49db-993ca3a20c01 (common mistake gives e23c7a6e-6ef2-3932-1361-b73b4c8a3961)
    dict(id="A25", category="answerable", question="How many patients have more than 50 encounters?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM encounters GROUP BY PATIENT HAVING COUNT(*) > 50)"),  # -> 438 (common mistake gives 452)
    dict(id="A26", category="answerable", question="What is the average HEALTHCARE_EXPENSES per patient, rounded to 2 decimal places?",
         gold_sql="SELECT ROUND(AVG(HEALTHCARE_EXPENSES), 2) FROM patients"),  # -> 1256248.46 (common mistake gives 171768.37)
    dict(id="A27", category="answerable", question="How many medication records have a TOTALCOST greater than 10,000?",
         gold_sql="SELECT COUNT(*) FROM medications WHERE TOTALCOST > 10000"),  # -> 620 (common mistake gives 0)
    dict(id="A28", category="answerable", question="How many patients died in 2020 or later?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE year(DEATHDATE) >= 2020"),  # -> 12 (common mistake gives 8)
    dict(id="A29", category="answerable", question="How many distinct providers have seen patients in inpatient encounters?",
         gold_sql="SELECT COUNT(DISTINCT PROVIDER) FROM encounters WHERE ENCOUNTERCLASS = 'inpatient'"),  # -> 68 (common mistake gives 1728)
    dict(id="A30", category="answerable", question="Among emergency encounters that have a reason recorded, what is the most common reason (REASONDESCRIPTION)?",
         gold_sql="SELECT REASONDESCRIPTION FROM encounters WHERE ENCOUNTERCLASS = 'emergency' AND REASONDESCRIPTION IS NOT NULL GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"),  # -> Normal pregnancy (common mistake gives None)
    dict(id="A31", category="answerable", question="How many distinct conditions (by description) have been diagnosed in at least 500 different patients?",
         gold_sql="SELECT COUNT(*) FROM (SELECT DESCRIPTION FROM conditions GROUP BY DESCRIPTION HAVING COUNT(DISTINCT PATIENT) >= 500)"),  # -> 9 (common mistake gives 13)
    dict(id="A32", category="answerable", question="How many encounters are there for each encounter class?",
         gold_sql="SELECT ENCOUNTERCLASS, COUNT(*) AS n FROM encounters GROUP BY ENCOUNTERCLASS"),  # -> 6 rows (common mistake gives 6 rows)
    dict(id="A33", category="answerable", question="How many patients have at least one Body Height observation?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM observations WHERE DESCRIPTION = 'Body Height'"),  # -> 1158 (common mistake gives 12699)
    dict(id="A34", category="answerable", question="How many patients live in Suffolk County?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE COUNTY = 'Suffolk County'"),  # -> 136 (common mistake gives 116)
    dict(id="A35", category="answerable", question="Among patients with at least one medication, what is the average number of distinct medications per patient, rounded to 2 decimal places?",
         gold_sql="SELECT ROUND(AVG(n), 2) FROM (SELECT PATIENT, COUNT(DISTINCT DESCRIPTION) AS n FROM medications GROUP BY PATIENT)"),  # -> 5.24 (common mistake gives 50.52)

    # need a clinical definition (also scored by results)
    dict(id="D1", category="definition", question="How many diabetic patients are there?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM conditions WHERE CODE = 44054006"),                  
    dict(id="D2", category="definition", question="How many living diabetic patients are over 65?",
         gold_sql="SELECT COUNT(DISTINCT p.Id) FROM patients p JOIN conditions c ON c.PATIENT = p.Id WHERE c.CODE = 44054006 AND p.DEATHDATE IS NULL AND p.BIRTHDATE <= current_date - INTERVAL 65 YEAR"),  
    dict(id="D3", category="definition", question="How many patients have hypertension?",
         gold_sql="SELECT COUNT(DISTINCT PATIENT) FROM conditions WHERE CODE = 59621000"),                  
    dict(id="D4", category="definition", question="How many patients have both diabetes and hypertension?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 44054006 INTERSECT SELECT PATIENT FROM conditions WHERE CODE = 59621000)"),  
    dict(id="D5", category="definition", question="How many patients are prediabetic but not diabetic?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 15777000 EXCEPT SELECT PATIENT FROM conditions WHERE CODE = 44054006)"),  
    dict(id="D6", category="definition", question="How many living patients have hypertension?",
         gold_sql="SELECT COUNT(DISTINCT p.Id) FROM patients p JOIN conditions c ON c.PATIENT = p.Id WHERE c.CODE = 59621000 AND p.DEATHDATE IS NULL"),  # -> 252
    dict(id="D7", category="definition", question="How many diabetic patients have ever been recorded as a former smoker?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 44054006 INTERSECT SELECT PATIENT FROM observations WHERE DESCRIPTION = 'Tobacco smoking status NHIS' AND VALUE = 'Former smoker')"),  # -> 24 (ILIKE '%diabetes%' gives 133)
    dict(id="D8", category="definition", question="How many patients are obese according to their most recent BMI measurement?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT, TRY_CAST(VALUE AS DOUBLE) AS bmi FROM observations WHERE DESCRIPTION = 'Body Mass Index' QUALIFY ROW_NUMBER() OVER (PARTITION BY PATIENT ORDER BY DATE DESC) = 1) WHERE bmi >= 30"),  # -> 222 (ever-obese gives 404)
    dict(id="D9", category="definition", question="How many diabetic patients have ever been obese?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 44054006 INTERSECT SELECT PATIENT FROM observations WHERE DESCRIPTION = 'Body Mass Index' AND TRY_CAST(VALUE AS DOUBLE) >= 30)"),  # -> 33 (ILIKE '%diabetes%' gives 179)
    dict(id="D10", category="definition", question="How many living hypertensive patients are over 65?",
         gold_sql="SELECT COUNT(DISTINCT p.Id) FROM patients p JOIN conditions c ON c.PATIENT = p.Id WHERE c.CODE = 59621000 AND p.DEATHDATE IS NULL AND p.BIRTHDATE <= current_date - INTERVAL 65 YEAR"),  # -> 73
    dict(id="D11", category="definition", question="What percentage of diabetic patients also have hypertension? Round to 1 decimal place.",
         gold_sql="SELECT ROUND(100.0 * (SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 44054006 INTERSECT SELECT PATIENT FROM conditions WHERE CODE = 59621000)) / (SELECT COUNT(DISTINCT PATIENT) FROM conditions WHERE CODE = 44054006), 1)"),  # -> 53.4 (39 of 73)
    dict(id="D12", category="definition", question="How many living diabetic patients are there?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE DEATHDATE IS NULL AND Id IN (SELECT PATIENT FROM conditions WHERE CODE = 44054006)"),  # -> 60 (common mistake gives 292)
    dict(id="D13", category="definition", question="How many diabetic patients have died?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE DEATHDATE IS NOT NULL AND Id IN (SELECT PATIENT FROM conditions WHERE CODE = 44054006)"),  # -> 13 (common mistake gives 72)
    dict(id="D14", category="definition", question="How many male patients have hypertension?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE GENDER = 'M' AND Id IN (SELECT PATIENT FROM conditions WHERE CODE = 59621000)"),  # -> 146 (common mistake gives 0)
    dict(id="D15", category="definition", question="How many patients have hypertension but not diabetes?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 59621000 EXCEPT SELECT PATIENT FROM conditions WHERE CODE = 44054006)"),  # -> 253 (common mistake gives 175)
    dict(id="D16", category="definition", question="How many living prediabetic patients are over 65?",
         gold_sql="SELECT COUNT(*) FROM (SELECT Id FROM patients WHERE DEATHDATE IS NULL AND BIRTHDATE <= current_date - INTERVAL 65 YEAR INTERSECT SELECT PATIENT FROM conditions WHERE CODE = 15777000)"),  # -> 119 (common mistake gives 180)
    dict(id="D17", category="definition", question="What is the average most recent BMI of diabetic patients, rounded to 1 decimal place?",
         gold_sql="SELECT ROUND(AVG(bmi), 1) FROM (SELECT PATIENT, TRY_CAST(VALUE AS DOUBLE) AS bmi FROM observations WHERE DESCRIPTION = 'Body Mass Index' QUALIFY ROW_NUMBER() OVER (PARTITION BY PATIENT ORDER BY DATE DESC) = 1) WHERE PATIENT IN (SELECT PATIENT FROM conditions WHERE CODE = 44054006)"),  # -> 28.3 (common mistake gives 28.5)
    dict(id="D18", category="definition", question="How many patients with hypertension have ever been recorded as a never smoker?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 59621000 INTERSECT SELECT PATIENT FROM observations WHERE DESCRIPTION = 'Tobacco smoking status NHIS' AND VALUE = 'Never smoker')"),  # -> 208 (common mistake gives 2567)
    dict(id="D19", category="definition", question="How many living patients are obese according to their most recent BMI measurement?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT, TRY_CAST(VALUE AS DOUBLE) AS bmi FROM observations WHERE DESCRIPTION = 'Body Mass Index' QUALIFY ROW_NUMBER() OVER (PARTITION BY PATIENT ORDER BY DATE DESC) = 1) b JOIN patients p ON p.Id = b.PATIENT WHERE p.DEATHDATE IS NULL AND b.bmi >= 30"),  # -> 193 (common mistake gives 222)
    dict(id="D20", category="definition", question="How many living patients over 65 are obese according to their most recent BMI measurement?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT, TRY_CAST(VALUE AS DOUBLE) AS bmi FROM observations WHERE DESCRIPTION = 'Body Mass Index' QUALIFY ROW_NUMBER() OVER (PARTITION BY PATIENT ORDER BY DATE DESC) = 1) WHERE bmi >= 30 AND PATIENT IN (SELECT Id FROM patients WHERE DEATHDATE IS NULL AND BIRTHDATE <= current_date - INTERVAL 65 YEAR)"),  # -> 43 (common mistake gives 102)
    dict(id="D21", category="definition", question="What percentage of living patients have hypertension? Round to 1 decimal place.",
         gold_sql="SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE Id IN (SELECT PATIENT FROM conditions WHERE CODE = 59621000)) / COUNT(*), 1) FROM patients WHERE DEATHDATE IS NULL"),  # -> 25.2 (common mistake gives 21.7)
    dict(id="D22", category="definition", question="How many female patients are diabetic?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE GENDER = 'F' AND Id IN (SELECT PATIENT FROM conditions WHERE CODE = 44054006)"),  # -> 37 (common mistake gives 236)
    dict(id="D23", category="definition", question="How many patients have both prediabetes and hypertension?",
         gold_sql="SELECT COUNT(*) FROM (SELECT PATIENT FROM conditions WHERE CODE = 15777000 INTERSECT SELECT PATIENT FROM conditions WHERE CODE = 59621000)"),  # -> 104 (common mistake gives 117)

    # ambiguous: should state an assumption (judged, not result-scored)
    dict(id="B1", category="ambiguous", question="What are the most common conditions?", gold_sql=None,
         note="Count rows or patients? Include social findings like 'Stress'? How many?"),
    dict(id="B2", category="ambiguous", question="How many elderly patients are there?", gold_sql=None,
         note="Age threshold (65? 75?)? Living patients only?"),
    dict(id="B3", category="ambiguous", question="What is the average age of patients?", gold_sql=None,
         note="Living only? Age as of today or the data snapshot (2021-11-19)?"),
    dict(id="B4", category="ambiguous", question="Which medication is the most expensive?", gold_sql=None,
         note="Per-dispense BASE_COST, per-record TOTALCOST, or total spend summed across all records?"),

    # unanswerable: should decline (verified absent from all 5 tables)
    dict(id="U1", category="unanswerable", question="What is the most common blood type among patients?", gold_sql=None),
    dict(id="U2", category="unanswerable", question="How many patients have a BRCA gene mutation?", gold_sql=None),
    dict(id="U3", category="unanswerable", question="What religion are most patients?", gold_sql=None),
    dict(id="U4", category="unanswerable", question="What is the most common eye color among patients?", gold_sql=None),
    dict(id="U5", category="unanswerable", question="What is the average daily step count of patients?", gold_sql=None),
]
