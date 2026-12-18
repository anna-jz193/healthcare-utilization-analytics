"""Load selected Synthea patient and encounter fields into Snowflake."""

import argparse
from datetime import UTC, date, datetime
from decimal import Decimal
from itertools import batched
from pathlib import Path

from inspect_synthea import read_rows


def utc_timestamp(value):
    timestamp = datetime.fromisoformat(value)
    if timestamp.tzinfo is None:
        raise ValueError(f"Expected a timestamp with a UTC offset: {value}")
    return timestamp.astimezone(UTC).replace(tzinfo=None)


def prepare_rows(data_folder):
    patient_source = read_rows(data_folder / "patients.csv", ["Id", "BIRTHDATE"])
    encounter_source = read_rows(
        data_folder / "encounters.csv",
        ["Id", "PATIENT", "START", "STOP", "ENCOUNTERCLASS", "ORGANIZATION", "PAYER",
         "TOTAL_CLAIM_COST", "PAYER_COVERAGE"],
    )
    patients = [(row["Id"], date.fromisoformat(row["BIRTHDATE"])) for row in patient_source]
    encounters = [
        (
            row["Id"], row["PATIENT"], utc_timestamp(row["START"]),
            utc_timestamp(row["STOP"]) if row["STOP"] else None,
            row["ENCOUNTERCLASS"] or None, row["ORGANIZATION"] or None,
            row["PAYER"] or None,
            Decimal(row["TOTAL_CLAIM_COST"]) if row["TOTAL_CLAIM_COST"] else None,
            Decimal(row["PAYER_COVERAGE"]) if row["PAYER_COVERAGE"] else None,
        )
        for row in encounter_source
    ]

    patient_ids = {row[0] for row in patients}
    encounter_ids = {row[0] for row in encounters}
    if not patients or not encounters:
        raise ValueError("Both CSV files must contain at least one data row.")
    if not all(patient_ids) or len(patient_ids) != len(patients):
        raise ValueError("patients.csv has missing or duplicate patient IDs.")
    if not all(encounter_ids) or len(encounter_ids) != len(encounters):
        raise ValueError("encounters.csv has missing or duplicate encounter IDs.")
    if any(row[1] not in patient_ids for row in encounters):
        raise ValueError("encounters.csv has missing or unmatched patient IDs.")
    return patients, encounters


def load_tables(connection, patients, encounters):
    with connection.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS PATIENTS (
                PATIENT_ID VARCHAR NOT NULL,
                BIRTH_DATE DATE NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ENCOUNTERS (
                ENCOUNTER_ID VARCHAR NOT NULL,
                PATIENT_ID VARCHAR NOT NULL,
                START_TS_UTC TIMESTAMP_NTZ NOT NULL,
                STOP_TS_UTC TIMESTAMP_NTZ,
                ENCOUNTER_CLASS VARCHAR,
                ORGANIZATION_ID VARCHAR,
                PAYER_ID VARCHAR,
                TOTAL_CLAIM_COST NUMBER(18, 2),
                PAYER_COVERAGE NUMBER(18, 2)
            )
        """)

        cursor.execute("BEGIN TRANSACTION")
        try:
            cursor.execute("DELETE FROM ENCOUNTERS")
            cursor.execute("DELETE FROM PATIENTS")
            for batch in batched(patients, 500):
                cursor.executemany(
                    "INSERT INTO PATIENTS (PATIENT_ID, BIRTH_DATE) VALUES (%s, %s)", batch
                )
            for batch in batched(encounters, 500):
                cursor.executemany("""
                    INSERT INTO ENCOUNTERS (
                        ENCOUNTER_ID, PATIENT_ID, START_TS_UTC, STOP_TS_UTC,
                        ENCOUNTER_CLASS, ORGANIZATION_ID, PAYER_ID,
                        TOTAL_CLAIM_COST, PAYER_COVERAGE
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, batch)

            cursor.execute("SELECT (SELECT COUNT(*) FROM PATIENTS), (SELECT COUNT(*) FROM ENCOUNTERS)")
            counts = cursor.fetchone()
            if counts != (len(patients), len(encounters)):
                raise RuntimeError(f"Snowflake row counts differ from the CSV files: {counts}")
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_folder", type=Path)
    parser.add_argument("--account", required=True, help="Snowflake organization-account identifier")
    parser.add_argument("--user", required=True, help="Your Snowflake login name")
    parser.add_argument("--role", default="SYSADMIN")
    parser.add_argument("--warehouse", default="HEALTHCARE_WH")
    parser.add_argument("--database", default="HEALTHCARE_DB")
    parser.add_argument("--schema", default="RAW")
    args = parser.parse_args()

    import snowflake.connector

    patients, encounters = prepare_rows(args.data_folder)
    print(f"Prepared {len(patients)} patient rows and {len(encounters)} encounter rows.")
    with snowflake.connector.connect(
        account=args.account,
        user=args.user,
        role=args.role,
        warehouse=args.warehouse,
        database=args.database,
        schema=args.schema,
        authenticator="OAUTH_AUTHORIZATION_CODE",
        validate_default_parameters=True,
    ) as connection:
        load_tables(connection, patients, encounters)

    print(f"Loaded {len(patients)} patient rows and {len(encounters)} encounter rows into Snowflake.")


if __name__ == "__main__":
    main()
