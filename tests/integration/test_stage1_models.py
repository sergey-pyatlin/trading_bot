import uuid
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.exchanges.models import TradingAccount, TradingInstrument
from apps.execution.models import Order, Trade
from apps.execution.services import apply_fill
from apps.strategies.models import StrategyConfig


@pytest.fixture
def strategy(db):
    account = TradingAccount.objects.create(
        name="Sandbox",
        venue_id="tinkoff",
        credentials_ciphertext="ciphertext",
        venue_type="broker",
        transport="grpc",
        broker_account_id="sandbox-account",
        is_testnet=True,
    )
    instrument = TradingInstrument.objects.create(
        trading_account=account,
        symbol="SBER",
        instrument_uid="instrument-uid",
        figi="SBERFIGI",
        instrument_type="share",
        currency="RUB",
        lot_size=Decimal("1"),
        tick_size=Decimal("0.01"),
        min_volume=Decimal("1"),
    )
    return StrategyConfig.objects.create(
        name="Test Strategy",
        strategy_type="test",
        trading_account=account,
        trading_instrument=instrument,
    )


def test_client_order_id_is_unique_and_default_uuid(strategy) -> None:
    order = Order.objects.create(
        strategy=strategy,
        trading_instrument=strategy.trading_instrument,
        side="buy",
        order_type="limit",
        requested_volume=Decimal("10"),
        requested_price=Decimal("100"),
    )

    assert isinstance(order.client_order_id, uuid.UUID)

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Order.objects.create(
                client_order_id=order.client_order_id,
                strategy=strategy,
                trading_instrument=strategy.trading_instrument,
                side="buy",
                order_type="limit",
                requested_volume=Decimal("10"),
            )


def test_partial_fill_and_duplicate_trade_are_idempotent(strategy) -> None:
    order = Order.objects.create(
        strategy=strategy,
        trading_instrument=strategy.trading_instrument,
        side="buy",
        order_type="limit",
        requested_volume=Decimal("10"),
        requested_price=Decimal("100"),
    )

    order.status = "submitting"
    order.save(update_fields=("status", "updated_at"))

    trade = apply_fill(
        order.pk, "venue-1", Decimal("4"), Decimal("99"), Decimal("1"), timezone.now()
    )
    duplicate = apply_fill(
        order.pk, "venue-1", Decimal("4"), Decimal("99"), Decimal("1"), timezone.now()
    )
    order.refresh_from_db()

    assert duplicate.pk == trade.pk
    assert Trade.objects.filter(order=order).count() == 1
    assert order.filled_volume == Decimal("4")
    assert order.status == "partially_filled"


def test_duplicate_trade_after_later_fill_is_no_op(strategy) -> None:
    order = Order.objects.create(
        strategy=strategy,
        trading_instrument=strategy.trading_instrument,
        side="buy",
        order_type="limit",
        requested_volume=Decimal("10"),
    )
    order.status = "submitting"
    order.save(update_fields=("status", "updated_at"))

    first = apply_fill(
        order.pk, "venue-a", Decimal("4"), Decimal("99"), Decimal("1"), timezone.now()
    )
    apply_fill(order.pk, "venue-b", Decimal("4"), Decimal("101"), Decimal("1"), timezone.now())
    repeated = apply_fill(
        order.pk, "venue-a", Decimal("4"), Decimal("99"), Decimal("1"), timezone.now()
    )
    order.refresh_from_db()

    assert repeated.pk == first.pk
    assert Trade.objects.filter(order=order).count() == 2
    assert order.filled_volume == Decimal("8")
    assert order.average_fill_price == Decimal("100.00000000")


def test_average_fill_price_uses_exact_total_notional(strategy) -> None:
    order = Order.objects.create(
        strategy=strategy,
        trading_instrument=strategy.trading_instrument,
        side="buy",
        order_type="limit",
        requested_volume=Decimal("3"),
    )
    order.status = "submitting"
    order.save(update_fields=("status", "updated_at"))

    apply_fill(
        order.pk, "venue-a", Decimal("1"), Decimal("100.00000001"), Decimal("0"), timezone.now()
    )
    apply_fill(
        order.pk, "venue-b", Decimal("1"), Decimal("100.00000002"), Decimal("0"), timezone.now()
    )
    apply_fill(
        order.pk, "venue-c", Decimal("1"), Decimal("100.00000001"), Decimal("0"), timezone.now()
    )
    order.refresh_from_db()

    assert order.average_fill_price == Decimal("100.00000001")


def test_fill_cannot_exceed_requested_volume(strategy) -> None:
    order = Order.objects.create(
        strategy=strategy,
        trading_instrument=strategy.trading_instrument,
        side="buy",
        order_type="limit",
        requested_volume=Decimal("3"),
    )

    with pytest.raises(ValueError, match="exceeds requested volume"):
        apply_fill(order.pk, "venue-2", Decimal("4"), Decimal("99"), Decimal("0"), timezone.now())
