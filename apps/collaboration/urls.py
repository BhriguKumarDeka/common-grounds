from django.urls import path
from . import views

app_name = "collaboration"

urlpatterns = [
    path("challenge/<slug:slug>/propose/", views.submit_proposal_view, name="submit_proposal"),
    path("teams/<uuid:ref>/", views.team_workspace_view, name="team_workspace"),
    path("teams/<uuid:ref>/join/", views.request_membership_view, name="request_membership"),
    path("teams/<uuid:ref>/tasks/create/", views.create_task_view, name="create_task"),
    path("memberships/<int:membership_id>/<str:action>/", views.manage_membership_htmx, name="manage_membership"),
    path("tasks/<int:task_id>/status/", views.update_task_status_htmx, name="update_task_status"),
]
