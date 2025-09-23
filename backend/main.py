from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List
import httpx
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from database import get_db, engine
from models import Base, ExchangeRate
from schemas import ExchangeRateResponse, ExchangeRateCreate

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Exchange Rate Tracker", version="1.0.0")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # React dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize scheduler
scheduler = AsyncIOScheduler()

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
                    # Store in database
                    db = next(get_db())
                    try:
                        exchange_rate = ExchangeRate(
                            from_currency="USD",
                            to_currency="PLN",
                            rate=pln_rate,
                            timestamp=datetime.utcnow()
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

@app.on_event("startup")
async def startup_event():
    """Start the scheduler when the app starts"""
    scheduler.add_job(
        fetch_exchange_rate,
        trigger=IntervalTrigger(minutes=5),
        id="fetch_exchange_rate",
        name="Fetch USD to PLN exchange rate every 5 minutes",
        replace_existing=True
    )
    scheduler.start()

    # Fetch initial rate
    await fetch_exchange_rate()

@app.on_event("shutdown")
async def shutdown_event():
    """Stop the scheduler when the app shuts down"""
    scheduler.shutdown()

@app.get("/")
async def root():
    return {"message": "Exchange Rate Tracker API"}

@app.get("/api/exchange-rates", response_model=List[ExchangeRateResponse])
async def get_exchange_rates(period: str = "1day"):  # 1day, 1week
    """Get exchange rates for the specified period"""
    db = next(get_db())

    try:
        # Calculate time range
        now = datetime.utcnow()
        if period == "1day":
            start_time = now - timedelta(days=1)
            # For 1 day, return all individual entries
            rates = db.query(ExchangeRate).filter(
                ExchangeRate.timestamp >= start_time,
                ExchangeRate.from_currency == "USD",
                ExchangeRate.to_currency == "PLN"
            ).order_by(ExchangeRate.timestamp.asc()).all()

        elif period == "1week":
            start_time = now - timedelta(weeks=1)
            # For 1 week, group by day and calculate average
            from sqlalchemy import func, text

            # Query to get daily averages using SQLite date function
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
                # Create a new ExchangeRate object with the average rate
                rate = ExchangeRate(
                    id=0,  # Will be set by database
                    from_currency="USD",
                    to_currency="PLN",
                    rate=float(avg.avg_rate),
                    timestamp=avg.first_timestamp  # Use first timestamp of the day
                )
                rates.append(rate)

        else:
            raise HTTPException(status_code=400, detail="Invalid period. Use '1day' or '1week'")

        return rates
    finally:
        db.close()

@app.get("/api/exchange-rates/latest", response_model=ExchangeRateResponse)
async def get_latest_exchange_rate():
    """Get the latest exchange rate"""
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
