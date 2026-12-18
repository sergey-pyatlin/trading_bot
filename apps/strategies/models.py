from django.db import models

from apps.exchanges.models import TradingAccount, TradingInstrument


class StrategyConfig(models.Model):
    name = models.CharField(max_length=100)
    strategy_type = models.CharField(max_length=100)
    trading_account = models.ForeignKey(TradingAccount, on_delete=models.PROTECT)
    trading_instrument = models.ForeignKey(TradingInstrument, on_delete=models.PROTECT)
    parameters = models.JSONField(default=dict)
    is_active = models.BooleanField(default=False)
    kill_switch_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("trading_account", "trading_instrument", "strategy_type", "name"),
                name="uniq_strategy_account_instrument_type_name",
            )
        ]


class StrategySignal(models.Model):
    strategy = models.ForeignKey(StrategyConfig, on_delete=models.CASCADE)
    trading_instrument = models.ForeignKey(TradingInstrument, on_delete=models.PROTECT)
    action = models.CharField(max_length=10)
    confidence = models.DecimalField(max_digits=20, decimal_places=8, null=True)
    candle_timestamp_ms = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("strategy", "candle_timestamp_ms", "trading_instrument"),
                name="uniq_strategy_candle_instrument",
            )
        ]
        indexes = [models.Index(fields=("strategy", "-created_at"), name="idx_strategy_created")]
