# Clinical definitions

Conventions for answering questions about this Synthea database. Codes verified against the data.

## Diabetes (diabetic patients)
A patient is diabetic if `conditions.CODE = 44054006` ("Diabetes").
Do NOT use `DESCRIPTION LIKE '%diabetes%'`: it also matches Prediabetes (15777000) and complication codes, inflating counts about 5x.

## Prediabetes (prediabetic patients)
`conditions.CODE = 15777000`. Prediabetes is NOT diabetes.

## Hypertension (high blood pressure)
`conditions.CODE = 59621000`.

## Age, living patients, elderly
Age = full years from `patients.BIRTHDATE` to `current_date`. "Over N" means `BIRTHDATE <= current_date - INTERVAL N YEAR`.
Age questions count living patients only (`DEATHDATE IS NULL`) unless the question says otherwise.
"Elderly" has no fixed definition here: assume 65+ and state that assumption.
The data snapshot ends 2021-11-19, but compute ages as of current_date unless the question asks otherwise.

## BMI and obesity (body mass index)
Rows in `observations` with `DESCRIPTION = 'Body Mass Index'` (CODE '39156-5').
`VALUE` is stored as TEXT: always use `TRY_CAST(VALUE AS DOUBLE)` before comparing numbers. Obese = BMI >= 30.

## Smoking (tobacco, smoker)
Rows in `observations` with `DESCRIPTION = 'Tobacco smoking status NHIS'`.
VALUE is one of 'Never smoker', 'Former smoker', 'Current every day smoker'.

## Counting patients
A patient can have many rows in conditions, encounters, medications and observations.
Count people with `COUNT(DISTINCT PATIENT)` (or `COUNT(DISTINCT patients.Id)`), not `COUNT(*)`.

## Conditions vs social findings
`conditions` mixes diseases with social findings such as 'Stress (finding)' and 'Full-time employment (finding)'.
For "most common diseases", exclude descriptions ending in '(finding)' and state that assumption.
