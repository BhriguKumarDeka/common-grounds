from django.contrib import admin
from .models import ProblemReport, ReportEvidence, ReportRelation

class ReportEvidenceInline(admin.TabularInline):
    model = ReportEvidence
    extra = 0

@admin.register(ProblemReport)
class ProblemReportAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "locality", "status", "submitted_by", "submitted_at")
    list_filter = ("status", "category", "locality", "recurrence")
    search_fields = ("title", "description", "affected_group", "public_reference")
    readonly_fields = ("public_reference", "submitted_at", "updated_at")
    inlines = (ReportEvidenceInline,)

@admin.register(ReportEvidence)
class ReportEvidenceAdmin(admin.ModelAdmin):
    list_display = ("problem_report", "file", "visibility", "uploaded_by", "uploaded_at")
    list_filter = ("visibility",)

@admin.register(ReportRelation)
class ReportRelationAdmin(admin.ModelAdmin):
    list_display = ("source_report", "relation_type", "related_report", "created_at")
    list_filter = ("relation_type",)
