import pytest
import sys
import os
from datetime import datetime
from pydantic import ValidationError

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from schemas import ExchangeRateBase, ExchangeRateCreate, ExchangeRateResponse

class TestExchangeRateSchemas:
    """Test cases for Pydantic schemas"""

    def test_exchange_rate_base_valid(self):
        """Test ExchangeRateBase with valid data"""
        data = {
            "from_currency": "USD",
            "to_currency": "PLN",
            "rate": 4.25
        }

        rate = ExchangeRateBase(**data)

        assert rate.from_currency == "USD"
        assert rate.to_currency == "PLN"
        assert rate.rate == 4.25

    def test_exchange_rate_base_invalid_currency(self):
        """Test ExchangeRateBase with invalid currency codes"""
        # Test empty currency
        with pytest.raises(ValidationError):
            ExchangeRateBase(
                from_currency="",
                to_currency="PLN",
                rate=4.25
            )

        # Test too long currency code
        with pytest.raises(ValidationError):
            ExchangeRateBase(
                from_currency="USDD",
                to_currency="PLN",
                rate=4.25
            )

    def test_exchange_rate_base_invalid_rate(self):
        """Test ExchangeRateBase with invalid rate values"""
        # Test negative rate
        with pytest.raises(ValidationError):
            ExchangeRateBase(
                from_currency="USD",
                to_currency="PLN",
                rate=-4.25
            )

        # Test zero rate
        with pytest.raises(ValidationError):
            ExchangeRateBase(
                from_currency="USD",
                to_currency="PLN",
                rate=0
            )

        # Test non-numeric rate
        with pytest.raises(ValidationError):
            ExchangeRateBase(
                from_currency="USD",
                to_currency="PLN",
                rate="invalid"
            )

    def test_exchange_rate_create_valid(self):
        """Test ExchangeRateCreate with valid data"""
        data = {
            "from_currency": "USD",
            "to_currency": "PLN",
            "rate": 4.25
        }

        rate = ExchangeRateCreate(**data)

        assert rate.from_currency == "USD"
        assert rate.to_currency == "PLN"
        assert rate.rate == 4.25

    def test_exchange_rate_create_inheritance(self):
        """Test that ExchangeRateCreate inherits from ExchangeRateBase"""
        data = {
            "from_currency": "EUR",
            "to_currency": "PLN",
            "rate": 4.65
        }

        rate = ExchangeRateCreate(**data)

        # Should have same fields as base
        assert hasattr(rate, 'from_currency')
        assert hasattr(rate, 'to_currency')
        assert hasattr(rate, 'rate')

        assert rate.from_currency == "EUR"
        assert rate.to_currency == "PLN"
        assert rate.rate == 4.65

    def test_exchange_rate_response_valid(self):
        """Test ExchangeRateResponse with valid data"""
        timestamp = datetime.utcnow()
        data = {
            "id": 1,
            "from_currency": "USD",
            "to_currency": "PLN",
            "rate": 4.25,
            "timestamp": timestamp
        }

        rate = ExchangeRateResponse(**data)

        assert rate.id == 1
        assert rate.from_currency == "USD"
        assert rate.to_currency == "PLN"
        assert rate.rate == 4.25
        assert rate.timestamp == timestamp

    def test_exchange_rate_response_missing_id(self):
        """Test ExchangeRateResponse with missing required id"""
        with pytest.raises(ValidationError):
            ExchangeRateResponse(
                from_currency="USD",
                to_currency="PLN",
                rate=4.25,
                timestamp=datetime.utcnow()
            )

    def test_exchange_rate_response_missing_timestamp(self):
        """Test ExchangeRateResponse with missing required timestamp"""
        with pytest.raises(ValidationError):
            ExchangeRateResponse(
                id=1,
                from_currency="USD",
                to_currency="PLN",
                rate=4.25
            )

    def test_exchange_rate_response_invalid_id(self):
        """Test ExchangeRateResponse with invalid id type"""
        with pytest.raises(ValidationError):
            ExchangeRateResponse(
                id="invalid",
                from_currency="USD",
                to_currency="PLN",
                rate=4.25,
                timestamp=datetime.utcnow()
            )

    def test_exchange_rate_response_from_attributes(self):
        """Test ExchangeRateResponse from_attributes configuration"""
        # This tests the Config.from_attributes = True setting
        # by creating a mock object with attributes
        class MockExchangeRate:
            def __init__(self):
                self.id = 1
                self.from_currency = "USD"
                self.to_currency = "PLN"
                self.rate = 4.25
                self.timestamp = datetime.utcnow()

        mock_rate = MockExchangeRate()
        response = ExchangeRateResponse.model_validate(mock_rate)

        assert response.id == 1
        assert response.from_currency == "USD"
        assert response.to_currency == "PLN"
        assert response.rate == 4.25
        assert response.timestamp == mock_rate.timestamp

    def test_schema_serialization(self):
        """Test schema serialization to dict"""
        timestamp = datetime.utcnow()
        data = {
            "id": 1,
            "from_currency": "USD",
            "to_currency": "PLN",
            "rate": 4.25,
            "timestamp": timestamp
        }

        rate = ExchangeRateResponse(**data)
        serialized = rate.model_dump()

        assert serialized["id"] == 1
        assert serialized["from_currency"] == "USD"
        assert serialized["to_currency"] == "PLN"
        assert serialized["rate"] == 4.25
        # Timestamp is serialized to ISO format string by field_serializer
        assert isinstance(serialized["timestamp"], str)
        assert serialized["timestamp"].endswith("Z") or "T" in serialized["timestamp"]

    def test_schema_json_serialization(self):
        """Test schema JSON serialization"""
        timestamp = datetime.utcnow()
        data = {
            "id": 1,
            "from_currency": "USD",
            "to_currency": "PLN",
            "rate": 4.25,
            "timestamp": timestamp
        }

        rate = ExchangeRateResponse(**data)
        json_str = rate.model_dump_json()

        assert '"id":1' in json_str
        assert '"from_currency":"USD"' in json_str
        assert '"to_currency":"PLN"' in json_str
        assert '"rate":4.25' in json_str

    def test_currency_code_validation(self):
        """Test currency code validation with various inputs"""
        # Test valid 3-letter currency codes
        valid_currencies = ["USD", "EUR", "PLN", "GBP", "JPY"]

        for currency in valid_currencies:
            rate = ExchangeRateBase(
                from_currency=currency,
                to_currency="PLN",
                rate=4.25
            )
            assert rate.from_currency == currency

        # Test invalid currency codes
        invalid_currencies = ["", "US", "USDD", "123", "usd"]

        for currency in invalid_currencies:
            with pytest.raises(ValidationError):
                ExchangeRateBase(
                    from_currency=currency,
                    to_currency="PLN",
                    rate=4.25
                )

    def test_rate_precision(self):
        """Test rate precision handling"""
        # Test various decimal precisions
        rates = [4.25, 4.123456789, 0.0001, 999.999]

        for rate_value in rates:
            rate = ExchangeRateBase(
                from_currency="USD",
                to_currency="PLN",
                rate=rate_value
            )
            assert rate.rate == rate_value
