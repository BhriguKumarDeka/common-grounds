from django.urls import path
from . import views

app_name = "public"

urlpatterns = [
    path("", views.landing_view, name="landing"),
    path("feed/", views.hub_view, name="feed"),
    path("api/map-markers/", views.api_map_markers, name="api_map_markers"),
    path("artic-image/<str:image_id>/<int:size>/", views.artic_image_proxy, name="artic_image_proxy"),
    path("avatar-image/<str:gender>/<int:idx>/", views.avatar_image_proxy, name="avatar_image_proxy"),
    path("how-it-works/", views.how_it_works, name="how_it_works"),
    path("guidelines/", views.guidelines, name="guidelines"),
]
