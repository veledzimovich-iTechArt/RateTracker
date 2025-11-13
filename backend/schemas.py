from pydantic import BaseModel, Field, validator
from datetime import datetime
from typing import Optional

class ExchangeRateBase(BaseModel):
    from_currency: str = Field(..., min_length=3, max_length=3, pattern=r'^[A-Z]{3}$')
    to_currency: str = Field(..., min_length=3, max_length=3, pattern=r'^[A-Z]{3}$')
    rate: float = Field(..., gt=0)

class ExchangeRateCreate(ExchangeRateBase):
    pass

class ExchangeRateResponse(ExchangeRateBase):
    id: int
    timestamp: datetime

    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
