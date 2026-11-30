from django.urls import path

from . import views

app_name = "authorities"

urlpatterns = [
    path("challenge/<slug:challenge_slug>/<int:authority_id>/respond/", views.submit_authority_response_view, name="respond"),
]
