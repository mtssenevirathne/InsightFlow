
from sqlalchemy import Column, Integer, String, DateTime, BigInteger
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from database import Base


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(255), nullable=False)

    description = Column(String(500), nullable=True)

    file_name = Column(String(255), nullable=False)

    file_path = Column(String(500), nullable=False)

    file_size = Column(BigInteger, nullable=False)

    file_type = Column(String(50), nullable=False)

    row_count = Column(Integer, nullable=True)

    column_count = Column(Integer, nullable=True)

    status = Column(
        String(50),
        default="uploaded",
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    # Relationship with Analysis
    analyses = relationship(
        "Analysis",
        back_populates="dataset",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
