
from pathlib import Path

from database import SessionLocal
from models import Dataset
from services.data_quality_service import generate_quality_report
from routers.datasets import get_dataset_file_path


db = SessionLocal()

try:
    dataset = db.query(Dataset).filter(Dataset.id == 9).first()

    if dataset is None:
        raise ValueError("Dataset not found")

    file_path = get_dataset_file_path(dataset)

    report = generate_quality_report(file_path)

    print(report)

finally:
    db.close()
