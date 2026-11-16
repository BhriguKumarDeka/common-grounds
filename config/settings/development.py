from .base import *

DEBUG = True

# Vite dev mode: set DJANGO_VITE_DEV_MODE=True in .env when running 'npm run dev' for live HMR.
# Defaults to False so precompiled assets in static/dist work immediately with runserver.
DJANGO_VITE["default"]["dev_mode"] = env.bool("DJANGO_VITE_DEV_MODE", default=False)

# In development, relax CSRF / cookie flags for localhost
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
