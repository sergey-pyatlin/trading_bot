import pytest
from django.core.cache import cache
from django.db import DatabaseError, connection
from django.test import Client


def test_liveness_endpoint_reports_process_status() -> None:
    response = Client().get("/health/live/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_api_root_is_public_and_versioned() -> None:
    response = Client().get("/api/v1/")

    assert response.status_code == 200
    assert response.json() == {"api_version": "v1", "status": "available"}


def test_api_root_does_not_accept_order_control_requests() -> None:
    response = Client().post("/api/v1/")

    assert response.status_code == 405


@pytest.mark.django_db
def test_readiness_checks_database_and_cache() -> None:
    response = Client().get("/health/ready/")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "checks": {"database": True, "redis": True},
    }


@pytest.mark.django_db
def test_readiness_returns_unavailable_when_database_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_cursor() -> None:
        raise DatabaseError("database unavailable")

    monkeypatch.setattr(connection, "cursor", fail_cursor)
    response = Client().get("/health/ready/")

    assert response.status_code == 503
    assert response.json()["checks"] == {"database": False, "redis": True}


@pytest.mark.django_db
def test_readiness_returns_unavailable_when_redis_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_set(*_args: object, **_kwargs: object) -> None:
        raise ConnectionError("redis unavailable")

    monkeypatch.setattr(cache, "set", fail_set)
    response = Client().get("/health/ready/")

    assert response.status_code == 503
    assert response.json()["checks"] == {"database": True, "redis": False}
