from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("signup/", views.signup_view, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("home/", views.home_view, name="home"),
    path("profile/", views.profile_view, name="profile"),
    path("verify-badge/", views.request_verification_view, name="request_verification"),
    path("apply-moderator/", views.apply_moderator_view, name="apply_moderator"),
    path("members/<int:user_id>/", views.member_detail_view, name="member_detail"),
    path("members/<int:user_id>/connect/", views.member_connect_view, name="member_connect"),
    path("members/<int:user_id>/follow/", views.follow_toggle_htmx, name="follow_toggle"),
    path("discover/", views.discover_people_view, name="discover_people"),
    path("notifications/", views.notifications_view, name="notifications"),
    path("notifications/read-all/", views.mark_notifications_read_htmx, name="mark_notifications_read"),
]
