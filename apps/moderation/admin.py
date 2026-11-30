from django.contrib import admin
from .models import ModerationCase, ModerationAction, AuditEvent, ReportAppeal

class ModerationActionInline(admin.TabularInline):
    model = ModerationAction
    extra = 0
    readonly_fields = ("created_at",)

@admin.register(ModerationCase)
class ModerationCaseAdmin(admin.ModelAdmin):
    list_display = ("id", "report", "assigned_moderator", "status", "priority", "opened_at")
    list_filter = ("status", "priority")
    inlines = (ModerationActionInline,)

@admin.register(ModerationAction)
class ModerationActionAdmin(admin.ModelAdmin):
    list_display = ("case", "moderator", "action", "created_at")
    list_filter = ("action",)

@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "actor", "action", "target_type", "target_id")
    list_filter = ("action", "target_type")
    readonly_fields = ("timestamp", "actor", "action", "target_type", "target_id", "details")


@admin.register(ReportAppeal)
class ReportAppealAdmin(admin.ModelAdmin):
    list_display = ("report", "appellant", "status", "reviewed_by", "created_at", "reviewed_at")
    list_filter = ("status",)
    search_fields = ("report__title", "appellant__email", "reason")
    readonly_fields = tuple(field.name for field in ReportAppeal._meta.fields)

    def has_add_permission(self, request):
        return False
