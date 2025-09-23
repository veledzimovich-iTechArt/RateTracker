import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./exchange_rates.db")
