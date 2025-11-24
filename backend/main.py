from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List
from decimal import Decimal
from contextlib import asynccontextmanager
import httpx
import asyncio
import os
from database import get_db, engine, USE_DYNAMODB, IS_AWS
from models import Base, ExchangeRate
from schemas import ExchangeRateResponse, ExchangeRateCreate

# Only initialize scheduler for local development
if not IS_AWS:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger
    scheduler = AsyncIOScheduler(timezone='UTC')
else:
    scheduler = None

# Create database tables only for SQLite
if not USE_DYNAMODB and engine:
    Base.metadata.create_all(bind=engine)

# Get allowed origins from environment or default to localhost
# For AWS, allow all origins (or specify S3 website URL)
if IS_AWS:
    ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")
else:
    ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")

# Lifespan event handler for startup and shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events"""
    # Startup
    if not IS_AWS and scheduler:
        scheduler.add_job(
            fetch_exchange_rate,
            trigger=CronTrigger(hour='0,6,12,18', minute=0, timezone='UTC'),
            id="fetch_exchange_rate",
            name="Fetch USD to PLN exchange rate at 00:00, 06:00, 12:00, 18:00 UTC",
            replace_existing=True
        )
        scheduler.start()

    yield

    # Shutdown
    if not IS_AWS and scheduler:
        scheduler.shutdown()

app = FastAPI(title="Exchange Rate Tracker", version="1.0.0", lifespan=lifespan)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

async def fetch_exchange_rate():
    """Fetch USD to PLN exchange rate from free API"""
    try:
        # Using exchangerate-api.com (free tier allows 1500 requests/month)
        async with httpx.AsyncClient() as client:
            response = await client.get("https://api.exchangerate-api.com/v4/latest/USD")
            data = response.json()

            if response.status_code == 200 and "rates" in data:
                pln_rate = data["rates"].get("PLN")
                if pln_rate:
                    timestamp = datetime.utcnow()

                    if USE_DYNAMODB:
                        # Store in DynamoDB
                        from dynamodb_client import store_exchange_rate
                        store_exchange_rate("USD", "PLN", pln_rate, timestamp)
                        print(f"Stored exchange rate in DynamoDB: 1 USD = {pln_rate} PLN")
                    else:
                        # Store in SQLite
                        db = next(get_db())
                        try:
                            exchange_rate = ExchangeRate(
                                from_currency="USD",
                                to_currency="PLN",
                                rate=pln_rate,
                                timestamp=timestamp
                            )
                            db.add(exchange_rate)
                            db.commit()
                            print(f"Stored exchange rate: 1 USD = {pln_rate} PLN")
                        finally:
                            db.close()
                else:
                    print("PLN rate not found in response")
            else:
                print(f"API request failed: {response.status_code}")
    except Exception as e:
        print(f"Error fetching exchange rate: {e}")

# Scheduler lifecycle is now handled in the lifespan context manager above

@app.get("/")
async def root():
    return {"message": "Exchange Rate Tracker API"}

@app.get("/api/exchange-rates", response_model=List[ExchangeRateResponse])
async def get_exchange_rates(period: str = "1day"):  # 1day, 1week, 30days, 3months, 6months, 1year
    """Get exchange rates for the specified period"""
    # Calculate time range
    now = datetime.utcnow()

    if USE_DYNAMODB:
        # Use DynamoDB
        from dynamodb_client import get_exchange_rates
        from collections import defaultdict

        if period == "1day":
            start_timestamp = int((now - timedelta(days=1)).timestamp())
        elif period == "1week":
            start_timestamp = int((now - timedelta(weeks=1)).timestamp())
        elif period == "30days":
            start_timestamp = int((now - timedelta(days=30)).timestamp())
        elif period == "3months":
            start_timestamp = int((now - timedelta(days=90)).timestamp())
        elif period == "6months":
            start_timestamp = int((now - timedelta(days=180)).timestamp())
        elif period == "1year":
            start_timestamp = int((now - timedelta(days=365)).timestamp())
        else:
            raise HTTPException(status_code=400, detail="Invalid period. Use '1day', '1week', '30days', '3months', '6months', or '1year'")

        items = get_exchange_rates("USD", "PLN", start_timestamp)

        # Convert DynamoDB items to ExchangeRateResponse format
        rates = []
        if period == "1day":
            # Return all individual entries
            for item in items:
                # Handle Decimal type for rate
                rate_value = item['rate']
                if isinstance(rate_value, Decimal):
                    rate_value = float(rate_value)
                else:
                    rate_value = float(rate_value)

                rate = ExchangeRate(
                    id=int(item['id'].replace('-', '').replace(' ', ''), 16) % 2147483647,  # Convert UUID to int
                    from_currency=item['from_currency'],
                    to_currency=item['to_currency'],
                    rate=rate_value,
                    timestamp=datetime.fromtimestamp(int(item['timestamp']))
                )
                rates.append(rate)
        elif period in ["1week", "30days"]:
            # Group by day and calculate daily averages
            daily_rates = defaultdict(list)
            for item in items:
                dt = datetime.fromtimestamp(int(item['timestamp']))
                day_key = dt.date()
                # Handle Decimal type for rate
                rate_value = item['rate']
                if isinstance(rate_value, Decimal):
                    rate_value = float(rate_value)
                else:
                    rate_value = float(rate_value)
                daily_rates[day_key].append(rate_value)

            for day, day_rates in sorted(daily_rates.items()):
                avg_rate = sum(day_rates) / len(day_rates)
                rate = ExchangeRate(
                    id=0,
                    from_currency="USD",
                    to_currency="PLN",
                    rate=avg_rate,
                    timestamp=datetime.combine(day, datetime.min.time())
                )
                rates.append(rate)
        elif period in ["3months", "6months", "1year"]:
            # Group by month and calculate monthly averages
            monthly_rates = defaultdict(list)
            for item in items:
                dt = datetime.fromtimestamp(int(item['timestamp']))
                # Use year-month as key for grouping
                month_key = (dt.year, dt.month)
                # Handle Decimal type for rate
                rate_value = item['rate']
                if isinstance(rate_value, Decimal):
                    rate_value = float(rate_value)
                else:
                    rate_value = float(rate_value)
                monthly_rates[month_key].append(rate_value)

            for (year, month), month_rates in sorted(monthly_rates.items()):
                avg_rate = sum(month_rates) / len(month_rates)
                # Use first day of the month for timestamp
                rate = ExchangeRate(
                    id=0,
                    from_currency="USD",
                    to_currency="PLN",
                    rate=avg_rate,
                    timestamp=datetime(year, month, 1)
                )
                rates.append(rate)

        return rates
    else:
        # Use SQLite
        db = next(get_db())
        try:
            from sqlalchemy import func, text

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
                # SQLite strftime('%Y-%m', timestamp) groups by year-month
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
                    # Parse year_month string (e.g., "2024-11") to create datetime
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
            db.close()

@app.get("/api/exchange-rates/latest", response_model=ExchangeRateResponse)
async def get_latest_exchange_rate():
    """Get the latest exchange rate"""
    if USE_DYNAMODB:
        # Use DynamoDB
        from dynamodb_client import get_latest_exchange_rate
        item = get_latest_exchange_rate("USD", "PLN")

        if not item:
            raise HTTPException(status_code=404, detail="No exchange rates found")

        # Convert DynamoDB item to ExchangeRate
        # Handle Decimal type for rate
        rate_value = item['rate']
        if isinstance(rate_value, Decimal):
            rate_value = float(rate_value)
        else:
            rate_value = float(rate_value)

        latest_rate = ExchangeRate(
            id=int(item['id'].replace('-', '').replace(' ', ''), 16) % 2147483647,
            from_currency=item['from_currency'],
            to_currency=item['to_currency'],
            rate=rate_value,
            timestamp=datetime.fromtimestamp(int(item['timestamp']))
        )
        return latest_rate
    else:
        # Use SQLite
        db = next(get_db())
        try:
            latest_rate = db.query(ExchangeRate).filter(
                ExchangeRate.from_currency == "USD",
                ExchangeRate.to_currency == "PLN"
            ).order_by(ExchangeRate.timestamp.desc()).first()

            if not latest_rate:
                raise HTTPException(status_code=404, detail="No exchange rates found")

            return latest_rate
        finally:
            db.close()

# Add endpoint for scheduled Lambda function (EventBridge trigger)
@app.post("/api/scheduled-fetch")
async def scheduled_fetch():
    """Endpoint for EventBridge to trigger exchange rate fetch"""
    await fetch_exchange_rate()
    return {"message": "Exchange rate fetched successfully"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
