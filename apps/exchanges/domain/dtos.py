from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from apps.exchanges.domain.decimal_values import finite_decimal


class OHLCV(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    timestamp_ms: int = Field(ge=0, strict=True)
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal

    _open = field_validator("open", mode="before")(finite_decimal)
    _high = field_validator("high", mode="before")(finite_decimal)
    _low = field_validator("low", mode="before")(finite_decimal)
    _close = field_validator("close", mode="before")(finite_decimal)
    _volume = field_validator("volume", mode="before")(finite_decimal)


class MarketLimits(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    tick_size: Decimal
    lot_size: Decimal
    min_volume: Decimal
    max_volume: Decimal | None = None

    _tick = field_validator("tick_size", mode="before")(finite_decimal)
    _lot = field_validator("lot_size", mode="before")(finite_decimal)
    _min = field_validator("min_volume", mode="before")(finite_decimal)
    _max = field_validator("max_volume", mode="before")(finite_decimal)


class ExchangeOrderStatus(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    exchange_order_id: str
    status: Literal[
        "draft",
        "submitting",
        "open",
        "partially_filled",
        "filled",
        "canceled",
        "rejected",
        "failed",
        "unknown",
    ]
    filled_volume: Decimal = Decimal("0")
    average_fill_price: Decimal | None = None

    _filled = field_validator("filled_volume", mode="before")(finite_decimal)
    _average = field_validator("average_fill_price", mode="before")(finite_decimal)


class Fill(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    venue_trade_id: str
    volume: Decimal
    price: Decimal
    fee: Decimal
    timestamp_ms: int = Field(ge=0, strict=True)

    _volume = field_validator("volume", mode="before")(finite_decimal)
    _price = field_validator("price", mode="before")(finite_decimal)
    _fee = field_validator("fee", mode="before")(finite_decimal)


class OrderRequest(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    client_order_id: UUID
    symbol: str
    side: Literal["buy", "sell"]
    order_type: Literal["limit", "market"]
    volume: Decimal
    price: Decimal | None = None

    _volume = field_validator("volume", mode="before")(finite_decimal)
    _price = field_validator("price", mode="before")(finite_decimal)
