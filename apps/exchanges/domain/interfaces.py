from collections.abc import Awaitable, Callable, Mapping
from decimal import Decimal
from typing import Protocol

from apps.exchanges.domain.dtos import OHLCV, ExchangeOrderStatus, MarketLimits, OrderRequest


class TradingVenueConnector(Protocol):
    async def connect(self) -> None: ...

    async def close(self) -> None: ...

    async def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int) -> tuple[OHLCV, ...]: ...

    async def subscribe(
        self,
        symbol: str,
        timeframe: str,
        callback: Callable[[OHLCV], Awaitable[None]],
    ) -> None: ...

    async def place_order(self, request: OrderRequest) -> ExchangeOrderStatus: ...

    async def cancel_order(self, exchange_order_id: str, symbol: str) -> ExchangeOrderStatus: ...

    async def fetch_order(self, exchange_order_id: str, symbol: str) -> ExchangeOrderStatus: ...

    async def fetch_limits(self, symbol: str) -> MarketLimits: ...

    async def fetch_balance(self) -> Mapping[str, Decimal]: ...
