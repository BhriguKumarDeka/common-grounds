import uuid
from django.db import models
from django.conf import settings
from django.utils.text import slugify
from django.core.validators import MinValueValidator, MaxValueValidator

class Challenge(models.Model):
    class Stage(models.TextChoices):
        DRAFT = "draft", "Draft Brief"
        UNDER_REVIEW = "under_review", "Under Review"
        OPEN_CONTRIBUTIONS = "open_contributions", "Open for Contributions"
        TEAM_FORMATION = "team_formation", "Team Formation"
        SOLUTION_DEV = "solution_development", "Solution Development"
        PILOT_PLANNED = "pilot_planned", "Pilot Planned"
        PILOT_ACTIVE = "pilot_active", "Pilot Active"
        OUTCOME_PUBLISHED = "outcome_published", "Outcome Published"
        PAUSED = "paused", "Paused"
        CLOSED = "closed", "Closed"

    public_reference = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        unique=True,
        db_index=True
    )
    slug = models.SlugField(max_length=220, unique=True, db_index=True)
    title = models.CharField(max_length=200)
    problem_statement = models.TextField(help_text="What needs to change? Concrete problem definition.")
    background = models.TextField(help_text="Why does this issue matter? Locality context.")
    desired_outcome = models.TextField(help_text="Clear definition of success and target improvement.")
    scope_in = models.TextField(help_text="What is within our collective control/scope.")
    scope_out = models.TextField(help_text="What is explicitly outside scope (e.g. emergency services, statutory enforcement).")

    category = models.ForeignKey(
        "taxonomy.Category",
        on_delete=models.PROTECT,
        related_name="challenges"
    )
    locality = models.ForeignKey(
        "geography.Locality",
        on_delete=models.PROTECT,
        related_name="challenges"
    )
    steward = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="stewarded_challenges",
        help_text="Accountable challenge coordinator"
    )
    stage = models.CharField(
        max_length=30,
        choices=Stage.choices,
        default=Stage.DRAFT,
        db_index=True
    )
    is_public = models.BooleanField(default=True)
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
    priority_severity = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    priority_impact = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    priority_urgency = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    priority_evidence = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    priority_reason = models.TextField(blank=True)
    urgent_review = models.BooleanField(default=False)
    urgent_review_reason = models.TextField(blank=True)
    priority_updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="priority_assessments",
    )
    priority_updated_at = models.DateTimeField(null=True, blank=True)
    image = models.ImageField(
        upload_to="challenges/%Y/%m/",
        null=True,
        blank=True,
        help_text="Cover visual for the initiative"
    )
    image_url = models.URLField(blank=True, help_text="Optional external cover visual URL")

    def get_image_url(self):
        if self.image:
            return self.image.url
        return self.image_url or ""

    @property
    def priority_score(self):
        factors = (
            self.priority_severity,
            self.priority_impact,
            self.priority_urgency,
            self.priority_evidence,
        )
        if any(value is None for value in factors):
            return None
        weighted = (
            self.priority_severity * 0.30
            + self.priority_impact * 0.25
            + self.priority_urgency * 0.20
            + self.priority_evidence * 0.25
        )
        return round(weighted / 5 * 100)
    endorsements = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="endorsed_challenges"
    )
    published_at = models.DateTimeField(null=True, blank=True)
    review_date = models.DateField(null=True, blank=True, help_text="Target milestone review date")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Challenge"
        verbose_name_plural = "Challenges"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["stage", "category", "locality", "published_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            self.slug = f"{base_slug[:180]}-{str(self.public_reference)[:8]}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.get_stage_display()}] {self.title}"

class ChallengeSource(models.Model):
    class RelationshipType(models.TextChoices):
        LINKED = "linked", "Linked (Related Reference)"
        TRANSFERRED = "transferred", "Transferred (Primary Resolution)"

    challenge = models.ForeignKey(
        Challenge,
        on_delete=models.CASCADE,
        related_name="sources"
    )
    problem_report = models.ForeignKey(
        "reports.ProblemReport",
        on_delete=models.CASCADE,
        related_name="challenge_links"
    )
    relationship_type = models.CharField(
        max_length=20,
        choices=RelationshipType.choices,
        default=RelationshipType.LINKED,
    )
    linked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True
    )
    relationship_note = models.CharField(max_length=255, blank=True)
    linked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Challenge Source Report"
        verbose_name_plural = "Challenge Source Reports"
        unique_together = ("challenge", "problem_report")

    def __str__(self):
        return f"Challenge '{self.challenge.title}' <- Report #{self.problem_report.public_reference}"

class ChallengeNeed(models.Model):
    class ContributionType(models.TextChoices):
        VOLUNTEER = "volunteer", "Community Volunteer"
        RESEARCH = "research", "Research & Data Gathering"
        TECHNICAL = "technical", "Technical / Engineering"
        EXPERT = "domain_expert", "Domain Expert / Advisory"
        RESOURCES = "resources", "Materials / Venue / Resources"

    challenge = models.ForeignKey(
        Challenge,
        on_delete=models.CASCADE,
        related_name="contribution_needs"
    )
    title = models.CharField(max_length=150)
    description = models.TextField()
    contribution_type = models.CharField(
        max_length=25,
        choices=ContributionType.choices,
        default=ContributionType.VOLUNTEER
    )
    required_skills = models.ManyToManyField(
        "accounts.Skill",
        blank=True,
        related_name="challenge_needs"
    )
    positions_available = models.PositiveSmallIntegerField(default=1)
    commitment = models.CharField(max_length=80, blank=True, help_text="e.g. 2-3 hours/week")
    is_open = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Challenge Contribution Need"
        verbose_name_plural = "Challenge Contribution Needs"

    def __str__(self):
        return f"{self.title} ({self.get_contribution_type_display()})"

class ChallengeFollow(models.Model):
    challenge = models.ForeignKey(
        Challenge,
        on_delete=models.CASCADE,
        related_name="followers"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="followed_challenges"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("challenge", "user")

    def __str__(self):
        return f"{self.user} follows {self.challenge}"

class Milestone(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        DELAYED = "delayed", "Delayed"

    challenge = models.ForeignKey(
        Challenge,
        on_delete=models.CASCADE,
        related_name="milestones"
    )
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    target_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "target_date"]

    def __str__(self):
        return f"{self.challenge.title} - {self.title} ({self.get_status_display()})"

class ChallengeUpdate(models.Model):
    class UpdateType(models.TextChoices):
        GENERAL = "general", "General Progress"
        MILESTONE = "milestone", "Milestone Achieved"
        DECISION = "decision", "Steward Decision"
        BLOCKER = "blocker", "Dependency / Blocker"

    challenge = models.ForeignKey(
        Challenge,
        on_delete=models.CASCADE,
        related_name="updates"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )
    title = models.CharField(max_length=150)
    content = models.TextField()
    update_type = models.CharField(
        max_length=20,
        choices=UpdateType.choices,
        default=UpdateType.GENERAL
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Update: {self.title} on {self.challenge.title}"

class OutcomeReport(models.Model):
    class VerificationStatus(models.TextChoices):
        CLAIMED = "claimed", "Completion claimed"
        EVIDENCE_REVIEW = "evidence_review", "Evidence reviewed"
        COMMUNITY_CORROBORATED = "community_corroborated", "Community corroborated"
        INDEPENDENTLY_VERIFIED = "independently_verified", "Independently verified"
        DISPUTED = "disputed", "Outcome disputed"

    class Classification(models.TextChoices):
        SUCCESSFUL = "successful", "Successful with Evidence"
        PARTIAL = "partial", "Partially Achieved"
        INCONCLUSIVE = "inconclusive", "Inconclusive"
        NOT_IMPLEMENTED = "not_implemented", "Not Implemented"
        DISCONTINUED = "discontinued", "Discontinued"

    challenge = models.OneToOneField(
        Challenge,
        on_delete=models.CASCADE,
        related_name="outcome_report"
    )
    approach = models.TextField(help_text="What was attempted?")
    participants = models.TextField(help_text="Who participated, organizations, community members.")
    activities = models.TextField(help_text="What was actually done?")
    results = models.TextField(help_text="What changed compared to baseline?")
    limitations = models.TextField(help_text="What remains unresolved or uncertain?")
    next_steps = models.TextField(help_text="What should happen next?")
    classification = models.CharField(
        max_length=25,
        choices=Classification.choices,
        default=Classification.SUCCESSFUL
    )
    verification_status = models.CharField(
        max_length=32,
        choices=VerificationStatus.choices,
        default=VerificationStatus.CLAIMED,
    )
    verification_notes = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_outcomes",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Outcome Report: {self.challenge.title} ({self.get_classification_display()})"
