import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class CompletionSubmission(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under Moderator Review"
        ACCEPTED = "accepted", "Verified & Accepted"
        REJECTED = "rejected", "Rejected"
        INSUFFICIENT_EVIDENCE = "insufficient_evidence", "Insufficient Evidence"
        DISPUTED = "disputed", "Disputed by Community"

    public_reference = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        unique=True,
        db_index=True,
    )
    authority_case = models.ForeignKey(
        "authorities.AuthorityCase",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="completion_submissions",
    )
    challenge = models.ForeignKey(
        "challenges.Challenge",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="completion_submissions",
    )
    problem_report = models.ForeignKey(
        "reports.ProblemReport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="completion_submissions",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="completion_submissions",
    )
    completion_description = models.TextField()
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.SUBMITTED,
        db_index=True,
    )
    republished_post = models.ForeignKey(
        "social.Post",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="republished_completions",
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"Completion {str(self.public_reference)[:8]} ({self.get_status_display()})"

    @property
    def target_title(self):
        if self.authority_case_id:
            return self.authority_case.problem_report.title
        if self.challenge_id:
            return self.challenge.title
        if self.problem_report_id:
            return self.problem_report.title
        return f"Completion {str(self.public_reference)[:8]}"

    @property
    def confirm_count(self):
        return self.community_reviews.filter(feedback_type=CommunityReview.FeedbackType.CONFIRM).count()

    @property
    def dispute_count(self):
        return self.community_reviews.filter(feedback_type=CommunityReview.FeedbackType.DISPUTE).count()


class CompletionEvidence(models.Model):
    class EvidenceType(models.TextChoices):
        BEFORE_PHOTO = "before_photo", "Before Photo"
        AFTER_PHOTO = "after_photo", "After Photo"
        DOCUMENT = "document", "Official Document"
        FIELD_REPORT = "field_report", "Field Inspection Report"

    submission = models.ForeignKey(
        CompletionSubmission,
        on_delete=models.CASCADE,
        related_name="evidences",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="completion_evidences",
    )
    file = models.FileField(upload_to="impact/evidence/%Y/%m/")
    evidence_type = models.CharField(
        max_length=25,
        choices=EvidenceType.choices,
        default=EvidenceType.AFTER_PHOTO,
    )
    description = models.CharField(max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at"]

    def __str__(self):
        return f"{self.get_evidence_type_display()} for {self.submission_id}"


class CompletionVerification(models.Model):
    class Decision(models.TextChoices):
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        INSUFFICIENT_EVIDENCE = "insufficient_evidence", "Insufficient Evidence"
        DISPUTED = "disputed", "Disputed"

    submission = models.ForeignKey(
        CompletionSubmission,
        on_delete=models.CASCADE,
        related_name="verifications",
    )
    moderator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="completion_verifications",
    )
    decision = models.CharField(max_length=30, choices=Decision.choices)
    remarks = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-reviewed_at"]

    def clean(self):
        if self.submission_id and self.moderator_id == self.submission.submitted_by_id:
            raise ValidationError("The submitter cannot verify their own completion submission.")

    def __str__(self):
        return f"{self.get_decision_display()} by {self.moderator} on {self.submission_id}"


class CommunityReview(models.Model):
    class FeedbackType(models.TextChoices):
        CONFIRM = "confirm", "Confirm Resolution"
        DISPUTE = "dispute", "Dispute Resolution"

    submission = models.ForeignKey(
        CompletionSubmission,
        on_delete=models.CASCADE,
        related_name="community_reviews",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_reviews",
    )
    feedback_type = models.CharField(max_length=20, choices=FeedbackType.choices)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["submission", "user"],
                name="unique_community_review_per_user_submission",
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.get_feedback_type_display()} ({self.submission_id})"


class ImpactReceipt(models.Model):
    public_reference = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        unique=True,
        db_index=True,
    )
    problem_report = models.ForeignKey(
        "reports.ProblemReport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="impact_receipts",
    )
    challenge = models.ForeignKey(
        "challenges.Challenge",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="impact_receipts",
    )
    authority_case = models.ForeignKey(
        "authorities.AuthorityCase",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="impact_receipts",
    )
    completion_submission = models.ForeignKey(
        CompletionSubmission,
        on_delete=models.CASCADE,
        related_name="impact_receipts",
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="verified_impact_receipts",
    )
    summary = models.TextField()
    impact_metrics = models.JSONField(default=dict, blank=True)
    published_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-published_at"]

    def __str__(self):
        return f"Impact Receipt {str(self.public_reference)[:8]}"
