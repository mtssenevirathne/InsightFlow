import csv
import io
import os
import uuid
import math
import statistics
from collections import Counter
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    Query,
)
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from database import SessionLocal
from models import Dataset, Analysis


# ==========================================
# ROUTER CONFIGURATION
# ==========================================

router = APIRouter(
    prefix="/datasets",
    tags=["Datasets"],
)



# ==========================================
# STATISTICAL ANALYSIS REQUEST MODEL
# ==========================================

class StatisticalAnalysisRequest(BaseModel):
    columns: list[str] = Field(
        ...,
        min_length=1,
        description="Column names to include in statistical analysis",
    )

UPLOAD_DIR = Path("uploads")
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


# ==========================================
# DATABASE DEPENDENCY
# ==========================================

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==========================================
# HELPER: FIND AND VALIDATE DATASET FILE
# ==========================================

def get_dataset_file_path(dataset: Dataset) -> Path:
    file_path = Path(dataset.file_path).resolve()
    upload_directory = UPLOAD_DIR.resolve()

    if not file_path.is_relative_to(upload_directory):
        raise HTTPException(
            status_code=400,
            detail="Invalid dataset file path",
        )

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    return file_path


# ==========================================
# 1. UPLOAD DATASET
# POST /datasets/upload
# ==========================================

@router.post("/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file selected",
        )

    original_name = Path(file.filename).name

    if Path(original_name).suffix.lower() != ".csv":
        raise HTTPException(
            status_code=400,
            detail="Only CSV files are allowed",
        )

    try:
        file_content = await file.read(MAX_FILE_SIZE + 1)

        if not file_content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty",
            )

        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size must not exceed 10 MB",
            )

        try:
            decoded_content = file_content.decode("utf-8-sig")
            csv_reader = csv.reader(io.StringIO(decoded_content))

            headers = next(csv_reader, None)

            if not headers or not any(header.strip() for header in headers):
                raise HTTPException(
                    status_code=400,
                    detail="CSV file must contain a header row",
                )

            column_count = len(headers)
            row_count = 0

            for row in csv_reader:
                if len(row) != column_count:
                    raise HTTPException(
                        status_code=400,
                        detail="CSV contains rows with inconsistent column counts",
                    )
                row_count += 1

        except UnicodeDecodeError:
            raise HTTPException(
                status_code=400,
                detail="CSV must use UTF-8 encoding",
            )
        except csv.Error:
            raise HTTPException(
                status_code=400,
                detail="Invalid CSV file",
            )

        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

        stored_filename = f"{uuid.uuid4().hex}.csv"
        file_path = UPLOAD_DIR / stored_filename

        try:
            with open(file_path, "wb") as uploaded_file:
                uploaded_file.write(file_content)

            dataset = Dataset(
                name=Path(original_name).stem,
                description=None,
                file_name=original_name,
                file_path=str(file_path),
                file_size=len(file_content),
                file_type="csv",
                row_count=row_count,
                column_count=column_count,
                status="uploaded",
            )

            db.add(dataset)
            db.commit()
            db.refresh(dataset)

            return {
                "message": "Dataset uploaded successfully",
                "dataset": {
                    "id": dataset.id,
                    "name": dataset.name,
                    "file_name": dataset.file_name,
                    "file_size": dataset.file_size,
                    "file_type": dataset.file_type,
                    "row_count": dataset.row_count,
                    "column_count": dataset.column_count,
                    "status": dataset.status,
                    "created_at": dataset.created_at,
                },
            }

        except Exception:
            db.rollback()

            if file_path.exists():
                file_path.unlink()

            raise HTTPException(
                status_code=500,
                detail="Failed to save dataset",
            )

    finally:
        await file.close()


# ==========================================
# 2. GET ALL DATASETS
# GET /datasets/
# ==========================================

@router.get("/")
def get_datasets(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    datasets = (
        db.query(Dataset)
        .order_by(Dataset.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    total = db.query(Dataset).count()

    return {
        "message": "Datasets retrieved successfully",
        "total_datasets": total,
        "returned_datasets": len(datasets),
        "datasets": [
            {
                "id": dataset.id,
                "name": dataset.name,
                "file_name": dataset.file_name,
                "file_size": dataset.file_size,
                "file_type": dataset.file_type,
                "row_count": dataset.row_count,
                "column_count": dataset.column_count,
                "status": dataset.status,
                "created_at": dataset.created_at,
            }
            for dataset in datasets
        ],
    }


# ==========================================
# 3. GET DATASET BY ID
# GET /datasets/{dataset_id}
# ==========================================

@router.get("/{dataset_id}")
def get_dataset_by_id(
    dataset_id: int,
    db: Session = Depends(get_db),
):
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == dataset_id)
        .first()
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    return {
        "message": "Dataset retrieved successfully",
        "dataset": {
            "id": dataset.id,
            "name": dataset.name,
            "description": dataset.description,
            "file_name": dataset.file_name,
            "file_size": dataset.file_size,
            "file_type": dataset.file_type,
            "row_count": dataset.row_count,
            "column_count": dataset.column_count,
            "status": dataset.status,
            "created_at": dataset.created_at,
        },
    }


# ==========================================
# 4. DELETE DATASET
# DELETE /datasets/{dataset_id}
# ==========================================

@router.delete("/{dataset_id}")
def delete_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
):
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == dataset_id)
        .first()
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    file_path = get_dataset_file_path(dataset)

    try:
        db.delete(dataset)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to delete dataset",
        )

    file_deleted = False

    try:
        if file_path.is_file():
            file_path.unlink()
            file_deleted = True
    except OSError:
        file_deleted = False

    return {
        "message": "Dataset deleted successfully",
        "dataset_id": dataset_id,
        "file_deleted": file_deleted,
    }


# ==========================================
# 5. PREVIEW DATASET
# GET /datasets/{dataset_id}/preview
# ==========================================

@router.get("/{dataset_id}/preview")
def preview_dataset(
    dataset_id: int,
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == dataset_id)
        .first()
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    file_path = get_dataset_file_path(dataset)

    try:
        with open(
            file_path,
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as csv_file:
            csv_reader = csv.reader(csv_file)
            headers = next(csv_reader, None)

            if not headers:
                raise HTTPException(
                    status_code=400,
                    detail="CSV file is empty",
                )

            rows = []

            for row in csv_reader:
                rows.append(row)
                if len(rows) >= limit:
                    break

        return {
            "message": "Dataset preview retrieved successfully",
            "dataset_id": dataset.id,
            "dataset_name": dataset.name,
            "total_rows": dataset.row_count,
            "total_columns": dataset.column_count,
            "preview_rows": len(rows),
            "columns": headers,
            "data": rows,
        }

    except HTTPException:
        raise
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Unable to decode CSV file. UTF-8 encoding is required.",
        )
    except csv.Error:
        raise HTTPException(
            status_code=400,
            detail="Unable to read CSV file",
        )


# ==========================================
# 6. PROFILE DATASET
# POST /datasets/{dataset_id}/profile
# ==========================================

@router.post("/{dataset_id}/profile")
def profile_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
):
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == dataset_id)
        .first()
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    file_path = get_dataset_file_path(dataset)

    try:
        with open(
            file_path,
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as csv_file:
            reader = csv.reader(csv_file)
            headers = next(reader, None)

            if not headers:
                raise HTTPException(
                    status_code=400,
                    detail="CSV file is empty",
                )

            column_count = len(headers)
            column_values = [[] for _ in headers]

            duplicate_rows = set()
            duplicate_count = 0
            total_rows = 0

            for row in reader:
                if len(row) != column_count:
                    raise HTTPException(
                        status_code=400,
                        detail="CSV contains inconsistent column counts",
                    )

                total_rows += 1
                row_key = tuple(row)

                if row_key in duplicate_rows:
                    duplicate_count += 1
                else:
                    duplicate_rows.add(row_key)

                for index, value in enumerate(row):
                    column_values[index].append(value.strip())

        missing_markers = {
            "",
            "na",
            "n/a",
            "null",
            "none",
            "nan",
        }

        column_profiles = []
        total_missing = 0

        for index, column_name in enumerate(headers):
            values = column_values[index]

            missing_values = [
                value for value in values
                if value.casefold() in missing_markers
            ]

            valid_values = [
                value for value in values
                if value.casefold() not in missing_markers
            ]

            missing_count = len(missing_values)
            total_missing += missing_count

            numeric_values = []
            non_numeric_counts = Counter()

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

            column_profile = {
                "column_name": column_name,
                "data_type": data_type,
                "total_values": len(values),
                "numeric_count": numeric_count,
                "non_numeric_count": non_numeric_count,
                "missing_values": missing_count,
                "missing_percentage": round(
                    (missing_count / total_rows) * 100, 2
                ) if total_rows > 0 else 0,
                "unique_values": len(set(valid_values)),
                "statistics": numerical_statistics,
            }

            if non_numeric_counts:
                column_profile["non_numeric_value_counts"] = dict(
                    non_numeric_counts.most_common()
                )

            column_profiles.append(column_profile)

        total_cells = total_rows * column_count

        missing_percentage = (
            round((total_missing / total_cells) * 100, 2)
            if total_cells > 0 else 0
        )

        results = {
            "dataset_id": dataset.id,
            "dataset_name": dataset.name,
            "total_rows": total_rows,
            "total_columns": column_count,
            "total_missing_values": total_missing,
            "missing_percentage": missing_percentage,
            "duplicate_rows": duplicate_count,
            "columns": column_profiles,
        }

        analysis = Analysis(
            dataset_id=dataset.id,
            analysis_type="data_profile",
            results=results,
            status="completed",
        )

        db.add(analysis)
        db.commit()
        db.refresh(analysis)

        return {
            "message": "Dataset profiling completed successfully",
            "analysis_id": analysis.id,
            "results": results,
        }

    except HTTPException:
        db.rollback()
        raise

    except (UnicodeDecodeError, csv.Error):
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unable to read CSV file",
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Dataset profiling failed",
        )


# ==========================================
# 7. GET DATASET ANALYSIS HISTORY
# GET /datasets/{dataset_id}/analyses
# ==========================================

@router.get("/{dataset_id}/analyses")
def get_dataset_analyses(
    dataset_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    # Check whether dataset exists
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == dataset_id)
        .first()
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    # Retrieve analysis history with pagination
    analyses = (
        db.query(Analysis)
        .filter(Analysis.dataset_id == dataset_id)
        .order_by(Analysis.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    # Count all analyses for this dataset
    total = (
        db.query(Analysis)
        .filter(Analysis.dataset_id == dataset_id)
        .count()
    )

    return {
        "message": "Analysis history retrieved successfully",
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "total_analyses": total,
        "returned_analyses": len(analyses),
        "analyses": [
            {
                "id": analysis.id,
                "analysis_type": analysis.analysis_type,
                "status": analysis.status,
                "results": analysis.results,
                "created_at": analysis.created_at,
            }
            for analysis in analyses
        ],
    }


# ==========================================
# 8. STATISTICAL ANALYSIS
# POST /datasets/{dataset_id}/statistics
# ==========================================

@router.post("/{dataset_id}/statistics")
def statistical_analysis(
    dataset_id: int,
    request: StatisticalAnalysisRequest,
    db: Session = Depends(get_db),
):
    # 1. Check whether dataset exists
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == dataset_id)
        .first()
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    file_path = get_dataset_file_path(dataset)
    selected_columns = request.columns

    if len(selected_columns) != len(set(selected_columns)):
        raise HTTPException(
            status_code=400,
            detail="Duplicate column names are not allowed",
        )

    missing_markers = {
        "",
        "na",
        "n/a",
        "null",
        "none",
        "nan",
    }

    try:
        # 2. Read the CSV file
        with open(
            file_path,
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as csv_file:
            reader = csv.reader(csv_file)
            headers = next(reader, None)

            if not headers:
                raise HTTPException(
                    status_code=400,
                    detail="CSV file is empty",
                )

            # Check for duplicate CSV headers
            if len(headers) != len(set(headers)):
                raise HTTPException(
                    status_code=400,
                    detail="CSV contains duplicate column names",
                )

            # 3. Validate selected columns
            invalid_columns = [
                column
                for column in selected_columns
                if column not in headers
            ]

            if invalid_columns:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "message": "Invalid column names",
                        "invalid_columns": invalid_columns,
                        "available_columns": headers,
                    },
                )

            selected_indices = {
                column: headers.index(column)
                for column in selected_columns
            }

            numeric_values = {
                column: []
                for column in selected_columns
            }

            non_numeric_counts = {
                column: 0
                for column in selected_columns
            }

            missing_counts = {
                column: 0
                for column in selected_columns
            }

            total_rows = 0

            # 4. Collect numeric values from selected columns
            for row in reader:
                if len(row) != len(headers):
                    raise HTTPException(
                        status_code=400,
                        detail="CSV contains inconsistent column counts",
                    )

                total_rows += 1

                for column, index in selected_indices.items():
                    value = row[index].strip()

                    if value.casefold() in missing_markers:
                        missing_counts[column] += 1
                        continue

                    try:
                        number = float(value)

                        if math.isfinite(number):
                            numeric_values[column].append(number)
                        else:
                            non_numeric_counts[column] += 1

                    except ValueError:
                        non_numeric_counts[column] += 1

        # 5. Calculate statistical measures
        column_results = {}

        for column in selected_columns:
            values = numeric_values[column]
            numeric_count = len(values)

            if numeric_count == 0:
                column_results[column] = {
                    "numeric_count": 0,
                    "non_numeric_count": non_numeric_counts[column],
                    "missing_count": missing_counts[column],
                    "statistics": None,
                }
                continue

            frequencies = Counter(values)
            highest_frequency = max(frequencies.values())

            mode_values = sorted(
                value
                for value, frequency in frequencies.items()
                if frequency == highest_frequency
            )

            column_statistics = {
                "count": numeric_count,
                "sum": round(sum(values), 4),
                "mean": round(statistics.mean(values), 4),
                "median": round(statistics.median(values), 4),
                "mode_values": mode_values[:10],
                "mode_frequency": highest_frequency,
                "mode_values_truncated": len(mode_values) > 10,
                "minimum": min(values),
                "maximum": max(values),
                "standard_deviation": (
                    round(statistics.stdev(values), 4)
                    if numeric_count >= 2 else None
                ),
                "variance": (
                    round(statistics.variance(values), 4)
                    if numeric_count >= 2 else None
                ),
            }

            column_results[column] = {
                "numeric_count": numeric_count,
                "non_numeric_count": non_numeric_counts[column],
                "missing_count": missing_counts[column],
                "statistics": column_statistics,
            }

        # 6. Prepare analysis results
        results = {
            "dataset_id": dataset.id,
            "dataset_name": dataset.name,
            "total_rows": total_rows,
            "selected_columns": selected_columns,
            "columns": column_results,
        }

        # 7. Save analysis in the database
        analysis = Analysis(
            dataset_id=dataset.id,
            analysis_type="statistical_analysis",
            results=results,
            status="completed",
        )

        db.add(analysis)
        db.commit()
        db.refresh(analysis)

        return {
            "message": "Statistical analysis completed successfully",
            "analysis_id": analysis.id,
            "results": results,
        }

    except HTTPException:
        db.rollback()
        raise

    except (UnicodeDecodeError, csv.Error):
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unable to read CSV file",
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Statistical analysis failed",
        )
