from django.contrib import admin
from .models import (
    Challenge,
    ChallengeSource,
    ChallengeNeed,
    ChallengeFollow,
    Milestone,
    ChallengeUpdate,
    OutcomeReport,
)

class ChallengeSourceInline(admin.TabularInline):
    model = ChallengeSource
    extra = 0

class ChallengeNeedInline(admin.TabularInline):
    model = ChallengeNeed
    extra = 0

class MilestoneInline(admin.TabularInline):
    model = Milestone
    extra = 0

@admin.register(Challenge)
class ChallengeAdmin(admin.ModelAdmin):
    list_display = ("title", "stage", "category", "locality", "steward", "published_at")
    list_filter = ("stage", "category", "locality")
    search_fields = ("title", "problem_statement", "desired_outcome")
    prepopulated_fields = {"slug": ("title",)}
    inlines = (ChallengeSourceInline, ChallengeNeedInline, MilestoneInline)

@admin.register(ChallengeNeed)
class ChallengeNeedAdmin(admin.ModelAdmin):
    list_display = ("title", "challenge", "contribution_type", "positions_available", "is_open")
    list_filter = ("contribution_type", "is_open")

@admin.register(Milestone)
class MilestoneAdmin(admin.ModelAdmin):
    list_display = ("title", "challenge", "status", "target_date")
    list_filter = ("status",)

@admin.register(ChallengeUpdate)
class ChallengeUpdateAdmin(admin.ModelAdmin):
    list_display = ("title", "challenge", "author", "update_type", "created_at")
    list_filter = ("update_type",)

@admin.register(OutcomeReport)
class OutcomeReportAdmin(admin.ModelAdmin):
    list_display = ("challenge", "classification", "verification_status", "verified_by", "published_at")
    list_filter = ("classification", "verification_status")
    readonly_fields = ("verified_by", "verified_at", "published_at")
