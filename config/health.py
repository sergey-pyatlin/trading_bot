import logging
from uuid import uuid4

from django.core.cache import cache
from django.db import DatabaseError, connection
from django.http import HttpRequest, JsonResponse
from redis.exceptions import RedisError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

logger = logging.getLogger(__name__)


def live(_request: HttpRequest) -> JsonResponse:
    """Report that the web process can serve requests."""
    return JsonResponse({"status": "ok"})


@api_view(["GET"])
@permission_classes([AllowAny])
def api_root(_request: Request) -> Response:
    """Expose the versioned API entry point without exposing protected resources."""
    return Response({"api_version": "v1", "status": "available"})


def ready(_request: HttpRequest) -> JsonResponse:
    """Check required persistence and cache dependencies for request readiness."""
    checks: dict[str, bool] = {"database": False, "redis": False}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            checks["database"] = cursor.fetchone() == (1,)
    except DatabaseError:
        logger.exception("Readiness database check failed")

    cache_key = f"readiness:{uuid4()}"
    try:
        cache.set(cache_key, "ok", timeout=5)
        checks["redis"] = cache.get(cache_key) == "ok"
        cache.delete(cache_key)
    except (RedisError, ConnectionError, TimeoutError):
        logger.exception("Readiness Redis check failed")

    is_ready = all(checks.values())
    return JsonResponse(
        {"status": "ok" if is_ready else "unavailable", "checks": checks},
        status=200 if is_ready else 503,
    )
