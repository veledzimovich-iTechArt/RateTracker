from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class ExchangeRateBase(BaseModel):
    from_currency: str
    to_currency: str
    rate: float

class ExchangeRateCreate(ExchangeRateBase):
    pass

class ExchangeRateResponse(ExchangeRateBase):
    id: int
    timestamp: datetime

    class Config:
        from_attributes = True
