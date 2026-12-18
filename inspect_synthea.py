"""Count patients and encounters and check their identifiers before loading them."""

import argparse
import csv
from pathlib import Path


def read_rows(path, required_columns):
    """Read CSV rows as dictionaries keyed by the column names."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing_columns = set(required_columns) - set(reader.fieldnames or [])
        if missing_columns:
            raise ValueError(f"{path.name} is missing columns: {', '.join(sorted(missing_columns))}")
        return list(reader)


def inspect(data_folder):
    patients = read_rows(data_folder / "patients.csv", ["Id"])
    encounters = read_rows(data_folder / "encounters.csv", ["Id", "PATIENT"])

    nonblank_patient_ids = [row["Id"] for row in patients if row["Id"]]
    patient_ids = set(nonblank_patient_ids)
    nonblank_encounter_ids = [row["Id"] for row in encounters if row["Id"]]

    missing_patient_references = 0
    unmatched_patient_references = 0
    for encounter in encounters:
        patient_id = encounter["PATIENT"]
        if not patient_id:
            missing_patient_references += 1
        elif patient_id not in patient_ids:
            unmatched_patient_references += 1

    print(f"Patient rows: {len(patients)}")
    print(f"Encounter rows: {len(encounters)}")
    print(f"Patient rows with blank Id: {len(patients) - len(nonblank_patient_ids)}")
    print(f"Duplicate patient Id rows: {len(nonblank_patient_ids) - len(patient_ids)}")
    print(f"Encounter rows with blank Id: {len(encounters) - len(nonblank_encounter_ids)}")
    print(f"Duplicate encounter Id rows: {len(nonblank_encounter_ids) - len(set(nonblank_encounter_ids))}")
    print(f"Encounters with blank PATIENT: {missing_patient_references}")
    print(f"Encounters with unknown PATIENT: {unmatched_patient_references}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_folder", type=Path, help="Folder containing both Synthea CSV files")
    args = parser.parse_args()

    try:
        inspect(args.data_folder)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Could not inspect the CSV files: {error}\n")


if __name__ == "__main__":
    main()
