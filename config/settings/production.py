from .base import *

DEBUG = False
DJANGO_VITE["default"]["dev_mode"] = False
DJANGO_VITE["default"]["static_url_prefix"] = "dist"

# Local prod security settings
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=False)
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=False)
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
