from django.db import models
from django.db.models import Q
from django.conf import settings

class ModerationCase(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open Queue"
        UNDER_REVIEW = "under_review", "Under Review"
        RESOLVED = "resolved", "Resolved"
        ESCALATED = "escalated", "Escalated"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    report = models.ForeignKey(
        "reports.ProblemReport",
        on_delete=models.CASCADE,
        related_name="moderation_cases"
    )
    assigned_moderator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_moderation_cases"
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN
    )
    priority = models.CharField(
        max_length=15,
        choices=Priority.choices,
        default=Priority.MEDIUM
    )
    opened_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-priority", "opened_at"]

    def __str__(self):
        return f"Case #{self.id} on Report: {self.report.title} ({self.get_status_display()})"

class ModerationAction(models.Model):
    case = models.ForeignKey(
        ModerationCase,
        on_delete=models.CASCADE,
        related_name="actions"
    )
    moderator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT
    )
    action = models.CharField(max_length=40, help_text="e.g. accepted, requested_info, linked, declined")
    reason = models.TextField()
    internal_notes = models.TextField(blank=True, help_text="Private moderator notes")
    before_state = models.CharField(max_length=40, blank=True)
    after_state = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.moderator.get_public_name()} - {self.action} on Case #{self.case.id}"

class AuditEvent(models.Model):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    action = models.CharField(max_length=100)
    target_type = models.CharField(max_length=80)
    target_id = models.CharField(max_length=80)
    details = models.JSONField(default=dict, blank=True)
    previous_data = models.JSONField(default=dict, blank=True)
    new_data = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {self.actor} -> {self.action} on {self.target_type}:{self.target_id}"


class ReportAppeal(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting independent review"
        REOPENED = "reopened", "Reopened for review"
        UPHELD = "upheld", "Original decision upheld"

    report = models.ForeignKey(
        "reports.ProblemReport",
        on_delete=models.CASCADE,
        related_name="appeals",
    )
    appellant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="report_appeals",
    )
    reason = models.TextField(max_length=2000)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    decision_reason = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_report_appeals",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("report",),
                condition=Q(status="pending"),
                name="one_pending_appeal_per_report",
            )
        ]

    def __str__(self):
        return f"Appeal for {self.report.public_reference} ({self.get_status_display()})"


class ModerationWorkUpdate(models.Model):
    """Publicly visible, evidence based update on work done for a report."""
    case = models.ForeignKey(ModerationCase, on_delete=models.CASCADE, related_name="work_updates")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="moderation_work_updates")
    summary = models.CharField(max_length=180)
    details = models.TextField(max_length=3000)
    evidence_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def confirmation_count(self):
        return self.responses.filter(response=ModerationWorkResponse.Response.CONFIRM).count()

    @property
    def dispute_count(self):
        return self.responses.filter(response=ModerationWorkResponse.Response.DISPUTE).count()

    @property
    def community_status(self):
        if self.dispute_count:
            return "community feedback raises a concern"
        if self.confirmation_count:
            return "community members confirmed this update"
        return "awaiting community feedback"


class ModerationWorkResponse(models.Model):
    class Response(models.TextChoices):
        CONFIRM = "confirm", "I can confirm this"
        DISPUTE = "dispute", "I see a concern"

    update = models.ForeignKey(ModerationWorkUpdate, on_delete=models.CASCADE, related_name="responses")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="work_update_responses")
    response = models.CharField(max_length=10, choices=Response.choices)
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("update", "user"), name="unique_work_update_response")]
        ordering = ["created_at"]


class ContentFlag(models.Model):
    class TargetType(models.TextChoices):
        POST = "post", "Community Post"
        POST_COMMENT = "post_comment", "Post Comment"
        THREAD = "thread", "Discussion Thread"
        COMMENT = "comment", "Discussion Comment"
        CHALLENGE = "challenge", "Challenge"

    class Reason(models.TextChoices):
        SPAM = "spam", "Spam or promotional abuse"
        ABUSE = "abuse", "Harassment or abuse"
        MISINFORMATION = "misinformation", "Misleading or fabricated claim"
        PRIVACY = "privacy", "Exposes private personal information"
        OFF_TOPIC = "off_topic", "Off-topic or disruptive"
        OTHER = "other", "Other concern"

    class Status(models.TextChoices):
        OPEN = "open", "Open for Review"
        RESOLVED = "resolved", "Resolved / Action Taken"
        DISMISSED = "dismissed", "Dismissed"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="content_flags",
    )
    target_type = models.CharField(max_length=30, choices=TargetType.choices, db_index=True)
    target_id = models.CharField(max_length=80, db_index=True)
    reason = models.CharField(max_length=25, choices=Reason.choices, default=Reason.OTHER)
    details = models.TextField(max_length=1500, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_content_flags",
    )
    resolution_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("reporter", "target_type", "target_id"),
                condition=models.Q(status="open"),
                name="unique_open_content_flag_per_reporter",
            ),
        ]

    def __str__(self):
        return f"Flag ({self.get_reason_display()}) on {self.target_type}:{self.target_id}"
