from django.conf import settings


def common_grounds_context(request):
    unread_count = 0
    recent_notifications = []
    if hasattr(request, "user") and request.user.is_authenticated:
        unread_count = request.user.notifications.filter(is_read=False).count()
        recent_notifications = list(
            request.user.notifications.select_related("actor")[:6]
        )
    return {
        "CARTO_API_KEY": getattr(settings, "CARTO_API_KEY", ""),
        "unread_notifications_count": unread_count,
        "recent_notifications": recent_notifications,
    }
