from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.public.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("reports/", include("apps.reports.urls")),
    path("challenges/", include("apps.challenges.urls")),
    path("initiatives/", include("apps.initiatives.urls")),
    path("authorities/", include("apps.authorities.urls")),
    path("collaboration/", include("apps.collaboration.urls")),
    path("moderation/", include("apps.moderation.urls")),
    path("social/", include("apps.social.urls")),
    path("impact/", include("apps.impact.urls")),
]

if settings.DEBUG or getattr(settings, "SERVE_MEDIA_LOCALLY", False):
    urlpatterns.append(
        re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})
    )
