from django.urls import path
from . import views

app_name = "public"

urlpatterns = [
    path("", views.landing, name="landing"),
    path("api/map-markers/", views.api_map_markers, name="api_map_markers"),
    path("how-it-works/", views.how_it_works, name="how_it_works"),
    path("guidelines/", views.guidelines, name="guidelines"),
]
