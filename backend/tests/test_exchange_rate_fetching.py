import pytest
import sys
import os
from unittest.mock import patch, AsyncMock, MagicMock
from datetime import datetime
import httpx

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import fetch_exchange_rate
from models import ExchangeRate
from tests.test_config import get_test_session, create_test_tables, drop_test_tables, cleanup_test_db

class TestExchangeRateFetching:
    """Test cases for exchange rate fetching functionality"""

    def setup_method(self):
        """Setup test database before each test"""
        create_test_tables()
        self.test_db = get_test_session()

    def teardown_method(self):
        """Cleanup test database after each test"""
        self.test_db.close()
        drop_test_tables()
        cleanup_test_db()

    @pytest.mark.asyncio
    async def test_fetch_exchange_rate_success(self):
        """Test successful exchange rate fetching"""
        # Mock the API response
        mock_response_data = {
            "rates": {
                "PLN": 4.25,
                "EUR": 0.92,
                "GBP": 0.79
            }
        }

        with patch('main.httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = mock_response_data

            mock_client.return_value.__aenter__.return_value.get.return_value = mock_response

            # Mock the database session
            with patch('main.get_db') as mock_get_db:
                mock_db = MagicMock()
                mock_get_db.return_value.__next__.return_value = mock_db

                await fetch_exchange_rate()

                # Verify API was called
                mock_client.return_value.__aenter__.return_value.get.assert_called_once_with(
                    "https://api.exchangerate-api.com/v4/latest/USD"
                )

                # Verify database operations
                mock_db.add.assert_called_once()
                mock_db.commit.assert_called_once()
                mock_db.close.assert_called_once()

                # Verify the exchange rate object
                added_rate = mock_db.add.call_args[0][0]
                assert isinstance(added_rate, ExchangeRate)
                assert added_rate.from_currency == "USD"
                assert added_rate.to_currency == "PLN"
                assert added_rate.rate == 4.25

    @pytest.mark.asyncio
    async def test_fetch_exchange_rate_api_failure(self):
        """Test exchange rate fetching when API fails"""
        with patch('main.httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 500

            mock_client.return_value.__aenter__.return_value.get.return_value = mock_response

            # Mock the database session
            with patch('main.get_db') as mock_get_db:
                mock_db = MagicMock()
                mock_get_db.return_value.__next__.return_value = mock_db

                await fetch_exchange_rate()

                # Verify API was called
                mock_client.return_value.__aenter__.return_value.get.assert_called_once()

                # Verify no database operations occurred
                mock_db.add.assert_not_called()
                mock_db.commit.assert_not_called()
                # Database session is not closed in error scenarios
                mock_db.close.assert_not_called()

    @pytest.mark.asyncio
    async def test_fetch_exchange_rate_missing_pln(self):
        """Test exchange rate fetching when PLN rate is missing"""
        mock_response_data = {
            "rates": {
                "EUR": 0.92,
                "GBP": 0.79
                # PLN is missing
            }
        }

        with patch('main.httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = mock_response_data

            mock_client.return_value.__aenter__.return_value.get.return_value = mock_response

            # Mock the database session
            with patch('main.get_db') as mock_get_db:
                mock_db = MagicMock()
                mock_get_db.return_value.__next__.return_value = mock_db

                await fetch_exchange_rate()

                # Verify API was called
                mock_client.return_value.__aenter__.return_value.get.assert_called_once()

                # Verify no database operations occurred
                mock_db.add.assert_not_called()
                mock_db.commit.assert_not_called()
                # Database session is not closed in error scenarios
                mock_db.close.assert_not_called()

    @pytest.mark.asyncio
    async def test_fetch_exchange_rate_network_error(self):
        """Test exchange rate fetching when network error occurs"""
        with patch('main.httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.get.side_effect = httpx.RequestError("Network error")

            # Mock the database session
            with patch('main.get_db') as mock_get_db:
                mock_db = MagicMock()
                mock_get_db.return_value.__next__.return_value = mock_db

                await fetch_exchange_rate()

                # Verify API was called
                mock_client.return_value.__aenter__.return_value.get.assert_called_once()

                # Verify no database operations occurred
                mock_db.add.assert_not_called()
                mock_db.commit.assert_not_called()
                # Database session is not closed in error scenarios
                mock_db.close.assert_not_called()

    @pytest.mark.asyncio
    async def test_fetch_exchange_rate_database_error(self):
        """Test exchange rate fetching when database error occurs"""
        mock_response_data = {
            "rates": {
                "PLN": 4.25
            }
        }

        with patch('main.httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = mock_response_data

            mock_client.return_value.__aenter__.return_value.get.return_value = mock_response

            # Mock the database session to raise an error
            with patch('main.get_db') as mock_get_db:
                mock_db = MagicMock()
                mock_db.add.side_effect = Exception("Database error")
                mock_get_db.return_value.__next__.return_value = mock_db

                await fetch_exchange_rate()

                # Verify API was called
                mock_client.return_value.__aenter__.return_value.get.assert_called_once()

                # Verify database operations were attempted
                mock_db.add.assert_called_once()
                mock_db.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_fetch_exchange_rate_invalid_json(self):
        """Test exchange rate fetching when API returns invalid JSON"""
        with patch('main.httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.side_effect = ValueError("Invalid JSON")

            mock_client.return_value.__aenter__.return_value.get.return_value = mock_response

            # Mock the database session
            with patch('main.get_db') as mock_get_db:
                mock_db = MagicMock()
                mock_get_db.return_value.__next__.return_value = mock_db

                await fetch_exchange_rate()

                # Verify API was called
                mock_client.return_value.__aenter__.return_value.get.assert_called_once()

                # Verify no database operations occurred
                mock_db.add.assert_not_called()
                mock_db.commit.assert_not_called()
                # Database session is not closed in error scenarios
                mock_db.close.assert_not_called()

    def test_fetch_exchange_rate_integration(self):
        """Test exchange rate fetching with real database (integration test)"""
        # This test uses the actual database to verify the full flow
        # We'll mock only the external API call

        mock_response_data = {
            "rates": {
                "PLN": 4.25
            }
        }

        with patch('main.httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = mock_response_data

            mock_client.return_value.__aenter__.return_value.get.return_value = mock_response

            # Mock get_db to return our test database
            with patch('main.get_db') as mock_get_db:
                def mock_db_generator():
                    yield self.test_db

                mock_get_db.return_value = mock_db_generator()

                # Run the function
                import asyncio
                asyncio.run(fetch_exchange_rate())

                # Verify the rate was stored in the database
                stored_rate = self.test_db.query(ExchangeRate).first()
                assert stored_rate is not None
                assert stored_rate.from_currency == "USD"
                assert stored_rate.to_currency == "PLN"
                assert stored_rate.rate == 4.25
                assert stored_rate.timestamp is not None

    @pytest.mark.asyncio
    async def test_fetch_exchange_rate_timestamp_accuracy(self):
        """Test that timestamps are set correctly when fetching rates"""
        mock_response_data = {
            "rates": {
                "PLN": 4.25
            }
        }

        with patch('main.httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = mock_response_data

            mock_client.return_value.__aenter__.return_value.get.return_value = mock_response

            # Mock the database session
            with patch('main.get_db') as mock_get_db:
                mock_db = MagicMock()
                mock_get_db.return_value.__next__.return_value = mock_db

                before_call = datetime.utcnow()
                await fetch_exchange_rate()
                after_call = datetime.utcnow()

                # Verify the timestamp is within the expected range
                added_rate = mock_db.add.call_args[0][0]
                assert before_call <= added_rate.timestamp <= after_call

    @pytest.mark.asyncio
    async def test_fetch_exchange_rate_multiple_calls(self):
        """Test multiple calls to fetch_exchange_rate"""
        mock_response_data = {
            "rates": {
                "PLN": 4.25
            }
        }

        with patch('main.httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = mock_response_data

            mock_client.return_value.__aenter__.return_value.get.return_value = mock_response

            # Mock the database session
            with patch('main.get_db') as mock_get_db:
                mock_db = MagicMock()
                mock_get_db.return_value.__next__.return_value = mock_db

                # Call the function multiple times
                await fetch_exchange_rate()
                await fetch_exchange_rate()
                await fetch_exchange_rate()

                # Verify API was called multiple times
                assert mock_client.return_value.__aenter__.return_value.get.call_count == 3

                # Verify database operations occurred multiple times
                assert mock_db.add.call_count == 3
                assert mock_db.commit.call_count == 3
                assert mock_db.close.call_count == 3
