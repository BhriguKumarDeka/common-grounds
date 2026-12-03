from django.contrib import admin
from .models import (
    CompletionSubmission,
    CompletionEvidence,
    CompletionVerification,
    CommunityReview,
    ImpactReceipt,
)


@admin.register(CompletionSubmission)
class CompletionSubmissionAdmin(admin.ModelAdmin):
    list_display = ("public_reference", "submitted_by", "status", "submitted_at")
    list_filter = ("status",)
    readonly_fields = ("public_reference", "submitted_at", "updated_at")


@admin.register(CompletionEvidence)
class CompletionEvidenceAdmin(admin.ModelAdmin):
    list_display = ("submission", "evidence_type", "uploaded_by", "uploaded_at")
    list_filter = ("evidence_type",)


@admin.register(CompletionVerification)
class CompletionVerificationAdmin(admin.ModelAdmin):
    list_display = ("submission", "moderator", "decision", "reviewed_at")
    list_filter = ("decision",)


@admin.register(CommunityReview)
class CommunityReviewAdmin(admin.ModelAdmin):
    list_display = ("submission", "user", "feedback_type", "created_at")
    list_filter = ("feedback_type",)


@admin.register(ImpactReceipt)
class ImpactReceiptAdmin(admin.ModelAdmin):
    list_display = ("public_reference", "verified_by", "published_at")
    readonly_fields = ("public_reference",)
