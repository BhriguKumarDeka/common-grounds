from django.urls import path
from . import views

app_name = "social"

urlpatterns = [
    path("communities/", views.communities_list_view, name="communities_list"),
    path("communities/create/", views.create_community_view, name="create_community"),
    path("communities/<slug:slug>/", views.community_detail_view, name="community_detail"),
    path("communities/<slug:slug>/manage/", views.manage_community_view, name="manage_community"),
    path("communities/<slug:slug>/join/", views.toggle_community_membership_htmx, name="toggle_community_membership"),
    path("posts/create/", views.create_post_view, name="create_post"),
    path("posts/<uuid:ref>/delete/", views.delete_own_post_view, name="delete_own_post"),
    path("posts/<uuid:ref>/like/", views.toggle_post_like_htmx, name="toggle_post_like"),
    path("posts/<uuid:ref>/comment/", views.add_post_comment_htmx, name="add_post_comment"),
    path("posts/<uuid:ref>/escalate/", views.escalate_post_to_report_view, name="escalate_post"),
    path("bookmarks/", views.bookmarks_list_view, name="bookmarks"),
    path("bookmarks/toggle/", views.toggle_bookmark_view, name="toggle_bookmark"),
]
