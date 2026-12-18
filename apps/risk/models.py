from django.db import models

from apps.strategies.models import StrategyConfig


class RiskPolicy(models.Model):
    strategy = models.OneToOneField(StrategyConfig, on_delete=models.CASCADE)
    max_position_volume = models.DecimalField(max_digits=20, decimal_places=8)
    max_order_notional = models.DecimalField(max_digits=20, decimal_places=8)
    max_drawdown_percent = models.DecimalField(max_digits=20, decimal_places=8)
    is_active = models.BooleanField(default=True)


class RiskEvent(models.Model):
    strategy = models.ForeignKey(StrategyConfig, on_delete=models.CASCADE)
    event_type = models.CharField(max_length=50)
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=("strategy", "-created_at"), name="idx_risk_event_created")]
