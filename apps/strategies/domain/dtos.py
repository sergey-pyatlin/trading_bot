from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from apps.exchanges.domain.decimal_values import finite_decimal


class Signal(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    action: Literal["hold", "buy", "sell"]
    confidence: Decimal | None = None

    _confidence = field_validator("confidence", mode="before")(finite_decimal)
