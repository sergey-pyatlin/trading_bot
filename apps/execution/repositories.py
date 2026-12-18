from uuid import UUID

from asgiref.sync import sync_to_async

from apps.execution.models import Order


class OrderRepository:
    @sync_to_async
    def get_by_client_order_id(self, client_order_id: UUID) -> Order:
        return Order.objects.select_related("strategy", "trading_instrument").get(
            client_order_id=client_order_id
        )

    @sync_to_async
    def get_by_exchange_order_id(self, exchange_order_id: str) -> Order:
        return Order.objects.select_related("strategy", "trading_instrument").get(
            exchange_order_id=exchange_order_id
        )

    @sync_to_async
    def create_draft(self, **kwargs: object) -> Order:
        return Order.objects.create(status="draft", **kwargs)
