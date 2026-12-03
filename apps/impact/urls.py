from django.urls import path
from . import views

app_name = "impact"

urlpatterns = [
    path("", views.impact_archive_view, name="archive"),
    path("submit/", views.submit_completion_view, name="submit_completion"),
    path("submissions/<uuid:ref>/", views.submission_detail_view, name="submission_detail"),
    path("submissions/<uuid:ref>/republish/", views.republish_completion_view, name="republish_completion"),
    path("submissions/<uuid:ref>/verify/", views.verify_completion_view, name="verify_completion"),
    path("submissions/<uuid:ref>/review/", views.community_review_view, name="community_review"),
    path("receipts/<uuid:ref>/", views.receipt_detail_view, name="receipt_detail"),
]
