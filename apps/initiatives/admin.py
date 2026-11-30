from django.contrib import admin

from .models import Initiative, InitiativeUpdate


class InitiativeUpdateInline(admin.TabularInline):
    model = InitiativeUpdate
    extra = 0
    readonly_fields = ("author", "previous_status", "new_status", "created_at")

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Initiative)
class InitiativeAdmin(admin.ModelAdmin):
    list_display = ("title", "challenge", "lead", "status", "target_date", "updated_at")
    list_filter = ("status",)
    search_fields = ("title", "challenge__title", "purpose")
    inlines = (InitiativeUpdateInline,)
    readonly_fields = ("verification_status", "verification_notes", "verified_by", "verified_at", "created_at", "updated_at")
