from django.urls import path
from . import views

app_name = "moderation"

urlpatterns = [
    path("", views.queue_view, name="queue"),
    path("queue/", views.queue_view, name="queue_alias"),
    path("cases/<int:case_id>/", views.case_review_view, name="case_review"),
    path("cases/<int:case_id>/route/", views.moderator_route_report_view, name="case_route"),
    path("cases/<int:case_id>/work-update/", views.publish_work_update, name="publish_work_update"),
    path("work-updates/<int:update_id>/respond/", views.respond_to_work_update, name="respond_to_work_update"),
    path("duplicates/<uuid:report_ref>/", views.duplicate_review_view, name="duplicate_review"),
    path("folders/", views.report_folders_view, name="report_folders"),
    path("folders/<int:folder_id>/", views.report_folder_detail_view, name="report_folder_detail"),
    path("appeals/", views.appeals_queue_view, name="appeals"),
    path("appeals/<int:appeal_id>/", views.review_appeal_view, name="appeal_review"),
    path("flags/", views.flags_queue_view, name="flags_queue"),
    path("flags/submit/", views.flag_content_view, name="flag_content"),
    path("flags/<int:flag_id>/resolve/", views.resolve_flag_view, name="resolve_flag"),
    path("platform-admin/", views.platform_admin_view, name="platform_admin"),
    path("platform-admin/users/create/", views.platform_admin_create_user, name="platform_admin_create_user"),
    path("platform-admin/users/<int:user_id>/action/", views.platform_admin_user_action, name="platform_admin_user_action"),
    path("platform-admin/content/", views.platform_admin_content_action, name="platform_admin_content_action"),
    path("platform-admin/infrastructure/", views.platform_admin_taxonomy_action, name="platform_admin_taxonomy_action"),
    path("platform-admin/verifications/", views.platform_admin_verification_action, name="platform_admin_verification_action"),
    path("platform-admin/authorities/", views.platform_admin_authority_action, name="platform_admin_authority_action"),
]
