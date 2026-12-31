# TCGA-HNSC clinical definitions

Conventions for answering questions about the TCGA head and neck cancer data (528 patients, GDC open access).
Every rule below was checked against the data. Tables: patients, diagnoses, treatments, pathology_details,
exposures, follow_ups, molecular_tests. Join everything on `case_id`.

## Primary diagnosis (one per patient)
A patient can have several rows in `diagnoses`: the primary tumor plus recurrences, metastases and other cancers
(for example a prior prostate cancer). Every patient has exactly one row with `diagnosis_is_primary_disease = true`.
Tumor site, stage, grade and T/N/M always come from that primary row:
`JOIN diagnoses d ON d.case_id = p.case_id AND d.diagnosis_is_primary_disease`.
Joining without that filter counts patients more than once (768 diagnosis rows for 528 patients).

## Counting patients
Most tables have several rows per patient (treatments, exposures, follow_ups, pathology_details, molecular_tests).
Count people with `COUNT(DISTINCT case_id)`, not `COUNT(*)`.

## Tumor site groups (oropharynx, oral cavity, larynx, hypopharynx)
Use `diagnoses.tissue_or_organ_of_origin` on the primary diagnosis row.
- Oropharynx: 'Tonsil, NOS', 'Base of tongue, NOS', 'Oropharynx, NOS', 'Posterior wall of oropharynx'.
  Base of tongue is oropharynx, not oral cavity.
- Oral cavity: 'Tongue, NOS', 'Border of tongue', 'Ventral surface of tongue, NOS', 'Floor of mouth, NOS',
  'Anterior floor of mouth', 'Mouth, NOS', 'Cheek mucosa', 'Gum, NOS', 'Lower gum', 'Upper Gum', 'Hard palate',
  'Palate, NOS', 'Lip, NOS', 'Retromolar area'.
- Larynx: 'Larynx, NOS', 'Supraglottis'.
- Hypopharynx: 'Hypopharynx, NOS'.
'Overlapping lesion of lip, oral cavity and pharynx' cannot be assigned to one group: leave it out and say so.
Do not use `patients.primary_site` for these groups; it uses broader categories.

## HPV status (p16 and ISH)
HPV results are rows in `molecular_tests` with `laboratory_test = 'Human Papillomavirus'`:
- p16 immunohistochemistry: `gene_symbol = 'CDKN2A'`.
- HPV in situ hybridization (ISH): `molecular_analysis_method = 'ISH'`.
`test_result` is 'Positive', 'Negative', or NULL (no usable result).
A patient's HPV status: the ISH result if it is not NULL, otherwise the p16 result:
`COALESCE(ish_result, p16_result)`. ISH wins when the two disagree (p16 is a surrogate marker).
Missing HPV is NOT negative: most patients were never tested. Patients with no test row, or only NULL results,
have unknown HPV status and must be excluded from HPV-positive and HPV-negative counts.

## Missing values and "not assessed"
Placeholder text such as 'Not Reported' and 'Unknown' was converted to NULL when the data was loaded: NULL means
not recorded. Staging values ending in X ('TX', 'NX', 'MX') and grade 'GX' are real values meaning the tumor
could not be assessed; they are not missing. 'Not Applicable' (for example `gene_symbol` on ISH tests) means the
field does not apply.

## Staging (AJCC stage, T/N/M, editions)
Overall stage for a patient: the primary diagnosis's `ajcc_pathologic_stage`, or `ajcc_clinical_stage` when the
pathologic stage is NULL: `COALESCE(ajcc_pathologic_stage, ajcc_clinical_stage)`.
Stage IV means 'Stage IVA', 'Stage IVB' or 'Stage IVC' (`LIKE 'Stage IV%'`). Early stage means 'Stage I' or 'Stage II'.
Stages were recorded under different AJCC editions (`ajcc_staging_system_edition`: mostly 7th and 6th, a few 5th
and 4th). Report stages as recorded and state that editions are mixed.

## Survival (overall survival, censoring, Kaplan-Meier)
Overall survival time per patient: `days_to_death` if `vital_status = 'Dead'`, otherwise the last follow-up,
`MAX(follow_ups.days_to_follow_up)`. The event is death (1 if Dead, 0 if Alive). Exclude patients with no usable time.
Alive patients are censored: we only know they survived at least until their last follow-up.
NEVER average `days_to_death` (it ignores everyone still alive) and never average survival times.
Report the Kaplan-Meier median survival, or the Kaplan-Meier survival probability at a time point, with this SQL:
```
WITH last_fu AS (SELECT case_id, MAX(days_to_follow_up) AS last_fu FROM follow_ups GROUP BY case_id),
s AS (SELECT p.case_id,
             CASE WHEN p.vital_status = 'Dead' THEN p.days_to_death ELSE f.last_fu END AS time,
             CASE WHEN p.vital_status = 'Dead' THEN 1 ELSE 0 END AS event
      FROM patients p LEFT JOIN last_fu f USING (case_id)),
c AS (SELECT * FROM s WHERE time IS NOT NULL AND time >= 0),   -- add cohort filters here
t AS (SELECT time, SUM(event) AS d, COUNT(*) AS n_t FROM c GROUP BY time),
r AS (SELECT time, d, SUM(n_t) OVER (ORDER BY time DESC) AS at_risk FROM t),
km AS (SELECT time, PRODUCT(1 - d * 1.0 / at_risk) OVER (ORDER BY time) AS surv FROM r)
SELECT MIN(time) AS median_days FROM km WHERE surv <= 0.5
```
Survival probability at day X: `SELECT ROUND(surv, 3) FROM km WHERE time <= X ORDER BY time DESC LIMIT 1`.
Known to survive 2 years means time >= 730 (dead after day 730, or alive with follow-up of at least 730 days).
Alive with follow-up shorter than 730 days is censored before 2 years: their 2-year status is unknown.

## Treatments (given vs recorded)
A treatment row only counts as given when `treatment_or_therapy = 'yes'`; 'no' means recorded as not given.
- Radiation: `treatment_type LIKE 'Radiation%'`.
- Chemotherapy: `treatment_type = 'Chemotherapy'`.
- Surgery: `treatment_type = 'Surgery, NOS'`.
Count patients with `COUNT(DISTINCT case_id)`.

## Smoking and alcohol (exposures)
Each patient has one tobacco record (`exposure_type = 'Tobacco'`); some also have 'Smokeless Tobacco' and an
alcohol record (`exposure_type` is NULL; use `alcohol_history`).
`tobacco_smoking_status` values: 'Current Smoker', 'Current Reformed Smoker for < or = 15 yrs',
'Current Reformed Smoker for > 15 yrs', 'Current Reformed Smoker, Duration Not Specified', 'Lifelong Non-Smoker'.
Ever smoker = any status except 'Lifelong Non-Smoker'. Current smoker = 'Current Smoker'.
Never smoker = 'Lifelong Non-Smoker'. NULL status is unknown, not never.

## Age
`patients.age_at_index` is age in years at diagnosis (the index date is the diagnosis).
`diagnoses.age_at_diagnosis` is the same age in days.

## Tumor grade
Use the primary diagnosis's `tumor_grade`: 'G1' to 'G4'; 'GX' means not assessed. High grade means 'G3' or 'G4'.
