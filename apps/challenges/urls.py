from django.urls import path
from . import views

app_name = "challenges"

urlpatterns = [
    path("", views.explore_view, name="index"),
    path("explore/", views.explore_view, name="explore"),
    path("create/", views.create_challenge_view, name="create"),
    path("<slug:slug>/", views.challenge_detail_view, name="challenge_detail"),
    path("<slug:slug>/manage/", views.manage_challenge_view, name="manage_challenge"),
    path("<slug:slug>/follow/", views.follow_toggle_htmx, name="follow_toggle"),
    path("<slug:slug>/endorse/", views.endorse_challenge_htmx, name="endorse"),
    path("<slug:slug>/priority/", views.update_priority_view, name="update_priority"),
    path("<slug:slug>/milestones/add/", views.add_milestone_view, name="add_milestone"),
    path("<slug:slug>/updates/add/", views.add_challenge_update_view, name="add_update"),
    path("<slug:slug>/outcome/publish/", views.publish_outcome_view, name="publish_outcome"),
    path("<slug:slug>/outcome-review/", views.review_outcome_view, name="review_outcome"),
]
