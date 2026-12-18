from django.core.exceptions import ImproperlyConfigured

_DEVELOPMENT_SECRET_VALUES = frozenset(
    {
        "unsafe-local-only-secret",
        "replace-with-a-random-local-secret",
        "change-me",
        "replace-me",
        "insecure-development-key-change-me",
        "ci-only-secret-not-for-deployment",
    }
)


def validate_production_secret(secret_key: str) -> None:
    """Reject missing and known public development-only Django secret values."""
    if not secret_key.strip() or secret_key.strip().lower() in _DEVELOPMENT_SECRET_VALUES:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be a non-placeholder production secret.")
