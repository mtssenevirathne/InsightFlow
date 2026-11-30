
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database import engine
from routers.datasets import router as datasets_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Application startup
    yield

    # Application shutdown
    engine.dispose()


# Initialize FastAPI application
app = FastAPI(
    title="InsightFlow API",
    description="Advanced Data Profiling, Cleaning and Analytics Platform",
    version="1.1.0",
    lifespan=lifespan
)


# Register API routers
app.include_router(datasets_router)


# Root endpoint
@app.get("/")
def root():
    return {
        "message": "Welcome to InsightFlow API!",
        "application": "InsightFlow",
        "status": "running",
        "version": "1.1.0"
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

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )
