# Healthcare Utilization & Claims Analytics

This project tracks monthly encounter volume and average claim cost using synthetic Synthea data. Python checks and loads the data into Snowflake. SQL models patient, date, and encounter views and aggregates the reporting metrics. Google Sheets pivot tables independently recalculate the monthly figures from encounter-level detail. Power BI presents the results with DAX measures and an interactive month slicer.

## Results

[View the Power BI report (PDF)](report/healthcare-powerbi-report.pdf)

The report covers December 2025 through November 2026 using synthetic Synthea data.

The small Synthea extract contains **112 patients and 7,548 encounters**. The report covers **December 2025 through November 2026**, a subset of **376 encounters**. In that period, August 2026 had the most encounters (42), and October 2026 had the highest average claim cost ($4,612.27). The figures describe this synthetic sample.

| Reporting period | Encounters | Total simulated claim cost | Average claim cost per encounter |
| --- | ---: | ---: | ---: |
| December 2025–November 2026 | 376 | $1,082,271.32 | $2,878.38 |
| March 2026 filter check | 36 | $91,623.20 | $2,545.09 |

Average claim cost divides recorded claim costs by the number of encounters with a recorded cost. A recorded zero is included. The Power BI measures recompute this ratio after a user changes the month filter.

## Repository contents

| File | Purpose |
| --- | --- |
| [`inspect_synthea.py`](inspect_synthea.py) | Checks row counts, blank and duplicate identifiers, and patient references |
| [`load_synthea_snowflake.py`](load_synthea_snowflake.py) | Loads selected analysis fields from both CSVs into Snowflake |
| [`sql/healthcare_star_model.sql`](sql/healthcare_star_model.sql) | Defines the patient dimension, UTC calendar, and encounter fact views |
| [`sql/healthcare_monthly_metrics.sql`](sql/healthcare_monthly_metrics.sql) | Builds the monthly reporting view and reconciles counts and costs against the encounter view |
| [`report/healthcare_powerbi_monthly.csv`](report/healthcare_powerbi_monthly.csv) | Contains the 12 aggregate rows from the reconciled reporting window |

## Reproduce the analysis

1. Download the **100 Sample Synthetic Patient Records, CSV** archive from the [Synthea download page](https://synthetichealth.github.io/downloads.html). Extract it so `patients.csv` and `encounters.csv` are directly inside `data/synthea`. The counts and reporting dates above reflect the sample used for this project. Later sample versions may contain different records.
2. In a terminal at the repository root, run the local checks and install the connector. Use Python 3.12 or newer.

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   python inspect_synthea.py data/synthea
   ```

3. In Snowsight, use a role with permission to create the project resources. The script defaults match the names below. On a managed account, use the resources and role assigned by your administrator and update the names in both SQL scripts.

   ```sql
   CREATE DATABASE IF NOT EXISTS HEALTHCARE_DB;
   CREATE SCHEMA IF NOT EXISTS HEALTHCARE_DB.RAW;

   CREATE WAREHOUSE IF NOT EXISTS HEALTHCARE_WH
       WAREHOUSE_SIZE = XSMALL
       AUTO_SUSPEND = 60
       AUTO_RESUME = TRUE
       INITIALLY_SUSPENDED = TRUE;
   ```

4. Replace the sample account and user values and run the loader. It opens the browser for Snowflake OAuth. Each run refreshes the project's two raw tables from the supplied CSVs. Use a dedicated project schema.

   ```bash
   python load_synthea_snowflake.py data/synthea \
     --account 'organization-account' \
     --user 'your-login-name'
   ```

5. In Snowsight, run `sql/healthcare_star_model.sql` followed by `sql/healthcare_monthly_metrics.sql`. The star-model check compares raw, fact, and joined encounter counts and checks for missing dimensions. The monthly check reconciles encounter counts and recorded costs at both grains.

## Build the Power BI report

For the same source sample, this Snowflake query reproduces the four-column report extract. You can also import the checked snapshot in `report/` directly.

```sql
SELECT MONTH_START, ENCOUNTER_COUNT, ENCOUNTERS_WITH_COST, TOTAL_CLAIM_COST
FROM HEALTHCARE_DB.ANALYTICS.V_MONTHLY_ENCOUNTER_METRICS
WHERE MONTH_START >= DATE '2025-12-01'
  AND MONTH_START < DATE '2026-12-01'
ORDER BY MONTH_START;
```

Name the imported table `MonthlyMetrics` and set `MONTH_START` to Date. Create the following measures individually.

```dax
Encounters = SUM(MonthlyMetrics[ENCOUNTER_COUNT])

Total Claim Cost = SUM(MonthlyMetrics[TOTAL_CLAIM_COST])

Avg Claim Cost per Encounter =
DIVIDE([Total Claim Cost], SUM(MonthlyMetrics[ENCOUNTERS_WITH_COST]))
```

Add a card for each measure, a monthly encounter column chart, an average claim cost line chart, and a slicer using `MONTH_START`. For the Google Sheets cross-check, pivot encounter-level rows by month and compute `COUNTA` of encounter ID and `SUM` and `AVERAGE` of claim cost. Compare the Power BI output with the table above, first for all months and then for March 2026.
