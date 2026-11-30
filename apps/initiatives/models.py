from django.conf import settings
from django.db import models


class Initiative(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PLANNED = "planned", "Planned"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"
        DISCONTINUED = "discontinued", "Discontinued"

    challenge = models.ForeignKey(
        "challenges.Challenge", on_delete=models.CASCADE, related_name="initiatives"
    )
    title = models.CharField(max_length=180)
    purpose = models.TextField(max_length=3000)
    intended_outcome = models.TextField(max_length=2000)
    lead = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="led_initiatives"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_initiatives"
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    target_date = models.DateField(null=True, blank=True)
    result_summary = models.TextField(blank=True, max_length=3000)
    limitations = models.TextField(blank=True, max_length=2000)
    next_steps = models.TextField(blank=True, max_length=2000)
    verification_status = models.CharField(
        max_length=32,
        choices=[
            ("claimed", "Completion claimed"),
            ("evidence_review", "Evidence reviewed"),
            ("community_corroborated", "Community corroborated"),
            ("independently_verified", "Independently verified"),
            ("disputed", "Outcome disputed"),
        ],
        default="claimed",
    )
    verification_notes = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="verified_initiative_outcomes",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} — {self.challenge.title}"


class InitiativeUpdate(models.Model):
    initiative = models.ForeignKey(Initiative, on_delete=models.CASCADE, related_name="updates")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=150)
    content = models.TextField(max_length=3000)
    previous_status = models.CharField(max_length=16, blank=True)
    new_status = models.CharField(max_length=16, blank=True, choices=Initiative.Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} — {self.initiative.title}"
