from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from typing import Optional
import os
from dotenv import load_dotenv

load_dotenv()

# Detect if running on AWS Lambda
IS_AWS = os.getenv("AWS_LAMBDA_FUNCTION_NAME") is not None or os.getenv("AWS_EXECUTION_ENV") is not None

# Database configuration
if IS_AWS:
    # Use DynamoDB for AWS Lambda
    DATABASE_URL: Optional[str] = None  # DynamoDB doesn't use SQLAlchemy
    USE_DYNAMODB = True
    engine: Optional[object] = None
    SessionLocal: Optional[sessionmaker] = None
else:
    # Use SQLite for local development
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./exchange_rates.db")
    USE_DYNAMODB = False

    # For SQLite (development)
    if DATABASE_URL and DATABASE_URL.startswith("sqlite"):
        engine = create_engine(
            DATABASE_URL,
            connect_args={"check_same_thread": False}
        )
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    else:
        # For other databases (e.g., PostgreSQL)
        engine = create_engine(DATABASE_URL) if DATABASE_URL else None
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine) if engine else None

Base = declarative_base()

def get_db():
    """Dependency to get database session"""
    if USE_DYNAMODB:
        # Return None for DynamoDB - we'll handle it differently in models
        yield None
    else:
        if SessionLocal is None:
            raise RuntimeError("Database not configured. SessionLocal is None.")
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
