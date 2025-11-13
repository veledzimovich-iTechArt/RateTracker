import pytest
import sys
import os
from datetime import datetime
from sqlalchemy.orm import Session

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import ExchangeRate
from tests.test_config import get_test_session, create_test_tables, drop_test_tables, cleanup_test_db

class TestExchangeRate:
    """Test cases for ExchangeRate model"""

    def setup_method(self):
        """Setup test database before each test"""
        create_test_tables()
        self.db = get_test_session()

    def teardown_method(self):
        """Cleanup test database after each test"""
        self.db.close()
        drop_test_tables()
        cleanup_test_db()

    def test_create_exchange_rate(self):
        """Test creating an exchange rate record"""
        rate = ExchangeRate(
            from_currency="USD",
            to_currency="PLN",
            rate=4.25,
            timestamp=datetime.utcnow()
        )

        self.db.add(rate)
        self.db.commit()
        self.db.refresh(rate)

        assert rate.id is not None
        assert rate.from_currency == "USD"
        assert rate.to_currency == "PLN"
        assert rate.rate == 4.25
        assert rate.timestamp is not None

    def test_exchange_rate_repr(self):
        """Test the string representation of ExchangeRate"""
        rate = ExchangeRate(
            from_currency="USD",
            to_currency="PLN",
            rate=4.25,
            timestamp=datetime.utcnow()
        )

        repr_str = repr(rate)
        assert "ExchangeRate" in repr_str
        assert "USD" in repr_str
        assert "PLN" in repr_str
        assert "4.25" in repr_str

    def test_exchange_rate_required_fields(self):
        """Test that required fields are enforced"""
        # Test missing from_currency
        with pytest.raises(Exception):
            rate = ExchangeRate(
                to_currency="PLN",
                rate=4.25,
                timestamp=datetime.utcnow()
            )
            self.db.add(rate)
            self.db.commit()

    def test_exchange_rate_float_precision(self):
        """Test that float rates are stored with proper precision"""
        rate = ExchangeRate(
            from_currency="USD",
            to_currency="PLN",
            rate=4.123456789,
            timestamp=datetime.utcnow()
        )

        self.db.add(rate)
        self.db.commit()
        self.db.refresh(rate)

        # SQLite should maintain reasonable precision
        assert abs(rate.rate - 4.123456789) < 0.000001

    def test_multiple_exchange_rates(self):
        """Test storing multiple exchange rates"""
        rates = [
            ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.20,
                timestamp=datetime.utcnow()
            ),
            ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.25,
                timestamp=datetime.utcnow()
            ),
            ExchangeRate(
                from_currency="EUR",
                to_currency="PLN",
                rate=4.65,
                timestamp=datetime.utcnow()
            )
        ]

        for rate in rates:
            self.db.add(rate)
        self.db.commit()

        # Verify all rates were stored
        stored_rates = self.db.query(ExchangeRate).all()
        assert len(stored_rates) == 3

        # Verify specific rates
        usd_rates = self.db.query(ExchangeRate).filter(
            ExchangeRate.from_currency == "USD"
        ).all()
        assert len(usd_rates) == 2

        eur_rates = self.db.query(ExchangeRate).filter(
            ExchangeRate.from_currency == "EUR"
        ).all()
        assert len(eur_rates) == 1
        assert eur_rates[0].rate == 4.65

    def test_exchange_rate_timestamp_indexing(self):
        """Test that timestamps can be queried efficiently"""
        base_time = datetime.utcnow()

        # Create rates with different timestamps
        for i in range(5):
            rate = ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.20 + i * 0.01,
                timestamp=base_time.replace(microsecond=i * 200000)
            )
            self.db.add(rate)
        self.db.commit()

        # Query by timestamp range - use a slightly earlier time to include all records
        query_time = base_time.replace(microsecond=0)
        recent_rates = self.db.query(ExchangeRate).filter(
            ExchangeRate.timestamp >= query_time
        ).order_by(ExchangeRate.timestamp.asc()).all()

        assert len(recent_rates) == 5
        assert recent_rates[0].rate == 4.20
        assert recent_rates[-1].rate == 4.24
