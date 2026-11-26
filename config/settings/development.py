from .base import *

DEBUG = True

# Vite dev mode: set DJANGO_VITE_DEV_MODE=True in .env when running 'npm run dev' for live HMR.
# Defaults to False so precompiled assets in static/dist work immediately with runserver.
DJANGO_VITE["default"]["dev_mode"] = env.bool("DJANGO_VITE_DEV_MODE", default=False)

# In development, serve static files directly from static/ without requiring collectstatic
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

# Auto-reload manifest.json in development so re-building never requires server restart
from django_vite.core.asset_loader import DjangoViteAppClient
_orig_manifest_get = DjangoViteAppClient.ManifestClient.get

def _dev_manifest_get(self, path: str):
    try:
        self._entries, self.legacy_polyfills_entry = self._parse_manifest()
    except Exception:
        pass
    return _orig_manifest_get(self, path)

DjangoViteAppClient.ManifestClient.get = _dev_manifest_get

# In development, relax CSRF / cookie flags for localhost
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
