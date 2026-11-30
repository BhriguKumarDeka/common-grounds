import uuid
from django.db import models
from django.conf import settings
from .storage import private_report_storage

class ProblemReport(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted (Awaiting Review)"
        UNDER_REVIEW = "under_review", "Under Review"
        NEEDS_INFO = "needs_information", "Needs Clarification"
        ACCEPTED = "accepted", "Accepted for Challenge Consideration"
        LINKED = "linked", "Linked / Merged"
        DECLINED = "declined", "Declined"

    class Recurrence(models.TextChoices):
        ONE_TIME = "one_time", "One-time incident"
        RECURRING = "recurring", "Occurs periodically"
        CONTINUOUS = "continuous", "Ongoing / Constant"

    public_reference = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        unique=True,
        db_index=True
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="problem_reports"
    )
    category = models.ForeignKey(
        "taxonomy.Category",
        on_delete=models.PROTECT,
        related_name="reports"
    )
    locality = models.ForeignKey(
        "geography.Locality",
        on_delete=models.PROTECT,
        related_name="reports"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(help_text="What have you noticed? Context and observations.")
    affected_group = models.CharField(
        max_length=200,
        help_text="Who or what is most affected? (e.g. school children, local pedestrians)"
    )
    recurrence = models.CharField(
        max_length=20,
        choices=Recurrence.choices,
        default=Recurrence.RECURRING
    )
    approximate_location = models.CharField(
        max_length=255,
        blank=True,
        help_text="Landmark or general neighbourhood description (exact home addresses avoided for privacy)"
    )
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Optional geographic coordinate"
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Optional geographic coordinate"
    )
    has_map_pin = models.BooleanField(default=False)
    location_public = models.BooleanField(
        default=False,
        help_text="Allow the exact map pin to appear on public maps and report cards.",
    )
    image = models.ImageField(
        upload_to="reports/%Y/%m/",
        null=True,
        blank=True,
        help_text="Optional photo of the issue",
        storage=private_report_storage,
    )
    image_url = models.URLField(blank=True, help_text="Optional external artwork/photo URL")

    def get_image_url(self):
        if self.image:
            return self.image.url
        return self.image_url or ""

    def get_public_image_url(self):
        """Return a report image only when its evidence record is public."""
        if not self.image:
            return self.image_url or ""

        evidence = next(
            (item for item in self.evidence.all() if item.file.name == self.image.name),
            None,
        )
        if evidence and evidence.visibility == ReportEvidence.Visibility.PUBLIC:
            return self.image.url
        return ""
    endorsements = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="endorsed_reports"
    )
    public_alias = models.CharField(
        max_length=80,
        blank=True,
        help_text="Optional pseudonym for this report"
    )
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.SUBMITTED,
        db_index=True
    )
    clarification_notes = models.TextField(blank=True, help_text="Moderator query or submitter clarification")
    decline_reason = models.TextField(blank=True)
    
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Problem Report"
        verbose_name_plural = "Problem Reports"
        ordering = ["-submitted_at"]
        indexes = [
            models.Index(fields=["status", "category", "locality", "submitted_at"]),
        ]

    def get_attribution(self):
        if self.public_alias:
            return self.public_alias
        return self.submitted_by.get_public_name()

    def get_endorsements_count(self):
        return self.endorsements.count()

    def __str__(self):
        return f"[{self.get_status_display()}] {self.title}"


PUBLIC_REPORT_STATUSES = (
    ProblemReport.Status.ACCEPTED,
    ProblemReport.Status.LINKED,
)

REVIEW_QUEUE_STATUSES = (
    ProblemReport.Status.SUBMITTED,
    ProblemReport.Status.UNDER_REVIEW,
    ProblemReport.Status.NEEDS_INFO,
)

COMMUNITY_BACKED_ENDORSEMENTS = 5

class ReportEvidence(models.Model):
    class Visibility(models.TextChoices):
        PUBLIC = "public", "Publicly visible"
        RESTRICTED = "restricted", "Restricted to reviewers & stewards"

    problem_report = models.ForeignKey(
        ProblemReport,
        on_delete=models.CASCADE,
        related_name="evidence"
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="uploaded_evidence"
    )
    file = models.FileField(upload_to="evidence/%Y/%m/", storage=private_report_storage)
    description = models.CharField(max_length=255, blank=True)
    media_type = models.CharField(max_length=50, blank=True)
    visibility = models.CharField(
        max_length=20,
        choices=Visibility.choices,
        default=Visibility.RESTRICTED
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Report Evidence"
        verbose_name_plural = "Report Evidence"
        ordering = ["uploaded_at"]

    def __str__(self):
        return f"Evidence for #{self.problem_report.public_reference} ({self.file.name})"

    def get_access_url(self):
        return self.file.url

class ReportRelation(models.Model):
    class RelationType(models.TextChoices):
        DUPLICATE = "duplicate", "Duplicate report"
        RELATED = "related", "Related issue in same locality/theme"
        ADDITIONAL_EVIDENCE = "additional_evidence", "Provides additional evidence for"

    source_report = models.ForeignKey(
        ProblemReport,
        on_delete=models.CASCADE,
        related_name="outgoing_relations"
    )
    related_report = models.ForeignKey(
        ProblemReport,
        on_delete=models.CASCADE,
        related_name="incoming_relations"
    )
    relation_type = models.CharField(
        max_length=30,
        choices=RelationType.choices,
        default=RelationType.RELATED
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Report Relation"
        verbose_name_plural = "Report Relations"
        unique_together = ("source_report", "related_report")

    def __str__(self):
        return f"{self.source_report.title} -> {self.get_relation_type_display()} -> {self.related_report.title}"


class ReportFolder(models.Model):
    """Moderator-created group for reports about the same local issue."""

    name = models.CharField(max_length=180)
    summary = models.CharField(max_length=500, blank=True)
    reports = models.ManyToManyField(ProblemReport, related_name="folders")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_report_folders",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.name
