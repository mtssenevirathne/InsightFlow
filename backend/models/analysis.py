
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    JSON
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from database import Base


class Analysis(Base):
    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True, index=True)

    dataset_id = Column(
        Integer,
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    analysis_type = Column(String(100), nullable=False)

    results = Column(JSON, nullable=True)

    status = Column(
        String(50),
        default="completed",
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    # Relationship with Dataset
    dataset = relationship(
        "Dataset",
        back_populates="analyses"
    )
