from decimal import Decimal

import pytest
from pydantic import ValidationError

from apps.exchanges.domain.dtos import OHLCV, Fill
from apps.execution.domain.rounding import normalize_price, normalize_volume
from apps.execution.domain.state_machine import OrderStatus, transition_order_status


def test_round_down_normalizes_tick_and_lot_sizes() -> None:
    assert normalize_price(Decimal("100.129"), Decimal("0.01")) == Decimal("100.12")
    assert normalize_volume(Decimal("12.99"), Decimal("1"), Decimal("1")) == Decimal("12")


def test_volume_must_not_be_below_minimum() -> None:
    with pytest.raises(ValueError, match="below minimum"):
        normalize_volume(Decimal("0.9"), Decimal("1"), Decimal("1"))


def test_invalid_order_transition_is_rejected() -> None:
    with pytest.raises(ValueError, match="Invalid order transition"):
        transition_order_status(OrderStatus.FILLED, OrderStatus.OPEN)


def test_float_financial_values_are_rejected() -> None:
    with pytest.raises(ValidationError):
        OHLCV(timestamp_ms=1, open=1.0, high=1.0, low=1.0, close=1.0, volume=1.0)


def test_financial_strings_are_rejected_in_domain_dto() -> None:
    with pytest.raises(ValidationError):
        OHLCV(timestamp_ms=1, open="1.2", high="1.3", low="1.1", close="1.25", volume="10")


def test_nan_fill_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Fill(
            venue_trade_id="trade-1",
            volume=Decimal("NaN"),
            price=Decimal("1"),
            fee=Decimal("0"),
            timestamp_ms=1,
        )
