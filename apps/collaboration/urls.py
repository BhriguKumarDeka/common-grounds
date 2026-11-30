from django.urls import path
from . import views

app_name = "collaboration"

urlpatterns = [
    path("challenge/<slug:slug>/propose/", views.submit_proposal_view, name="submit_proposal"),
    path("proposals/<uuid:ref>/evaluate/", views.evaluate_proposal_view, name="evaluate_proposal"),
    path("teams/<uuid:ref>/", views.team_workspace_view, name="team_workspace"),
    path("teams/<uuid:ref>/manage/", views.manage_team_view, name="manage_team"),
    path("teams/<uuid:ref>/join/", views.request_membership_view, name="request_membership"),
    path("teams/<uuid:ref>/tasks/create/", views.create_task_view, name="create_task"),
    path("memberships/<int:membership_id>/<str:action>/", views.manage_membership_htmx, name="manage_membership"),
    path("tasks/<int:task_id>/status/", views.update_task_status_htmx, name="update_task_status"),
    
    # Community Forum & Discussions
    path("discussions/", views.forum_index_view, name="forum_index"),
    path("discussions/create/", views.create_thread_view, name="create_thread"),
    path("discussions/<int:thread_id>/", views.thread_detail_view, name="thread_detail"),
    path("discussions/<int:thread_id>/comment/", views.post_comment_htmx, name="post_comment"),
    path("discussions/<int:thread_id>/manage/", views.manage_thread_view, name="manage_thread"),
    path("comments/<int:comment_id>/upvote/", views.upvote_comment_htmx, name="upvote_comment"),
]
