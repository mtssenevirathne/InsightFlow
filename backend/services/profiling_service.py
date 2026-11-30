import csv
import math
import statistics
from collections import Counter
from pathlib import Path
from services.data_quality_rules import is_missing


def generate_profile(
    file_path: Path,
    dataset_id: int,
    dataset_name: str,
) -> dict:
    """
    Generate a data profile for an uploaded CSV dataset.
    """

    # 1. Read CSV and collect column values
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
        column_values = [[] for _ in headers]

        duplicate_rows = set()
        duplicate_count = 0
        total_rows = 0

        for row in reader:

            if len(row) != column_count:
                raise ValueError(
                    "CSV contains inconsistent column counts"
                )

            total_rows += 1

            row_key = tuple(row)

            if row_key in duplicate_rows:
                duplicate_count += 1
            else:
                duplicate_rows.add(row_key)

            for index, value in enumerate(row):
                column_values[index].append(value.strip())

    # 2. Generate individual column profiles
    column_profiles = []
    total_missing = 0

    for index, column_name in enumerate(headers):

        values = column_values[index]

        missing_values = [
            value
            for value in values
            if is_missing(value)
        ]

        valid_values = [
            value
            for value in values
            if not is_missing(value)
        ]

        missing_count = len(missing_values)
        total_missing += missing_count

        numeric_values = []
        non_numeric_counts = Counter()

        # 3. Detect numeric and non-numeric values
        for value in valid_values:

            try:
                number = float(value)

                if math.isfinite(number):
                    numeric_values.append(number)
                else:
                    non_numeric_counts[value] += 1

            except ValueError:
                non_numeric_counts[value] += 1

        numeric_count = len(numeric_values)
        non_numeric_count = sum(non_numeric_counts.values())

        # 4. Infer column data type
        if not valid_values:
            data_type = "unknown"

        elif numeric_count > 0 and non_numeric_count > 0:
            data_type = "mixed"

        elif numeric_count > 0:

            if all(number.is_integer() for number in numeric_values):
                data_type = "integer"
            else:
                data_type = "float"

        else:
            data_type = "string"

        # 5. Calculate numerical statistics
        numerical_statistics = None

        if numeric_values:
            numerical_statistics = {
                "mean": round(
                    statistics.mean(numeric_values), 4
                ),
                "median": round(
                    statistics.median(numeric_values), 4
                ),
                "minimum": min(numeric_values),
                "maximum": max(numeric_values),
            }

        # 6. Build column profile
        column_profile = {
            "column_name": column_name,
            "data_type": data_type,
            "total_values": len(values),
            "numeric_count": numeric_count,
            "non_numeric_count": non_numeric_count,
            "missing_values": missing_count,
            "missing_percentage": (
                round((missing_count / total_rows) * 100, 2)
                if total_rows > 0 else 0
            ),
            "unique_values": len(set(valid_values)),
            "statistics": numerical_statistics,
        }

        if non_numeric_counts:
            column_profile["non_numeric_value_counts"] = dict(
                non_numeric_counts.most_common()
            )

        column_profiles.append(column_profile)

    # 7. Calculate overall missing percentage
    total_cells = total_rows * column_count

    missing_percentage = (
        round((total_missing / total_cells) * 100, 2)
        if total_cells > 0 else 0
    )

    # 8. Build final profiling results
    results = {
        "dataset_id": dataset_id,
        "dataset_name": dataset_name,
        "total_rows": total_rows,
        "total_columns": column_count,
        "total_missing_values": total_missing,
        "missing_percentage": missing_percentage,
        "duplicate_rows": duplicate_count,
        "columns": column_profiles,
    }

    return results
