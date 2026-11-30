from django.urls import path

from . import views

app_name = "initiatives"

urlpatterns = [
    path("challenge/<slug:challenge_slug>/new/", views.create_initiative_view, name="create"),
    path("<int:initiative_id>/", views.initiative_detail_view, name="detail"),
    path("<int:initiative_id>/updates/", views.add_initiative_update_view, name="add_update"),
    path("<int:initiative_id>/teams/", views.update_initiative_teams_view, name="update_teams"),
    path("<int:initiative_id>/outcome/", views.publish_initiative_outcome_view, name="outcome"),
    path("<int:initiative_id>/outcome-review/", views.review_initiative_outcome_view, name="outcome_review"),
]
