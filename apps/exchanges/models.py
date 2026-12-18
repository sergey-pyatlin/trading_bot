from django.db import models


class TradingAccount(models.Model):
    name = models.CharField(max_length=100)
    venue_id = models.CharField(max_length=50)
    credentials_ciphertext = models.TextField()
    venue_type = models.CharField(max_length=30)
    transport = models.CharField(max_length=30)
    broker_account_id = models.CharField(max_length=100, null=True, blank=True)
    is_testnet = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("venue_id", "name"), name="uniq_trading_account_venue_name"
            )
        ]


class TradingInstrument(models.Model):
    trading_account = models.ForeignKey(TradingAccount, on_delete=models.PROTECT)
    symbol = models.CharField(max_length=40)
    instrument_uid = models.CharField(max_length=100, null=True, blank=True)
    figi = models.CharField(max_length=40, null=True, blank=True)
    instrument_type = models.CharField(max_length=20, default="share")
    currency = models.CharField(max_length=20)
    lot_size = models.DecimalField(max_digits=20, decimal_places=8)
    tick_size = models.DecimalField(max_digits=20, decimal_places=8)
    min_volume = models.DecimalField(max_digits=20, decimal_places=8)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("trading_account", "symbol"),
                name="uniq_trading_instrument_account_symbol",
            )
        ]
        indexes = [
            models.Index(
                fields=("trading_account", "is_active"), name="idx_instrument_account_active"
            )
        ]
