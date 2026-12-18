from django.contrib import admin

from apps.exchanges.models import TradingAccount, TradingInstrument


@admin.register(TradingAccount)
class TradingAccountAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name", "venue_id", "venue_type", "transport", "is_testnet", "is_active")


@admin.register(TradingInstrument)
class TradingInstrumentAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("symbol", "trading_account", "instrument_type", "currency", "is_active")
