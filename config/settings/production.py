from django.core.exceptions import ImproperlyConfigured

from .base import *

DEBUG = False
DJANGO_VITE["default"]["dev_mode"] = False
DJANGO_VITE["default"]["static_url_prefix"] = "dist"

ALLOW_LOCAL_INSECURE_SECRET = env.bool("LOCAL_PROD_DEMO", default=False)
DEMO_MODE = env.bool("DEMO_MODE", default=ALLOW_LOCAL_INSECURE_SECRET)
if SECRET_KEY.startswith("django-insecure-") and not ALLOW_LOCAL_INSECURE_SECRET:
    raise ImproperlyConfigured(
        "Set a unique SECRET_KEY environment variable when running config.settings.production."
    )

# Security & cookie settings (defaulting to HTTPS-safe values outside local HTTP runner)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=not ALLOW_LOCAL_INSECURE_SECRET)
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=not ALLOW_LOCAL_INSECURE_SECRET)
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=not ALLOW_LOCAL_INSECURE_SECRET)
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=0 if ALLOW_LOCAL_INSECURE_SECRET else 31536000)
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SERVE_MEDIA_LOCALLY = env.bool("SERVE_MEDIA_LOCALLY", default=ALLOW_LOCAL_INSECURE_SECRET)
