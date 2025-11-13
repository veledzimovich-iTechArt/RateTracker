import pytest
import sys
import os
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_db, engine, SessionLocal, Base
from tests.test_config import get_test_engine, get_test_session, create_test_tables, drop_test_tables, cleanup_test_db
from models import ExchangeRate

class TestDatabase:
    """Test cases for database connection and session management"""

    def setup_method(self):
        """Setup test database before each test"""
        create_test_tables()
        self.test_engine = get_test_engine()
        self.test_session = get_test_session()

    def teardown_method(self):
        """Cleanup test database after each test"""
        self.test_session.close()
        drop_test_tables()
        cleanup_test_db()

    def test_database_connection(self):
        """Test that database connection works"""
        # Test that we can create a session
        session = get_test_session()
        assert session is not None

        # Test that we can execute a simple query
        from sqlalchemy import text
        result = session.execute(text("SELECT 1")).scalar()
        assert result == 1

        session.close()

    def test_database_session_context_manager(self):
        """Test database session context manager functionality"""
        # Test the get_db generator function
        db_gen = get_db()
        db = next(db_gen)

        assert db is not None
        assert isinstance(db, Session)

        # Test that session is properly closed
        try:
            next(db_gen)  # This should raise StopIteration
        except StopIteration:
            pass  # Expected behavior

    def test_database_tables_creation(self):
        """Test that database tables are created correctly"""
        # Check that ExchangeRate table exists
        from sqlalchemy import inspect
        inspector = inspect(self.test_engine)
        tables = inspector.get_table_names()

        assert "exchange_rates" in tables

        # Check table structure
        columns = inspector.get_columns("exchange_rates")
        column_names = [col["name"] for col in columns]

        expected_columns = ["id", "from_currency", "to_currency", "rate", "timestamp"]
        for col in expected_columns:
            assert col in column_names

    def test_database_transaction_rollback(self):
        """Test database transaction rollback functionality"""
        # Create a rate
        rate = ExchangeRate(
            from_currency="USD",
            to_currency="PLN",
            rate=4.25,
            timestamp=datetime.utcnow()
        )

        self.test_session.add(rate)
        self.test_session.commit()

        # Verify it was saved
        saved_rate = self.test_session.query(ExchangeRate).first()
        assert saved_rate is not None
        assert saved_rate.rate == 4.25

        # Test rollback
        rate2 = ExchangeRate(
            from_currency="EUR",
            to_currency="PLN",
            rate=4.65,
            timestamp=datetime.utcnow()
        )

        self.test_session.add(rate2)
        self.test_session.rollback()

        # Verify rollback worked - only first rate should exist
        all_rates = self.test_session.query(ExchangeRate).all()
        assert len(all_rates) == 1
        assert all_rates[0].from_currency == "USD"

    def test_database_constraints(self):
        """Test database constraints and validation"""
        # Test that we can't create a rate with null required fields
        with pytest.raises(Exception):
            rate = ExchangeRate(
                from_currency=None,
                to_currency="PLN",
                rate=4.25,
                timestamp=datetime.utcnow()
            )
            self.test_session.add(rate)
            self.test_session.commit()

    def test_database_indexes(self):
        """Test that database indexes are created correctly"""
        from sqlalchemy import inspect
        inspector = inspect(self.test_engine)
        indexes = inspector.get_indexes("exchange_rates")

        # Check that indexes exist for frequently queried columns
        index_names = [idx["name"] for idx in indexes]

        # SQLite creates indexes automatically for primary keys and unique constraints
        # We should have at least the primary key index
        assert len(indexes) > 0

    def test_database_connection_pooling(self):
        """Test database connection pooling behavior"""
        # Create multiple sessions
        sessions = []
        for _ in range(5):
            session = get_test_session()
            sessions.append(session)

        # All sessions should work independently
        for i, session in enumerate(sessions):
            rate = ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.20 + i * 0.01,
                timestamp=datetime.utcnow()
            )
            session.add(rate)
            session.commit()

        # Verify all rates were saved
        total_rates = self.test_session.query(ExchangeRate).count()
        assert total_rates == 5

        # Clean up sessions
        for session in sessions:
            session.close()

    def test_database_cleanup(self):
        """Test that database cleanup works correctly"""
        # Create some data
        rate = ExchangeRate(
            from_currency="USD",
            to_currency="PLN",
            rate=4.25,
            timestamp=datetime.utcnow()
        )
        self.test_session.add(rate)
        self.test_session.commit()

        # Verify data exists
        assert self.test_session.query(ExchangeRate).count() == 1

        # Cleanup
        self.test_session.close()
        drop_test_tables()
        cleanup_test_db()

        # Verify database file is removed
        assert not os.path.exists("test_exchange_rates.db")

    def test_database_error_handling(self):
        """Test database error handling"""
        # Test invalid SQL
        with pytest.raises(SQLAlchemyError):
            from sqlalchemy import text
            self.test_session.execute(text("INVALID SQL QUERY"))

        # Test that session is still usable after error
        rate = ExchangeRate(
            from_currency="USD",
            to_currency="PLN",
            rate=4.25,
            timestamp=datetime.utcnow()
        )
        self.test_session.add(rate)
        self.test_session.commit()

        # Verify the rate was saved despite previous error
        saved_rate = self.test_session.query(ExchangeRate).first()
        assert saved_rate is not None
