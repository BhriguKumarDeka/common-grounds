from django.urls import path
from . import views

app_name = "moderation"

urlpatterns = [
    path("", views.queue_view, name="queue"),
    path("queue/", views.queue_view, name="queue_alias"),
    path("cases/<int:case_id>/", views.case_review_view, name="case_review"),
]
