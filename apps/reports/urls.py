from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path("private-file/<path:name>", views.private_report_file_view, name="private_file"),
    path("new/", views.report_wizard_view, name="report_wizard"),
    path("quick-create/", views.quick_create_report, name="quick_create"),
    path("my-reports/", views.my_reports_view, name="my_reports"),
    path("track/<uuid:ref>/", views.report_tracking_view, name="report_tracking"),
    path("track/<uuid:ref>/appeal/", views.submit_report_appeal, name="submit_appeal"),
    path("suggest-related/", views.suggest_related_htmx, name="suggest_related"),
    path("<uuid:ref>/endorse/", views.endorse_report_htmx, name="endorse"),
]
