
from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database import Base, engine
from models import Dataset, Analysis
from routers.datasets import router as datasets_router


# Create database tables
Base.metadata.create_all(bind=engine)


# Initialize FastAPI application
app = FastAPI(
    title="InsightFlow API",
    description="AI-powered Data Analytics Platform",
    version="1.0.0"
)

# Register API routers
app.include_router(datasets_router)


# Root endpoint
@app.get("/")
def root():
    return {
        "message": "Welcome to InsightFlow API!",
        "status": "running"
    }


# Health check endpoint
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "InsightFlow"
    }


# Database health check endpoint
@app.get("/db-health")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "connected",
            "database": "insightflow_db"
        }

    except SQLAlchemyError as exc:
        print("DATABASE ERROR:", repr(exc))

        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )
