from datetime import datetime

from pydantic import BaseModel, ConfigDict, TypeAdapter


class TickerTSDBModel(BaseModel):
    time: datetime
    exchange: str
    symbol: str
    amount: float
    avg_price: float
    avg_total_price: float
    max_price: float
    max_total_price: float
    min_price: float
    min_total_price: float
    total_qty: float

    model_config = ConfigDict(extra="ignore")

adapter = TypeAdapter(list[TickerTSDBModel])