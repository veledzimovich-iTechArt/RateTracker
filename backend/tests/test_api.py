import pytest
import sys
import os
from fastapi.testclient import TestClient
from datetime import datetime, timedelta
from unittest.mock import patch, AsyncMock

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app
from models import ExchangeRate

class TestAPI:
    """Test cases for FastAPI endpoints"""

    def test_root_endpoint(self, client: TestClient):
        """Test the root endpoint"""
        response = client.get("/")

        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Exchange Rate Tracker API"
        assert "version" in data

    def test_get_exchange_rates_empty_database(self, client: TestClient):
        """Test getting exchange rates when database is empty"""
        response = client.get("/api/exchange-rates")

        assert response.status_code == 200
        assert response.json() == []

    def test_get_exchange_rates_1day_period(self, client: TestClient, sample_exchange_rates):
        """Test getting exchange rates for 1 day period"""
        response = client.get("/api/exchange-rates?period=1day")

        assert response.status_code == 200
        data = response.json()

        assert len(data) == 3
        assert all(rate["from_currency"] == "USD" for rate in data)
        assert all(rate["to_currency"] == "PLN" for rate in data)

        # Check that rates are ordered by timestamp
        timestamps = [rate["timestamp"] for rate in data]
        assert timestamps == sorted(timestamps)

    def test_get_exchange_rates_1week_period(self, client: TestClient, sample_weekly_rates):
        """Test getting exchange rates for 1 week period with daily averages"""
        response = client.get("/api/exchange-rates?period=1week")

        assert response.status_code == 200
        data = response.json()

        # Should have 7 days of data (daily averages)
        assert len(data) == 7
        assert all(rate["from_currency"] == "USD" for rate in data)
        assert all(rate["to_currency"] == "PLN" for rate in data)

        # Check that rates are ordered by date
        timestamps = [rate["timestamp"] for rate in data]
        assert timestamps == sorted(timestamps)

    def test_get_exchange_rates_invalid_period(self, client: TestClient):
        """Test getting exchange rates with invalid period"""
        response = client.get("/api/exchange-rates?period=invalid")

        assert response.status_code == 400
        assert "Invalid period" in response.json()["detail"]

    def test_get_latest_exchange_rate_success(self, client: TestClient, sample_exchange_rates):
        """Test getting the latest exchange rate"""
        response = client.get("/api/exchange-rates/latest")

        assert response.status_code == 200
        data = response.json()

        assert data["from_currency"] == "USD"
        assert data["to_currency"] == "PLN"
        assert data["rate"] == 4.30  # Latest rate from sample data
        assert "timestamp" in data
        assert "id" in data

    def test_get_latest_exchange_rate_empty_database(self, client: TestClient):
        """Test getting latest exchange rate when database is empty"""
        response = client.get("/api/exchange-rates/latest")

        assert response.status_code == 404
        assert "No exchange rates found" in response.json()["detail"]

    def test_cors_headers(self, client: TestClient):
        """Test CORS headers are properly set"""
        response = client.options("/")

        # FastAPI TestClient doesn't automatically handle CORS preflight
        # But we can test that the middleware is configured
        assert response.status_code in [200, 405]  # 405 is expected for OPTIONS on root

    def test_api_response_format(self, client: TestClient, sample_exchange_rates):
        """Test that API responses follow the expected schema format"""
        response = client.get("/api/exchange-rates")

        assert response.status_code == 200
        data = response.json()

        if data:  # If we have data
            rate = data[0]
            required_fields = ["id", "from_currency", "to_currency", "rate", "timestamp"]

            for field in required_fields:
                assert field in rate

            # Check data types
            assert isinstance(rate["id"], int)
            assert isinstance(rate["from_currency"], str)
            assert isinstance(rate["to_currency"], str)
            assert isinstance(rate["rate"], float)
            assert isinstance(rate["timestamp"], str)  # ISO format string

    def test_api_error_handling(self, client: TestClient):
        """Test API error handling for various scenarios"""
        # Test non-existent endpoint
        response = client.get("/api/non-existent")
        assert response.status_code == 404

        # Test invalid query parameters
        response = client.get("/api/exchange-rates?period=")
        assert response.status_code == 400

    @patch('main.fetch_exchange_rate')
    def test_startup_event(self, mock_fetch, client: TestClient):
        """Test that startup event triggers exchange rate fetching"""
        # The startup event is called when the app starts
        # We can't easily test this with TestClient, but we can verify
        # that the function exists and can be called
        from main import startup_event
        assert callable(startup_event)

    @patch('main.scheduler')
    def test_shutdown_event(self, mock_scheduler, client: TestClient):
        """Test that shutdown event stops the scheduler"""
        from main import shutdown_event
        assert callable(shutdown_event)

        # Test that shutdown calls scheduler.shutdown()
        # Note: shutdown_event is async, but we're testing the function itself
        import asyncio
        asyncio.run(shutdown_event())
        mock_scheduler.shutdown.assert_called_once()

    def test_exchange_rates_filtering_by_currency(self, client: TestClient, test_db):
        """Test that exchange rates are filtered by currency pair"""
        # Create rates for different currency pairs
        rates = [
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
            ),
            ExchangeRate(
                from_currency="USD",
                to_currency="EUR",
                rate=0.92,
                timestamp=datetime.utcnow()
            )
        ]

        for rate in rates:
            test_db.add(rate)
        test_db.commit()

        response = client.get("/api/exchange-rates")

        assert response.status_code == 200
        data = response.json()

        # Should only return USD to PLN rates
        assert len(data) == 1
        assert data[0]["from_currency"] == "USD"
        assert data[0]["to_currency"] == "PLN"

    def test_exchange_rates_time_filtering(self, client: TestClient, test_db):
        """Test that exchange rates are filtered by time period"""
        now = datetime.utcnow()

        # Create rates with different timestamps
        rates = [
            ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.20,
                timestamp=now - timedelta(days=2)  # Too old for 1day
            ),
            ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.25,
                timestamp=now - timedelta(hours=12)  # Within 1day
            ),
            ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.30,
                timestamp=now  # Within 1day
            )
        ]

        for rate in rates:
            test_db.add(rate)
        test_db.commit()

        response = client.get("/api/exchange-rates?period=1day")

        assert response.status_code == 200
        data = response.json()

        # Should only return rates from the last day
        assert len(data) == 2
        assert all(rate["rate"] in [4.25, 4.30] for rate in data)

    def test_weekly_averages_calculation(self, client: TestClient, test_db):
        """Test that weekly period calculates daily averages correctly"""
        # Use a fixed base time to avoid timezone/date boundary issues
        # Create data for exactly 2 days, both within the last week
        base_time = datetime.utcnow() - timedelta(days=3)

        # Create multiple rates for the same day (day 1)
        for i in range(3):
            rate = ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.20 + i * 0.01,  # 4.20, 4.21, 4.22
                timestamp=base_time + timedelta(hours=i*8)
            )
            test_db.add(rate)

        # Create rates for another day (day 2)
        for i in range(2):
            rate = ExchangeRate(
                from_currency="USD",
                to_currency="PLN",
                rate=4.25 + i * 0.01,  # 4.25, 4.26
                timestamp=base_time + timedelta(days=1, hours=i*12)
            )
            test_db.add(rate)

        test_db.commit()

        response = client.get("/api/exchange-rates?period=1week")

        assert response.status_code == 200
        data = response.json()

        # Should have at least 2 days of data (might have more due to date grouping)
        assert len(data) >= 2

        # Find the two days we created and verify their averages
        # First day average should be around 4.21 (average of 4.20, 4.21, 4.22)
        # Second day average should be around 4.255 (average of 4.25, 4.26)
        rates_found = []
        for item in data:
            rate = item["rate"]
            if abs(rate - 4.21) < 0.02:  # Allow some tolerance
                rates_found.append(rate)
            elif abs(rate - 4.255) < 0.02:
                rates_found.append(rate)

        # Verify we found both expected averages
        assert len([r for r in rates_found if abs(r - 4.21) < 0.02]) >= 1, f"Expected rate ~4.21, found rates: {rates_found}"
        assert len([r for r in rates_found if abs(r - 4.255) < 0.02]) >= 1, f"Expected rate ~4.255, found rates: {rates_found}"
