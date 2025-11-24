import pytest
import sys
import os
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app
from tests.test_config import get_test_session, create_test_tables, drop_test_tables, cleanup_test_db
from models import ExchangeRate
from database import get_db

# Override the database engine for testing
from database import engine, SessionLocal
from tests.test_config import get_test_engine

# Create a function to get a fresh test database for each test
def get_fresh_test_database():
    """Create a fresh temporary file-based database for each test"""
    import tempfile
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    # Create a temporary file for the database
    # This ensures all connections share the same database
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    temp_db.close()
    db_path = temp_db.name

    # Create fresh engine using the temporary file
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False}
    )

    # Create tables on the engine immediately
    from database import Base
    Base.metadata.create_all(bind=engine)

    # Create session local
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    # Store cleanup function on engine for later cleanup
    import os
    engine._temp_db_path = db_path
    engine._cleanup = lambda: os.unlink(db_path) if os.path.exists(db_path) else None

    return engine, SessionLocal

# Create a function to create a test app with fresh database
def create_test_app():
    """Create a test app with fresh database"""
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware

    # Create fresh database
    engine, SessionLocal = get_fresh_test_database()

    # Create test app
    test_app = FastAPI(title="Exchange Rate Tracker Test", version="1.0.0")

    # Store engine reference for cleanup
    test_app.state.test_engine = engine

    # Configure CORS
    test_app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Import and define routes directly instead of copying
    from fastapi import Depends, HTTPException
    from sqlalchemy.orm import Session
    from models import ExchangeRate
    from schemas import ExchangeRateResponse
    from datetime import datetime, timedelta
    from sqlalchemy import func, text

    # Override database dependency
    def override_get_db():
        # Tables are already created on the engine
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    test_app.dependency_overrides[get_db] = override_get_db

    # Define routes directly
    @test_app.get("/", response_model=dict)
    async def root():
        return {"message": "Exchange Rate Tracker API", "version": "1.0.0"}

    @test_app.get("/api/exchange-rates", response_model=list[ExchangeRateResponse])
    async def get_exchange_rates(
        period: str = "1day",
        db: Session = Depends(override_get_db)
    ):
        """Get exchange rates for the specified period"""
        try:
            # Calculate time range
            now = datetime.utcnow()
            from sqlalchemy import func

            if period == "1day":
                start_time = now - timedelta(days=1)
                # For 1 day, return all individual entries
                rates = db.query(ExchangeRate).filter(
                    ExchangeRate.timestamp >= start_time,
                    ExchangeRate.from_currency == "USD",
                    ExchangeRate.to_currency == "PLN"
                ).order_by(ExchangeRate.timestamp.asc()).all()

            elif period in ["1week", "30days"]:
                days = 7 if period == "1week" else 30
                start_time = now - timedelta(days=days)
                # Group by day and calculate average
                daily_averages = db.query(
                    func.date(ExchangeRate.timestamp).label('date'),
                    func.avg(ExchangeRate.rate).label('avg_rate'),
                    func.min(ExchangeRate.timestamp).label('first_timestamp')
                ).filter(
                    ExchangeRate.timestamp >= start_time,
                    ExchangeRate.from_currency == "USD",
                    ExchangeRate.to_currency == "PLN"
                ).group_by(
                    func.date(ExchangeRate.timestamp)
                ).order_by('date').all()

                # Convert to ExchangeRate objects
                rates = []
                for avg in daily_averages:
                    rate = ExchangeRate(
                        id=0,
                        from_currency="USD",
                        to_currency="PLN",
                        rate=float(avg.avg_rate),
                        timestamp=avg.first_timestamp
                    )
                    rates.append(rate)

            elif period in ["3months", "6months", "1year"]:
                days = 90 if period == "3months" else (180 if period == "6months" else 365)
                start_time = now - timedelta(days=days)
                # Group by month and calculate average
                monthly_averages = db.query(
                    func.strftime('%Y-%m', ExchangeRate.timestamp).label('year_month'),
                    func.avg(ExchangeRate.rate).label('avg_rate'),
                    func.min(ExchangeRate.timestamp).label('first_timestamp')
                ).filter(
                    ExchangeRate.timestamp >= start_time,
                    ExchangeRate.from_currency == "USD",
                    ExchangeRate.to_currency == "PLN"
                ).group_by(
                    func.strftime('%Y-%m', ExchangeRate.timestamp)
                ).order_by('year_month').all()

                # Convert to ExchangeRate objects
                rates = []
                for avg in monthly_averages:
                    year, month = map(int, avg.year_month.split('-'))
                    rate = ExchangeRate(
                        id=0,
                        from_currency="USD",
                        to_currency="PLN",
                        rate=float(avg.avg_rate),
                        timestamp=datetime(year, month, 1)
                    )
                    rates.append(rate)

            else:
                raise HTTPException(status_code=400, detail="Invalid period. Use '1day', '1week', '30days', '3months', '6months', or '1year'")

            return rates
        finally:
            pass  # Database session is closed by dependency

    @test_app.get("/api/exchange-rates/latest", response_model=ExchangeRateResponse)
    async def get_latest_exchange_rate(db: Session = Depends(override_get_db)):
        """Get the latest exchange rate"""
        try:
            latest_rate = db.query(ExchangeRate).filter(
                ExchangeRate.from_currency == "USD",
                ExchangeRate.to_currency == "PLN"
            ).order_by(ExchangeRate.timestamp.desc()).first()

            if not latest_rate:
                raise HTTPException(status_code=404, detail="No exchange rates found")

            return latest_rate
        finally:
            pass  # Database session is closed by dependency

    return test_app, SessionLocal

# Disable startup events for testing
import asyncio
from unittest.mock import patch

@pytest.fixture(autouse=True)
def disable_startup_events():
    """Disable startup events that insert data into the database"""
    # With lifespan handlers, we patch the scheduler instead
    with patch('main.scheduler') as mock_scheduler:
        mock_scheduler.start = lambda: None
        mock_scheduler.shutdown = lambda: None
        yield

@pytest.fixture(scope="function")
def test_app_and_session():
    """Create a fresh test app and database session for each test"""
    test_app, SessionLocal = create_test_app()
    yield test_app, SessionLocal

    # Cleanup temporary database file
    import os
    if hasattr(test_app, 'state') and hasattr(test_app.state, 'test_engine'):
        engine = test_app.state.test_engine
        if hasattr(engine, '_cleanup'):
            engine._cleanup()
        # Also close all connections
        engine.dispose()

@pytest.fixture(scope="function")
def test_db(test_app_and_session):
    """Create a fresh test database for each test"""
    _, SessionLocal = test_app_and_session
    db = SessionLocal()

    # Tables are already created on the engine

    yield db

    # Cleanup
    db.close()

@pytest.fixture(scope="function")
def client(test_app_and_session):
    """Create a test client with fresh database"""
    test_app, _ = test_app_and_session
    return TestClient(test_app)

@pytest.fixture
def sample_exchange_rates(test_app_and_session):
    """Create sample exchange rate data for testing"""
    _, SessionLocal = test_app_and_session
    db = SessionLocal()
    try:
        # Tables are already created on the engine
        rates = [
            ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.20,
                timestamp=datetime.utcnow() - timedelta(hours=1)
            ),
            ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.25,
                timestamp=datetime.utcnow() - timedelta(minutes=30)
            ),
            ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.30,
                timestamp=datetime.utcnow()
            )
        ]

        for rate in rates:
            db.add(rate)
        db.commit()

        return rates
    finally:
        db.close()

@pytest.fixture
def sample_weekly_rates(test_app_and_session):
    """Create sample exchange rate data spanning a week for testing"""
    _, SessionLocal = test_app_and_session
    db = SessionLocal()
    try:
        # Tables are already created on the engine
        rates = []
        # Create data for exactly 7 days, ending yesterday to avoid today's data
        base_time = datetime.utcnow() - timedelta(days=8)

        for i in range(7):
            # Create multiple rates per day
            for j in range(3):
                rate = ExchangeRate(
                    from_currency="USD",
                    to_currency="PLN",
                    rate=4.20 + (i * 0.01) + (j * 0.005),  # Varying rates
                    timestamp=base_time + timedelta(days=i, hours=j*8)
                )
                rates.append(rate)
                db.add(rate)

        db.commit()
        return rates
    finally:
        db.close()

@pytest.fixture
def sample_30day_rates(test_app_and_session):
    """Create sample exchange rate data spanning 30 days for testing"""
    _, SessionLocal = test_app_and_session
    db = SessionLocal()
    try:
        rates = []
        # Create data for exactly 30 days
        base_time = datetime.utcnow() - timedelta(days=31)

        for i in range(30):
            # Create multiple rates per day
            for j in range(2):
                rate = ExchangeRate(
                    from_currency="USD",
                    to_currency="PLN",
                    rate=4.20 + (i * 0.01) + (j * 0.005),  # Varying rates
                    timestamp=base_time + timedelta(days=i, hours=j*12)
                )
                rates.append(rate)
                db.add(rate)

        db.commit()
        return rates
    finally:
        db.close()

@pytest.fixture
def sample_monthly_rates(test_app_and_session):
    """Create sample exchange rate data spanning multiple months for testing"""
    _, SessionLocal = test_app_and_session
    db = SessionLocal()
    try:
        rates = []
        # Create data for 4 months (to cover 3months, 6months, 1year tests)
        base_time = datetime.utcnow() - timedelta(days=120)

        # Create data for 4 months
        for month_offset in range(4):
            # Create multiple rates per month (spread across the month)
            for day in range(0, 28, 7):  # Every 7 days
                for hour in [0, 12]:  # Two times per day
                    rate = ExchangeRate(
                        from_currency="USD",
                        to_currency="PLN",
                        rate=4.20 + (month_offset * 0.05) + (day * 0.001),  # Varying rates
                        timestamp=base_time + timedelta(days=month_offset*30 + day, hours=hour)
                    )
                    rates.append(rate)
                    db.add(rate)

        db.commit()
        return rates
    finally:
        db.close()
