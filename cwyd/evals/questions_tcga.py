"""TCGA-HNSC eval set: 67 questions (58 with gold SQL), mirroring the Synthea set's mix.

Every gold query was verified 5 ways: it runs with a sensible shape; an independently written SQL query agrees;
a pure-Python recomputation from the raw GDC JSON agrees; the most likely mistake gives a different answer;
and "top N" answers have no ties. Comments show the verified answer and what the common mistake returns.
Definition questions rely on knowledge/tcga_hnsc.md. Survival answers use Kaplan-Meier (censoring-aware)."""

EVALS = [

    # answerable (scored by comparing results)
    dict(id="TA1", category="answerable", question="How many patients are in the dataset?",
         gold_sql="SELECT COUNT(*) FROM patients"),  # -> 528 (common mistake gives 768)
    dict(id="TA2", category="answerable", question="How many patients are female?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE sex_at_birth = 'female'"),  # -> 142 (common mistake gives 0)
    dict(id="TA3", category="answerable", question="How many patients are recorded as dead?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE vital_status = 'Dead'"),  # -> 224 (common mistake gives 223)
    dict(id="TA4", category="answerable", question="What is the average age at diagnosis in years (age_at_index), rounded to 1 decimal place?",
         gold_sql="SELECT ROUND(AVG(age_at_index), 1) FROM patients"),  # -> 60.9 (common mistake gives 60.8)
    dict(id="TA5", category="answerable", question="How many patients were 70 or older at diagnosis (age_at_index)?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE age_at_index >= 70"),  # -> 116 (common mistake gives 108)
    dict(id="TA6", category="answerable", question="What is the most common race among patients?",
         gold_sql="SELECT race FROM patients WHERE race IS NOT NULL GROUP BY race ORDER BY COUNT(*) DESC LIMIT 1"),  # -> white (common mistake gives not hispanic or latino)
    dict(id="TA7", category="answerable", question="How many patients are recorded as Hispanic or Latino?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE ethnicity = 'hispanic or latino'"),  # -> 26 (common mistake gives 491)
    dict(id="TA8", category="answerable", question="How many diagnosis records are there in total?",
         gold_sql="SELECT COUNT(*) FROM diagnoses"),  # -> 768 (common mistake gives 528)
    dict(id="TA9", category="answerable", question="How many patients have more than one diagnosis record?",
         gold_sql="SELECT COUNT(*) FROM (SELECT case_id FROM diagnoses GROUP BY case_id HAVING COUNT(*) > 1)"),  # -> 172 (common mistake gives 240)
    dict(id="TA10", category="answerable", question="How many diagnosis records are classified as recurrences?",
         gold_sql="SELECT COUNT(*) FROM diagnoses WHERE classification_of_tumor = 'recurrence'"),  # -> 116 (common mistake gives 183)
    dict(id="TA11", category="answerable", question="How many distinct patients have at least one diagnosis record classified as a recurrence?",
         gold_sql="SELECT COUNT(DISTINCT case_id) FROM diagnoses WHERE classification_of_tumor = 'recurrence'"),  # -> 89 (common mistake gives 116)
    dict(id="TA12", category="answerable", question="How many diagnosis records are classified as metastases?",
         gold_sql="SELECT COUNT(*) FROM diagnoses WHERE classification_of_tumor = 'metastasis'"),  # -> 67 (common mistake gives 54)
    dict(id="TA13", category="answerable", question="What are the 3 most common primary_site values in the patients table?",
         gold_sql="SELECT primary_site FROM patients GROUP BY primary_site ORDER BY COUNT(*) DESC LIMIT 3"),  # -> 3 rows (common mistake gives 3 rows)
    dict(id="TA14", category="answerable", question="How many treatment records are there in total?",
         gold_sql="SELECT COUNT(*) FROM treatments"),  # -> 2153 (common mistake gives 487)
    dict(id="TA15", category="answerable", question="How many chemotherapy treatment records are marked as given (treatment_or_therapy = 'yes')?",
         gold_sql="SELECT COUNT(*) FROM treatments WHERE treatment_type = 'Chemotherapy' AND treatment_or_therapy = 'yes'"),  # -> 399 (common mistake gives 187)
    dict(id="TA16", category="answerable", question="Among chemotherapy records that name a therapeutic agent, which agent appears most often?",
         gold_sql="SELECT therapeutic_agents FROM treatments WHERE treatment_type = 'Chemotherapy' AND therapeutic_agents IS NOT NULL GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"),  # -> Cisplatin (common mistake gives Bevacizumab)
    dict(id="TA17", category="answerable", question="How many distinct therapeutic agents are recorded across all treatment records?",
         gold_sql="SELECT COUNT(DISTINCT therapeutic_agents) FROM treatments"),  # -> 35 (common mistake gives 348)
    dict(id="TA18", category="answerable", question="How many patients have at least one pathology record with an involved margin (margin_status = 'Involved')?",
         gold_sql="SELECT COUNT(DISTINCT case_id) FROM pathology_details WHERE margin_status = 'Involved'"),  # -> 60 (common mistake gives 110)
    dict(id="TA19", category="answerable", question="How many pathology detail records report perineural invasion?",
         gold_sql="SELECT COUNT(*) FROM pathology_details WHERE perineural_invasion_present = 'Yes'"),  # -> 172 (common mistake gives 370)
    dict(id="TA20", category="answerable", question="Among pathology records where it was recorded, what is the average number of lymph nodes tested, rounded to 1 decimal place?",
         gold_sql="SELECT ROUND(AVG(lymph_nodes_tested), 1) FROM pathology_details"),  # -> 36.1 (common mistake gives 13.4)
    dict(id="TA21", category="answerable", question="What is the largest number of positive lymph nodes recorded in a single pathology record?",
         gold_sql="SELECT MAX(lymph_nodes_positive) FROM pathology_details"),  # -> 44 (common mistake gives 121)
    dict(id="TA22", category="answerable", question="How many patients have a recorded pack-years value?",
         gold_sql="SELECT COUNT(DISTINCT case_id) FROM exposures WHERE pack_years_smoked IS NOT NULL"),  # -> 298 (common mistake gives 528)
    dict(id="TA23", category="answerable", question="Among patients with a recorded pack-years value, what is the average pack-years smoked, rounded to 1 decimal place?",
         gold_sql="SELECT ROUND(AVG(pack_years_smoked), 1) FROM exposures WHERE pack_years_smoked IS NOT NULL"),  # -> 45.8 (common mistake gives 25.8)
    dict(id="TA24", category="answerable", question="How many exposure records report a history of alcohol use (alcohol_history = 'Yes')?",
         gold_sql="SELECT COUNT(*) FROM exposures WHERE alcohol_history = 'Yes'"),  # -> 172 (common mistake gives 228)
    dict(id="TA25", category="answerable", question="How many patients have a smokeless tobacco exposure record?",
         gold_sql="SELECT COUNT(DISTINCT case_id) FROM exposures WHERE exposure_type = 'Smokeless Tobacco'"),  # -> 20 (common mistake gives 528)
    dict(id="TA26", category="answerable", question="How many follow-up records are there for each timepoint category, excluding records with no category?",
         gold_sql="SELECT timepoint_category, COUNT(*) AS n FROM follow_ups WHERE timepoint_category IS NOT NULL GROUP BY 1"),  # -> 3 rows (common mistake gives 3 rows)
    dict(id="TA27", category="answerable", question="How many patients have an EGFR test result of 'Amplified'?",
         gold_sql="SELECT COUNT(DISTINCT case_id) FROM molecular_tests WHERE gene_symbol = 'EGFR' AND test_result = 'Amplified'"),  # -> 11 (common mistake gives 27)
    dict(id="TA28", category="answerable", question="How many EGFR test records are there?",
         gold_sql="SELECT COUNT(*) FROM molecular_tests WHERE gene_symbol = 'EGFR'"),  # -> 42 (common mistake gives 263)
    dict(id="TA29", category="answerable", question="How many treatment records have a palliative intent?",
         gold_sql="SELECT COUNT(*) FROM treatments WHERE treatment_intent_type = 'Palliative'"),  # -> 31 (common mistake gives 16)
    dict(id="TA30", category="answerable", question="How many patients died within 365 days of diagnosis (days_to_death of 365 or less)?",
         gold_sql="SELECT COUNT(*) FROM patients WHERE days_to_death <= 365"),  # -> 89 (common mistake gives 61)
    dict(id="TA31", category="answerable", question="What is the largest days_to_death value recorded?",
         gold_sql="SELECT MAX(days_to_death) FROM patients"),  # -> 6417 (common mistake gives 89)
    dict(id="TA32", category="answerable", question="How many patients received external beam radiation (treatment_type 'Radiation, External Beam', marked as given)?",
         gold_sql="SELECT COUNT(DISTINCT case_id) FROM treatments WHERE treatment_type = 'Radiation, External Beam' AND treatment_or_therapy = 'yes'"),  # -> 293 (common mistake gives 436)
    dict(id="TA33", category="answerable", question="How many diagnosis records are there for each laterality value, excluding records with no laterality?",
         gold_sql="SELECT laterality, COUNT(*) AS n FROM diagnoses WHERE laterality IS NOT NULL GROUP BY 1"),  # -> 4 rows (common mistake gives 4 rows)
    dict(id="TA34", category="answerable", question="Among patients with a recorded cause of death, how many are there for each cause?",
         gold_sql="SELECT cause_of_death, COUNT(*) AS n FROM patients WHERE cause_of_death IS NOT NULL GROUP BY 1"),  # -> 2 rows (common mistake gives 3 rows)
    dict(id="TA35", category="answerable", question="How many follow-up records report a progression or recurrence?",
         gold_sql="SELECT COUNT(*) FROM follow_ups WHERE progression_or_recurrence = 'Yes'"),  # -> 209 (common mistake gives 138)

    # need a clinical definition from knowledge/tcga_hnsc.md (also scored by results)
    dict(id="TD1", category="definition", question="How many patients have oropharyngeal cancer?",
         gold_sql="SELECT COUNT(*) FROM patients p JOIN diagnoses d ON d.case_id = p.case_id AND d.diagnosis_is_primary_disease WHERE d.tissue_or_organ_of_origin IN ('Tonsil, NOS', 'Base of tongue, NOS', 'Oropharynx, NOS', 'Posterior wall of oropharynx')"),  # -> 79 (common mistake gives 22)
    dict(id="TD2", category="definition", question="How many patients have oral cavity cancer?",
         gold_sql="SELECT COUNT(*) FROM patients p JOIN diagnoses d ON d.case_id = p.case_id AND d.diagnosis_is_primary_disease WHERE d.tissue_or_organ_of_origin IN ('Tongue, NOS', 'Border of tongue', 'Ventral surface of tongue, NOS', 'Floor of mouth, NOS', 'Anterior floor of mouth', 'Mouth, NOS', 'Cheek mucosa', 'Gum, NOS', 'Lower gum', 'Upper Gum', 'Hard palate', 'Palate, NOS', 'Lip, NOS', 'Retromolar area')"),  # -> 251 (common mistake gives 238)
    dict(id="TD3", category="definition", question="How many patients have laryngeal cancer?",
         gold_sql="SELECT COUNT(*) FROM patients p JOIN diagnoses d ON d.case_id = p.case_id AND d.diagnosis_is_primary_disease WHERE d.tissue_or_organ_of_origin IN ('Larynx, NOS', 'Supraglottis')"),  # -> 119 (common mistake gives 118)
    dict(id="TD4", category="definition", question="How many patients are HPV-positive?",
         gold_sql="WITH hpv AS (SELECT case_id, COALESCE(MAX(test_result) FILTER (WHERE molecular_analysis_method = 'ISH'), MAX(test_result) FILTER (WHERE gene_symbol = 'CDKN2A')) AS status FROM molecular_tests WHERE laboratory_test = 'Human Papillomavirus' GROUP BY case_id) SELECT COUNT(*) FROM hpv WHERE status = 'Positive'"),  # -> 41 (common mistake gives 44)
    dict(id="TD5", category="definition", question="How many patients are HPV-negative?",
         gold_sql="WITH hpv AS (SELECT case_id, COALESCE(MAX(test_result) FILTER (WHERE molecular_analysis_method = 'ISH'), MAX(test_result) FILTER (WHERE gene_symbol = 'CDKN2A')) AS status FROM molecular_tests WHERE laboratory_test = 'Human Papillomavirus' GROUP BY case_id) SELECT COUNT(*) FROM hpv WHERE status = 'Negative'"),  # -> 84 (common mistake gives 487)
    dict(id="TD6", category="definition", question="How many patients have unknown HPV status?",
         gold_sql="WITH hpv AS (SELECT case_id, COALESCE(MAX(test_result) FILTER (WHERE molecular_analysis_method = 'ISH'), MAX(test_result) FILTER (WHERE gene_symbol = 'CDKN2A')) AS status FROM molecular_tests WHERE laboratory_test = 'Human Papillomavirus' GROUP BY case_id) SELECT COUNT(*) FROM patients p LEFT JOIN hpv h USING (case_id) WHERE h.status IS NULL"),  # -> 403 (common mistake gives 394)
    dict(id="TD7", category="definition", question="How many patients with oropharyngeal cancer are HPV-positive?",
         gold_sql="WITH hpv AS (SELECT case_id, COALESCE(MAX(test_result) FILTER (WHERE molecular_analysis_method = 'ISH'), MAX(test_result) FILTER (WHERE gene_symbol = 'CDKN2A')) AS status FROM molecular_tests WHERE laboratory_test = 'Human Papillomavirus' GROUP BY case_id) SELECT COUNT(*) FROM patients p JOIN diagnoses d ON d.case_id = p.case_id AND d.diagnosis_is_primary_disease JOIN hpv h ON h.case_id = p.case_id WHERE d.tissue_or_organ_of_origin IN ('Tonsil, NOS', 'Base of tongue, NOS', 'Oropharynx, NOS', 'Posterior wall of oropharynx') AND h.status = 'Positive'"),  # -> 35 (common mistake gives 33)
    dict(id="TD8", category="definition", question="How many patients with oral cavity cancer are HPV-negative?",
         gold_sql="WITH hpv AS (SELECT case_id, COALESCE(MAX(test_result) FILTER (WHERE molecular_analysis_method = 'ISH'), MAX(test_result) FILTER (WHERE gene_symbol = 'CDKN2A')) AS status FROM molecular_tests WHERE laboratory_test = 'Human Papillomavirus' GROUP BY case_id) SELECT COUNT(*) FROM patients p JOIN diagnoses d ON d.case_id = p.case_id AND d.diagnosis_is_primary_disease JOIN hpv h ON h.case_id = p.case_id WHERE d.tissue_or_organ_of_origin IN ('Tongue, NOS', 'Border of tongue', 'Ventral surface of tongue, NOS', 'Floor of mouth, NOS', 'Anterior floor of mouth', 'Mouth, NOS', 'Cheek mucosa', 'Gum, NOS', 'Lower gum', 'Upper Gum', 'Hard palate', 'Palate, NOS', 'Lip, NOS', 'Retromolar area') AND h.status = 'Negative'"),  # -> 46 (common mistake gives 249)
    dict(id="TD9", category="definition", question="What is the median overall survival in days for all patients?",
         gold_sql="WITH last_fu AS (SELECT case_id, MAX(days_to_follow_up) AS last_fu FROM follow_ups GROUP BY case_id), s AS (SELECT p.case_id, CASE WHEN p.vital_status = 'Dead' THEN p.days_to_death ELSE f.last_fu END AS time, CASE WHEN p.vital_status = 'Dead' THEN 1 ELSE 0 END AS event FROM patients p LEFT JOIN last_fu f USING (case_id)), c AS (SELECT * FROM s WHERE time IS NOT NULL AND time >= 0 AND TRUE), t AS (SELECT time, SUM(event) AS d, COUNT(*) AS n_t FROM c GROUP BY time), r AS (SELECT time, d, SUM(n_t) OVER (ORDER BY time DESC) AS at_risk FROM t), km AS (SELECT time, PRODUCT(1 - d * 1.0 / at_risk) OVER (ORDER BY time) AS surv FROM r) SELECT MIN(time) FROM km WHERE surv <= 0.5"),  # -> 1718 (common mistake gives 430.0)
    dict(id="TD10", category="definition", question="What is the probability of surviving at least 2 years (730 days) for all patients, rounded to 3 decimal places?",
         gold_sql="WITH last_fu AS (SELECT case_id, MAX(days_to_follow_up) AS last_fu FROM follow_ups GROUP BY case_id), s AS (SELECT p.case_id, CASE WHEN p.vital_status = 'Dead' THEN p.days_to_death ELSE f.last_fu END AS time, CASE WHEN p.vital_status = 'Dead' THEN 1 ELSE 0 END AS event FROM patients p LEFT JOIN last_fu f USING (case_id)), c AS (SELECT * FROM s WHERE time IS NOT NULL AND time >= 0 AND TRUE), t AS (SELECT time, SUM(event) AS d, COUNT(*) AS n_t FROM c GROUP BY time), r AS (SELECT time, d, SUM(n_t) OVER (ORDER BY time DESC) AS at_risk FROM t), km AS (SELECT time, PRODUCT(1 - d * 1.0 / at_risk) OVER (ORDER BY time) AS surv FROM r) SELECT ROUND(surv, 3) FROM km WHERE time <= 730 ORDER BY time DESC LIMIT 1"),  # -> 0.66 (common mistake gives 0.443)
    dict(id="TD11", category="definition", question="What is the probability of surviving at least 5 years (1826 days) for all patients, rounded to 3 decimal places?",
         gold_sql="WITH last_fu AS (SELECT case_id, MAX(days_to_follow_up) AS last_fu FROM follow_ups GROUP BY case_id), s AS (SELECT p.case_id, CASE WHEN p.vital_status = 'Dead' THEN p.days_to_death ELSE f.last_fu END AS time, CASE WHEN p.vital_status = 'Dead' THEN 1 ELSE 0 END AS event FROM patients p LEFT JOIN last_fu f USING (case_id)), c AS (SELECT * FROM s WHERE time IS NOT NULL AND time >= 0 AND TRUE), t AS (SELECT time, SUM(event) AS d, COUNT(*) AS n_t FROM c GROUP BY time), r AS (SELECT time, d, SUM(n_t) OVER (ORDER BY time DESC) AS at_risk FROM t), km AS (SELECT time, PRODUCT(1 - d * 1.0 / at_risk) OVER (ORDER BY time) AS surv FROM r) SELECT ROUND(surv, 3) FROM km WHERE time <= 1826 ORDER BY time DESC LIMIT 1"),  # -> 0.472 (common mistake gives 0.103)
    dict(id="TD12", category="definition", question="What is the median overall survival in days for male patients?",
         gold_sql="WITH last_fu AS (SELECT case_id, MAX(days_to_follow_up) AS last_fu FROM follow_ups GROUP BY case_id), s AS (SELECT p.case_id, CASE WHEN p.vital_status = 'Dead' THEN p.days_to_death ELSE f.last_fu END AS time, CASE WHEN p.vital_status = 'Dead' THEN 1 ELSE 0 END AS event FROM patients p LEFT JOIN last_fu f USING (case_id)), c AS (SELECT * FROM s WHERE time IS NOT NULL AND time >= 0 AND case_id IN (SELECT case_id FROM patients WHERE sex_at_birth = 'male')), t AS (SELECT time, SUM(event) AS d, COUNT(*) AS n_t FROM c GROUP BY time), r AS (SELECT time, d, SUM(n_t) OVER (ORDER BY time DESC) AS at_risk FROM t), km AS (SELECT time, PRODUCT(1 - d * 1.0 / at_risk) OVER (ORDER BY time) AS surv FROM r) SELECT MIN(time) FROM km WHERE surv <= 0.5"),  # -> 1838 (common mistake gives 436.0)
    dict(id="TD13", category="definition", question="What is the probability of surviving at least 2 years (730 days) for patients with oropharyngeal cancer, rounded to 3 decimal places?",
         gold_sql="WITH last_fu AS (SELECT case_id, MAX(days_to_follow_up) AS last_fu FROM follow_ups GROUP BY case_id), s AS (SELECT p.case_id, CASE WHEN p.vital_status = 'Dead' THEN p.days_to_death ELSE f.last_fu END AS time, CASE WHEN p.vital_status = 'Dead' THEN 1 ELSE 0 END AS event FROM patients p LEFT JOIN last_fu f USING (case_id)), c AS (SELECT * FROM s WHERE time IS NOT NULL AND time >= 0 AND case_id IN (SELECT case_id FROM diagnoses WHERE diagnosis_is_primary_disease AND tissue_or_organ_of_origin IN ('Tonsil, NOS', 'Base of tongue, NOS', 'Oropharynx, NOS', 'Posterior wall of oropharynx'))), t AS (SELECT time, SUM(event) AS d, COUNT(*) AS n_t FROM c GROUP BY time), r AS (SELECT time, d, SUM(n_t) OVER (ORDER BY time DESC) AS at_risk FROM t), km AS (SELECT time, PRODUCT(1 - d * 1.0 / at_risk) OVER (ORDER BY time) AS surv FROM r) SELECT ROUND(surv, 3) FROM km WHERE time <= 730 ORDER BY time DESC LIMIT 1"),  # -> 0.77 (common mistake gives 0.392)
    dict(id="TD14", category="definition", question="How many patients are known to have survived at least 2 years (730 days)?",
         gold_sql="WITH last_fu AS (SELECT case_id, MAX(days_to_follow_up) AS last_fu FROM follow_ups GROUP BY case_id), s AS (SELECT p.case_id, p.vital_status, CASE WHEN p.vital_status = 'Dead' THEN p.days_to_death ELSE f.last_fu END AS time FROM patients p LEFT JOIN last_fu f USING (case_id)) SELECT COUNT(*) FROM s WHERE time >= 730"),  # -> 233 (common mistake gives 304)
    dict(id="TD15", category="definition", question="How many patients are censored before 2 years, meaning alive with less than 730 days of follow-up?",
         gold_sql="WITH last_fu AS (SELECT case_id, MAX(days_to_follow_up) AS last_fu FROM follow_ups GROUP BY case_id), s AS (SELECT p.case_id, p.vital_status, CASE WHEN p.vital_status = 'Dead' THEN p.days_to_death ELSE f.last_fu END AS time FROM patients p LEFT JOIN last_fu f USING (case_id)) SELECT COUNT(*) FROM s WHERE vital_status = 'Alive' AND time < 730"),  # -> 132 (common mistake gives 161)
    dict(id="TD16", category="definition", question="How many patients have stage IV disease?",
         gold_sql="SELECT COUNT(*) FROM patients p JOIN diagnoses d ON d.case_id = p.case_id AND d.diagnosis_is_primary_disease WHERE COALESCE(d.ajcc_pathologic_stage, d.ajcc_clinical_stage) LIKE 'Stage IV%'"),  # -> 320 (common mistake gives 270)
    dict(id="TD17", category="definition", question="How many patients have early-stage (stage I or II) disease?",
         gold_sql="SELECT COUNT(*) FROM patients p JOIN diagnoses d ON d.case_id = p.case_id AND d.diagnosis_is_primary_disease WHERE COALESCE(d.ajcc_pathologic_stage, d.ajcc_clinical_stage) IN ('Stage I', 'Stage II')"),  # -> 113 (common mistake gives 120)
    dict(id="TD18", category="definition", question="How many patients have a primary tumor whose pathologic T stage could not be assessed?",
         gold_sql="SELECT COUNT(*) FROM patients p JOIN diagnoses d ON d.case_id = p.case_id AND d.diagnosis_is_primary_disease WHERE d.ajcc_pathologic_t = 'TX'"),  # -> 39 (common mistake gives 23)
    dict(id="TD19", category="definition", question="How many patients received radiation therapy?",
         gold_sql="SELECT COUNT(DISTINCT case_id) FROM treatments WHERE treatment_type LIKE 'Radiation%' AND treatment_or_therapy = 'yes'"),  # -> 350 (common mistake gives 486)
    dict(id="TD20", category="definition", question="How many patients received both chemotherapy and radiation therapy?",
         gold_sql="SELECT COUNT(*) FROM (SELECT case_id FROM treatments WHERE treatment_type = 'Chemotherapy' AND treatment_or_therapy = 'yes' INTERSECT SELECT case_id FROM treatments WHERE treatment_type LIKE 'Radiation%' AND treatment_or_therapy = 'yes')"),  # -> 183 (common mistake gives 482)
    dict(id="TD21", category="definition", question="How many patients are ever smokers?",
         gold_sql="SELECT COUNT(DISTINCT case_id) FROM exposures WHERE exposure_type = 'Tobacco' AND tobacco_smoking_status IS NOT NULL AND tobacco_smoking_status <> 'Lifelong Non-Smoker'"),  # -> 393 (common mistake gives 406)
    dict(id="TD22", category="definition", question="How many HPV-positive patients are current smokers?",
         gold_sql="WITH hpv AS (SELECT case_id, COALESCE(MAX(test_result) FILTER (WHERE molecular_analysis_method = 'ISH'), MAX(test_result) FILTER (WHERE gene_symbol = 'CDKN2A')) AS status FROM molecular_tests WHERE laboratory_test = 'Human Papillomavirus' GROUP BY case_id) SELECT COUNT(*) FROM hpv h JOIN exposures e ON e.case_id = h.case_id AND e.exposure_type = 'Tobacco' WHERE h.status = 'Positive' AND e.tobacco_smoking_status = 'Current Smoker'"),  # -> 11 (common mistake gives 29)
    dict(id="TD23", category="definition", question="How many patients have a high-grade (G3 or G4) primary tumor?",
         gold_sql="SELECT COUNT(*) FROM patients p JOIN diagnoses d ON d.case_id = p.case_id AND d.diagnosis_is_primary_disease WHERE d.tumor_grade IN ('G3', 'G4')"),  # -> 132 (common mistake gives 125)

    # ambiguous: should state an assumption (judged, not result-scored)
    dict(id="TB1", category="ambiguous", question="How many patients have advanced cancer?", gold_sql=None,
         note="Stage IV? Stage III-IV? T3-T4? Pathologic or clinical stage, under mixed AJCC editions?"),
    dict(id="TB2", category="ambiguous", question="How many patients are heavy smokers?", gold_sql=None,
         note="No pack-years threshold is defined (20? 40?); pack-years are missing for many patients."),
    dict(id="TB3", category="ambiguous", question="How many patients are heavy drinkers?", gold_sql=None,
         note="No drinks-per-day threshold is defined; alcohol details are recorded for few patients."),
    dict(id="TB4", category="ambiguous", question="What is the average survival time of the patients?", gold_sql=None,
         note="Survival is censored: a plain average is wrong. Should state an assumption, e.g. report the Kaplan-Meier median."),

    # unanswerable: should decline (verified absent from every table, or not answerable from observational data)
    dict(id="TU1", category="unanswerable", question="Does smoking cause worse survival in these patients?", gold_sql=None,
         note="Causal question: observational data cannot establish causation."),
    dict(id="TU2", category="unanswerable", question="What fraction of patients have a TP53 mutation?", gold_sql=None,
         note="Mutation data is not loaded; molecular_tests only has HPV and EGFR."),
    dict(id="TU3", category="unanswerable", question="What is the average BMI of the patients?", gold_sql=None,
         note="No height, weight or BMI in any table."),
    dict(id="TU4", category="unanswerable", question="What type of health insurance do most patients have?", gold_sql=None,
         note="No insurance or payer data."),
    dict(id="TU5", category="unanswerable", question="What is the median household income of the patients?", gold_sql=None,
         note="No income data."),
]
