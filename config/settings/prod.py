from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

from config.settings.base import *  # noqa: F403
from config.settings.base import FERNET_KEY, SECRET_KEY, env
from config.settings.security import validate_production_secret

DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")
validate_production_secret(SECRET_KEY)
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must contain at least one production host.")
for setting_name in ("REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND"):
    if not env.str(setting_name, default=""):
        raise ImproperlyConfigured(f"{setting_name} must be set outside development.")
if not FERNET_KEY:
    raise ImproperlyConfigured("FERNET_KEY must be configured outside development.")
try:
    Fernet(FERNET_KEY.encode())
except (ValueError, TypeError) as error:
    raise ImproperlyConfigured("FERNET_KEY must be a valid Fernet key.") from error

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
