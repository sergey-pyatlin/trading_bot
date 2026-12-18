from datetime import datetime
from decimal import Decimal

from django.db import transaction

from apps.execution.domain.state_machine import OrderStatus, transition_order_status
from apps.execution.models import Order, Trade


@transaction.atomic
def apply_fill(
    order_id: int,
    venue_trade_id: str,
    volume: Decimal,
    price: Decimal,
    fee: Decimal,
    executed_at: datetime,
) -> Trade:
    """Apply one venue fill atomically and create exactly one Trade row."""
    order = Order.objects.select_for_update().get(pk=order_id)

    existing_trade = Trade.objects.filter(
        order=order,
        venue_trade_id=venue_trade_id,
    ).first()
    if existing_trade is not None:
        return existing_trade

    if volume <= 0:
        raise ValueError("Fill volume must be positive")
    if price < Decimal("0") or fee < Decimal("0"):
        raise ValueError("Fill price and fee must be non-negative")
    if order.filled_volume + volume > order.requested_volume:
        raise ValueError("Fill volume exceeds requested volume")

    trade, created = Trade.objects.get_or_create(
        order=order,
        venue_trade_id=venue_trade_id,
        defaults={
            "volume": volume,
            "price": price,
            "fee": fee,
            "executed_at": executed_at,
        },
    )
    if not created:
        return trade

    previous_filled = order.filled_volume
    total_filled = previous_filled + volume
    order.filled_volume = total_filled

    trades = Trade.objects.filter(order=order)
    total_trade_volume = sum((trade.volume for trade in trades), Decimal("0"))
    total_trade_notional = sum(
        (trade.volume * trade.price for trade in trades),
        Decimal("0"),
    )
    order.average_fill_price = total_trade_notional / total_trade_volume
    order.fee = order.fee + fee

    if total_filled == order.requested_volume:
        target = OrderStatus.FILLED
    else:
        target = OrderStatus.PARTIALLY_FILLED
    order.status = transition_order_status(order.status, target).value
    order.save(update_fields=("filled_volume", "average_fill_price", "fee", "status", "updated_at"))
    return trade
