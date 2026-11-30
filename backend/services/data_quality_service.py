import math
import csv
from pathlib import Path
from services.data_quality_rules import is_missing


def analyze_missing_values(file_path: Path) -> dict:
    """
    Analyze missing values in each column of a CSV dataset.
    """

    with open(
        file_path,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:

        reader = csv.reader(csv_file)
        headers = next(reader, None)

        if not headers:
            raise ValueError("CSV file is empty")

        column_count = len(headers)
        missing_counts = [0] * column_count
        total_rows = 0

        for row in reader:

            if len(row) != column_count:
                raise ValueError(
                    "CSV contains inconsistent column counts"
                )

            total_rows += 1

            for index, value in enumerate(row):

                if is_missing(value):
                    missing_counts[index] += 1

    column_results = []

    total_missing = 0

    for index, column_name in enumerate(headers):

        missing_count = missing_counts[index]
        total_missing += missing_count

        missing_percentage = (
            round((missing_count / total_rows) * 100, 2)
            if total_rows > 0 else 0
        )

        column_results.append({
            "column_name": column_name,
            "missing_count": missing_count,
            "missing_percentage": missing_percentage,
            "quality_status": (
                "good" if missing_count == 0
                else "needs_attention"
            ),
        })

    total_cells = total_rows * column_count

    overall_missing_percentage = (
        round((total_missing / total_cells) * 100, 2)
        if total_cells > 0 else 0
    )

    return {
        "total_rows": total_rows,
        "total_columns": column_count,
        "total_missing_values": total_missing,
        "overall_missing_percentage": overall_missing_percentage,
        "columns": column_results,
    }

def analyze_duplicates(file_path: Path) -> dict:
    """
    Detect duplicate rows in a CSV dataset.
    """

    with open(
        file_path,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:

        reader = csv.reader(csv_file)
        headers = next(reader, None)

        if not headers:
            raise ValueError("CSV file is empty")

        seen_rows = set()
        duplicate_count = 0
        total_rows = 0

        for row in reader:

            if len(row) != len(headers):
                raise ValueError(
                    "CSV contains inconsistent column counts"
                )

            total_rows += 1

            row_key = tuple(
                value.strip().casefold()
                for value in row
            )

            if row_key in seen_rows:
                duplicate_count += 1
            else:
                seen_rows.add(row_key)

    duplicate_percentage = (
        round((duplicate_count / total_rows) * 100, 2)
        if total_rows > 0 else 0
    )

    return {
        "total_rows": total_rows,
        "duplicate_rows": duplicate_count,
        "duplicate_percentage": duplicate_percentage,
        "quality_status": (
            "good" if duplicate_count == 0
            else "needs_attention"
        ),
    }

def analyze_data_types(file_path: Path) -> dict:
    """
    Analyze data type consistency in each CSV column.
    """

    with open(
        file_path,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:

        reader = csv.reader(csv_file)
        headers = next(reader, None)

        if not headers:
            raise ValueError("CSV file is empty")

        column_types = [
            {"numeric": 0, "integer": 0, "non_numeric": 0}
            for _ in headers
        ]

        total_rows = 0

        for row in reader:

            if len(row) != len(headers):
                raise ValueError(
                    "CSV contains inconsistent column counts"
                )

            total_rows += 1

            for index, value in enumerate(row):

                value = value.strip()

                if is_missing(value):
                    continue

                try:
                    number = float(value)

                    if not math.isfinite(number):
                        column_types[index]["non_numeric"] += 1
                        continue

                    column_types[index]["numeric"] += 1

                    if number.is_integer():
                        column_types[index]["integer"] += 1

                except ValueError:
                    column_types[index]["non_numeric"] += 1

    column_results = []

    for index, column_name in enumerate(headers):

        counts = column_types[index]

        numeric_count = counts["numeric"]
        non_numeric_count = counts["non_numeric"]

        if numeric_count == 0 and non_numeric_count == 0:
            detected_type = "unknown"

        elif numeric_count == 0:
            detected_type = "string"

        elif non_numeric_count > 0:
            detected_type = "mixed"

        elif counts["integer"] == numeric_count:
            detected_type = "integer"

        else:
            detected_type = "float"

        column_results.append({
            "column_name": column_name,
            "detected_type": detected_type,
            "numeric_values": numeric_count,
            "non_numeric_values": non_numeric_count,
            "type_consistency": (
                "consistent"
                if detected_type != "mixed"
                else "needs_attention"
            ),
        })

    return {
        "total_rows": total_rows,
        "total_columns": len(headers),
        "columns": column_results,
    }

def generate_quality_report(file_path: Path) -> dict:
    """
    Generate a complete data quality report.
    """

    missing_report = analyze_missing_values(file_path)
    duplicate_report = analyze_duplicates(file_path)
    data_type_report = analyze_data_types(file_path)

    return {
        "missing_values": missing_report,
        "duplicates": duplicate_report,
        "data_types": data_type_report,
    }


