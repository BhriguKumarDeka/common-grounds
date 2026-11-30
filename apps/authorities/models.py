from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Authority(models.Model):
    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Pending verification"
        VERIFIED = "verified", "Verified institution"
        SUSPENDED = "suspended", "Verification suspended"

    name = models.CharField(max_length=180, unique=True)
    jurisdiction = models.CharField(max_length=180)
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


class AuthorityRepresentative(models.Model):
    authority = models.ForeignKey(Authority, on_delete=models.CASCADE, related_name="representatives")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="authority_representations"
    )
    title = models.CharField(max_length=120, blank=True)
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
        return bool(self.is_active and self.verified_by_id and self.verified_at)

    def save(self, *args, **kwargs):
        if self.verified_by_id and not self.verified_at:
            self.verified_at = timezone.now()
        if not self.is_active:
            self.verified_by = None
            self.verified_at = None
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.get_public_name()} — {self.authority.name}"


class AuthorityResponse(models.Model):
    class ResponseType(models.TextChoices):
        ACKNOWLEDGEMENT = "acknowledgement", "Acknowledgement"
        UPDATE = "update", "Progress update"
        DECISION = "decision", "Decision"
        COMMITMENT = "commitment", "Commitment"
        CORRECTION = "correction", "Correction"

    challenge = models.ForeignKey(
        "challenges.Challenge", on_delete=models.CASCADE, related_name="authority_responses"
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
        return f"{self.authority.name}: {self.challenge.title}"
