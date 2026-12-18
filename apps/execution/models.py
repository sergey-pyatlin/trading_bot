import uuid

from django.db import models

from apps.exchanges.models import TradingInstrument
from apps.strategies.models import StrategyConfig


class Order(models.Model):
    client_order_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    exchange_order_id = models.CharField(max_length=128, blank=True, null=True)
    strategy = models.ForeignKey(StrategyConfig, on_delete=models.PROTECT)
    trading_instrument = models.ForeignKey(TradingInstrument, on_delete=models.PROTECT)
    side = models.CharField(max_length=4)
    order_type = models.CharField(max_length=10)
    status = models.CharField(max_length=32, default="draft")
    requested_volume = models.DecimalField(max_digits=20, decimal_places=8)
    requested_price = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    filled_volume = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    average_fill_price = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    fee = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    submitted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(
                fields=("strategy", "status", "-created_at"), name="idx_order_status_created"
            ),
            models.Index(fields=("exchange_order_id",), name="idx_order_exchange_id"),
        ]


class Trade(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="trades")
    venue_trade_id = models.CharField(max_length=128)
    volume = models.DecimalField(max_digits=20, decimal_places=8)
    price = models.DecimalField(max_digits=20, decimal_places=8)
    fee = models.DecimalField(max_digits=20, decimal_places=8)
    executed_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("order", "venue_trade_id"), name="uniq_trade_order_venue_id"
            )
        ]


class Position(models.Model):
    strategy = models.ForeignKey(StrategyConfig, on_delete=models.PROTECT)
    trading_instrument = models.ForeignKey(TradingInstrument, on_delete=models.PROTECT)
    side = models.CharField(max_length=10)
    volume = models.DecimalField(max_digits=20, decimal_places=8)
    average_entry_price = models.DecimalField(max_digits=20, decimal_places=8)
    realized_pnl = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("strategy", "trading_instrument"), name="uniq_position_strategy_instrument"
            )
        ]


class BalanceSnapshot(models.Model):
    trading_account = models.ForeignKey("exchanges.TradingAccount", on_delete=models.CASCADE)
    asset = models.CharField(max_length=20)
    free = models.DecimalField(max_digits=20, decimal_places=8)
    used = models.DecimalField(max_digits=20, decimal_places=8)
    total = models.DecimalField(max_digits=20, decimal_places=8)
    captured_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("trading_account", "asset", "captured_at"),
                name="uniq_balance_account_asset_time",
            )
        ]
