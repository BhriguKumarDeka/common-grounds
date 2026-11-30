from django.urls import path
from . import views

app_name = "moderation"

urlpatterns = [
    path("", views.queue_view, name="queue"),
    path("queue/", views.queue_view, name="queue_alias"),
    path("cases/<int:case_id>/", views.case_review_view, name="case_review"),
    path("cases/<int:case_id>/work-update/", views.publish_work_update, name="publish_work_update"),
    path("work-updates/<int:update_id>/respond/", views.respond_to_work_update, name="respond_to_work_update"),
    path("duplicates/<uuid:report_ref>/", views.duplicate_review_view, name="duplicate_review"),
    path("folders/", views.report_folders_view, name="report_folders"),
    path("folders/<int:folder_id>/", views.report_folder_detail_view, name="report_folder_detail"),
    path("appeals/", views.appeals_queue_view, name="appeals"),
    path("appeals/<int:appeal_id>/", views.review_appeal_view, name="appeal_review"),
]
