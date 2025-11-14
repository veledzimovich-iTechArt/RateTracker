from pydantic import BaseModel, Field, field_serializer, ConfigDict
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

    @field_serializer('timestamp')
    def serialize_timestamp(self, value: datetime) -> str:
        """Serialize datetime to ISO format with 'Z' suffix if timezone-naive"""
        if value.tzinfo is None:
            return value.isoformat() + 'Z'
        return value.isoformat()

    model_config = ConfigDict(from_attributes=True)
