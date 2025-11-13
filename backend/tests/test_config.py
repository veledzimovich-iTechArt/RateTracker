import os
import sys
import tempfile
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import Base

# Test database configuration - use file-based database for persistence
TEST_DATABASE_URL = "sqlite:///./tests/test_exchange_rates.db"

def get_test_engine():
    """Create a test database engine"""
    return create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False}
    )

def get_test_session():
    """Create a test database session"""
    engine = get_test_engine()
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return TestingSessionLocal()

def create_test_tables():
    """Create all tables in the test database"""
    engine = get_test_engine()
    Base.metadata.create_all(bind=engine)

def drop_test_tables():
    """Drop all tables from the test database"""
    engine = get_test_engine()
    Base.metadata.drop_all(bind=engine)

def cleanup_test_db():
    """Remove the test database file"""
    if os.path.exists("tests/test_exchange_rates.db"):
        os.remove("tests/test_exchange_rates.db")
