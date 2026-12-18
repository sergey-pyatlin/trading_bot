from asgiref.sync import sync_to_async

from apps.exchanges.models import TradingAccount, TradingInstrument


class ExchangeRepository:
    @sync_to_async
    def get_instrument(self, account_id: int, symbol: str) -> TradingInstrument:
        return TradingInstrument.objects.select_related("trading_account").get(
            trading_account_id=account_id,
            symbol=symbol,
        )

    @sync_to_async
    def get_active_account(self, account_id: int) -> TradingAccount:
        return TradingAccount.objects.get(pk=account_id, is_active=True)
