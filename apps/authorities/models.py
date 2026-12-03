import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from apps.reports.storage import private_report_storage


class Authority(models.Model):
    class InstitutionType(models.TextChoices):
        MUNICIPAL_CORP = "municipal_corp", "Municipal Corporation"
        WARD_OFFICE = "ward_office", "Ward / Zonal Office"
        UTILITY_BOARD = "utility_board", "Public Utility / Water & Power Board"
        CIVIC_AGENCY = "civic_agency", "Civic / Transit / Regulatory Agency"

    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Pending verification"
        VERIFIED = "verified", "Verified institution"
        SUSPENDED = "suspended", "Verification suspended"

    name = models.CharField(max_length=180, unique=True)
    institution_type = models.CharField(
        max_length=30,
        choices=InstitutionType.choices,
        default=InstitutionType.MUNICIPAL_CORP,
    )
    jurisdiction = models.CharField(max_length=180)
    address = models.CharField(max_length=255, blank=True)
    locality = models.ForeignKey(
        "geography.Locality", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="authorities",
    )
    website = models.URLField(blank=True)
    verification_status = models.CharField(
        max_length=16, choices=VerificationStatus.choices, default=VerificationStatus.PENDING
    )
    verification_notes = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="verified_authorities",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if self.verification_status == self.VerificationStatus.VERIFIED and not self.verified_at:
            self.verified_at = timezone.now()
        if self.verification_status != self.VerificationStatus.VERIFIED:
            self.verified_at = None
            self.verified_by = None
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class InstitutionJurisdiction(models.Model):
    authority = models.ForeignKey(Authority, on_delete=models.CASCADE, related_name="jurisdictions")
    locality = models.ForeignKey(
        "geography.Locality", on_delete=models.CASCADE, related_name="institution_jurisdictions"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("authority", "locality"), name="unique_institution_jurisdiction"),
        ]
        ordering = ["authority__name", "locality__name"]

    def __str__(self):
        return f"{self.authority.name} -> {self.locality.name}"


class Department(models.Model):
    authority = models.ForeignKey(Authority, on_delete=models.CASCADE, related_name="departments")
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160, blank=True)
    responsibility = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("authority", "name"), name="unique_department_per_authority"),
        ]
        ordering = ["authority__name", "name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.authority.name})"


class AuthorityRepresentative(models.Model):
    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Pending Verification"
        VERIFIED = "verified", "Verified Representative"
        SUSPENDED = "suspended", "Suspended"

    authority = models.ForeignKey(Authority, on_delete=models.CASCADE, related_name="representatives")
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="representatives"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="authority_representations"
    )
    title = models.CharField(max_length=120, blank=True)
    jurisdictions = models.ManyToManyField(
        "geography.Locality", blank=True, related_name="authority_representatives"
    )
    verification_status = models.CharField(
        max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.PENDING
    )
    is_active = models.BooleanField(default=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="verified_authority_representatives",
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("authority", "user")

    @property
    def is_verified(self):
        return bool(
            self.is_active
            and self.verification_status == self.VerificationStatus.VERIFIED
            and self.verified_by_id
            and self.verified_at
        )

    def has_jurisdiction_for(self, locality):
        if not self.is_verified or self.authority.verification_status != Authority.VerificationStatus.VERIFIED:
            return False
        if not locality:
            return True
        rep_jurisdiction_ids = set(self.jurisdictions.values_list("id", flat=True))
        if rep_jurisdiction_ids:
            return locality.id in rep_jurisdiction_ids
        inst_jurisdiction_ids = set(self.authority.jurisdictions.values_list("locality_id", flat=True))
        if inst_jurisdiction_ids:
            return locality.id in inst_jurisdiction_ids
        if self.authority.locality_id:
            return self.authority.locality_id == locality.id
        return True

    def save(self, *args, **kwargs):
        if self.verified_by_id:
            if not self.verified_at:
                self.verified_at = timezone.now()
            if self.is_active and self.verification_status == self.VerificationStatus.PENDING:
                self.verification_status = self.VerificationStatus.VERIFIED
        if not self.is_active or self.verification_status == self.VerificationStatus.SUSPENDED:
            self.verified_by = None
            self.verified_at = None
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.get_public_name()} — {self.authority.name}"


class AuthorityCase(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", "Escalated (Awaiting Assignment)"
        ASSIGNED = "assigned", "Assigned to Department"
        ACKNOWLEDGED = "acknowledged", "Acknowledged by Authority"
        UNDER_REVIEW = "under_review", "Under Technical Review"
        ACTION_PLANNED = "action_planned", "Action Plan Scheduled"
        IN_PROGRESS = "in_progress", "Field Work in Progress"
        COMPLETION_SUBMITTED = "completion_submitted", "Completion Claim Submitted"
        CLOSED = "closed", "Closed"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    public_reference = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, db_index=True)
    problem_report = models.ForeignKey(
        "reports.ProblemReport", on_delete=models.CASCADE, related_name="authority_cases"
    )
    authority = models.ForeignKey(Authority, on_delete=models.PROTECT, related_name="cases")
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="cases"
    )
    locality = models.ForeignKey(
        "geography.Locality", on_delete=models.SET_NULL, null=True, blank=True, related_name="authority_cases"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="escalated_authority_cases"
    )
    assigned_rep = models.ForeignKey(
        AuthorityRepresentative, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_cases"
    )
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.CREATED, db_index=True)
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.MEDIUM)
    escalation_reason = models.TextField(max_length=2000)
    proposed_action_plan = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Case {str(self.public_reference)[:8]} — {self.authority.name} ({self.get_status_display()})"


class AuthorityResponse(models.Model):
    class ResponseType(models.TextChoices):
        ACKNOWLEDGEMENT = "acknowledgement", "Acknowledgement"
        UPDATE = "update", "Progress update"
        DECISION = "decision", "Decision"
        COMMITMENT = "commitment", "Commitment"
        CORRECTION = "correction", "Correction"

    challenge = models.ForeignKey(
        "challenges.Challenge", on_delete=models.CASCADE, null=True, blank=True, related_name="authority_responses"
    )
    authority_case = models.ForeignKey(
        AuthorityCase, on_delete=models.CASCADE, null=True, blank=True, related_name="responses"
    )
    authority = models.ForeignKey(Authority, on_delete=models.PROTECT, related_name="responses")
    representative = models.ForeignKey(
        AuthorityRepresentative, on_delete=models.PROTECT, related_name="responses"
    )
    response_type = models.CharField(max_length=20, choices=ResponseType.choices)
    content = models.TextField(max_length=4000)
    external_reference = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        if self.representative_id and self.authority_id and self.representative.authority_id != self.authority_id:
            raise ValidationError({"representative": "This representative is not assigned to the selected authority."})

    def __str__(self):
        target = self.challenge.title if self.challenge_id else (
            f"Case {str(self.authority_case.public_reference)[:8]}" if self.authority_case_id else "General"
        )
        return f"{self.authority.name}: {target}"


class AuthorityProgress(models.Model):
    authority_case = models.ForeignKey(
        AuthorityCase, on_delete=models.CASCADE, related_name="progress_logs"
    )
    representative = models.ForeignKey(
        AuthorityRepresentative, on_delete=models.PROTECT, related_name="progress_logs"
    )
    progress_description = models.TextField(max_length=3000)
    status = models.CharField(max_length=30, choices=AuthorityCase.Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Progress ({self.get_status_display()}) on {self.authority_case.public_reference}"


class AuthorityDocument(models.Model):
    class DocumentType(models.TextChoices):
        LETTER = "letter", "Official Letter / Notice"
        WORK_ORDER = "work_order", "Work Order"
        INSPECTION = "inspection", "Field Inspection Report"
        COMPLETION_REPORT = "completion_report", "Completion Certificate / Report"
        OTHER = "other", "Other Official Attachment"

    authority_case = models.ForeignKey(
        AuthorityCase, on_delete=models.CASCADE, related_name="documents"
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="authority_documents"
    )
    file = models.FileField(upload_to="authority_docs/%Y/%m/", storage=private_report_storage)
    document_type = models.CharField(max_length=30, choices=DocumentType.choices, default=DocumentType.LETTER)
    description = models.CharField(max_length=255, blank=True)
    is_public = models.BooleanField(default=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.get_document_type_display()} ({self.authority_case.public_reference})"
