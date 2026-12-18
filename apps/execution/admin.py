from django.contrib import admin

from apps.execution.models import BalanceSnapshot, Order, Position, Trade


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("client_order_id", "strategy", "status", "side", "requested_volume")
    readonly_fields = ("client_order_id", "created_at", "updated_at")


admin.site.register(Trade)
admin.site.register(Position)
admin.site.register(BalanceSnapshot)
