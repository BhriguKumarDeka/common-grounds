from django.urls import path

from . import views

app_name = "authorities"

urlpatterns = [
    path("workspace/", views.workspace_view, name="workspace"),
    path("cases/<uuid:ref>/", views.case_detail_view, name="case_detail"),
    path("cases/<uuid:ref>/action/", views.case_action_view, name="case_action"),
    path("documents/<int:doc_id>/download/", views.authority_document_download_view, name="document_download"),
    path("challenge/<slug:challenge_slug>/<int:authority_id>/respond/", views.submit_authority_response_view, name="respond"),
]
