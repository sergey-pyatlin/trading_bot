from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator

from apps.exchanges.domain.decimal_values import finite_decimal


class RiskDecision(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    approved: bool
    reason: str | None = None
    adjusted_volume: Decimal | None = None

    _adjusted = field_validator("adjusted_volume", mode="before")(finite_decimal)


class ExecutionResult(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    client_order_id: UUID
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
