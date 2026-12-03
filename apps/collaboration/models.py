import uuid
from django.core.exceptions import ValidationError
from django.db import models
from django.conf import settings

class SolutionProposal(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        UNDER_EVALUATION = "under_evaluation", "Under Evaluation"
        NEEDS_REVISION = "needs_revision", "Needs Revision"
        SHORTLISTED = "shortlisted", "Shortlisted"
        PILOT_SELECTED = "pilot_selected", "Selected for Pilot"
        NOT_SELECTED = "not_selected", "Not Selected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    public_reference = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        unique=True,
        db_index=True
    )
    challenge = models.ForeignKey(
        "challenges.Challenge",
        on_delete=models.CASCADE,
        related_name="proposals"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="submitted_proposals"
    )
    title = models.CharField(max_length=200)
    approach = models.TextField(help_text="How it addresses the problem and why it may work.")
    expected_benefits = models.TextField(help_text="Who benefits and what improvement is expected.")
    requirements = models.TextField(help_text="Required skills, materials, partners, permissions.")
    risks = models.TextField(help_text="Assumptions, constraints, risks, and limitations.")
    success_measure = models.TextField(help_text="How success could be verified and measured.")
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.SUBMITTED
    )
    feedback_reason = models.TextField(blank=True, help_text="Reason for selection/non-selection/revision")
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"Proposal: {self.title} ({self.get_status_display()})"

class Team(models.Model):
    class Status(models.TextChoices):
        FORMING = "forming", "Forming"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"
        ARCHIVED = "archived", "Archived"

    public_reference = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        unique=True,
        db_index=True
    )
    challenge = models.ForeignKey(
        "challenges.Challenge",
        on_delete=models.CASCADE,
        related_name="teams"
    )
    proposal = models.ForeignKey(
        SolutionProposal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teams"
    )
    initiative = models.ForeignKey(
        "initiatives.Initiative",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teams",
    )
    name = models.CharField(max_length=150)
    description = models.TextField(help_text="Team mandate and workstream objectives.")
    lead = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="led_teams"
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.FORMING
    )
    capacity = models.PositiveSmallIntegerField(default=6, help_text="Maximum active members")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def active_members_count(self):
        return self.memberships.filter(status=TeamMembership.Status.ACCEPTED).count()

    def clean(self):
        if self.initiative_id and self.challenge_id != self.initiative.challenge_id:
            raise ValidationError({"initiative": "A team can only join an initiative under the same challenge."})

    def has_capacity(self):
        return self.active_members_count() < self.capacity

    def __str__(self):
        return f"{self.name} ({self.challenge.title})"

class TeamMembership(models.Model):
    class Role(models.TextChoices):
        MEMBER = "member", "Contributor"
        LEAD = "lead", "Team Lead / Coordinator"
        ADVISOR = "advisor", "Domain Advisor / Mentor"

    class Status(models.TextChoices):
        REQUESTED = "requested", "Membership Requested"
        ACCEPTED = "accepted", "Active Member"
        DECLINED = "declined", "Request Declined"
        LEFT = "left", "Left Team"
        REMOVED = "removed", "Removed"

    team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name="memberships"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="team_memberships"
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.MEMBER
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.REQUESTED
    )
    motivation = models.TextField(blank=True, help_text="Why do you want to join and what can you contribute?")
    requested_at = models.DateTimeField(auto_now_add=True)
    joined_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("team", "user")

    def __str__(self):
        return f"{self.user.get_public_name()} in {self.team.name} ({self.get_status_display()})"

class TeamTask(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ASSIGNED = "assigned", "Assigned"
        IN_PROGRESS = "in_progress", "In Progress"
        IN_REVIEW = "in_review", "In Review"
        BLOCKED = "blocked", "Blocked"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name="tasks"
    )
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
        db_index=True
    )
    priority = models.CharField(
        max_length=15,
        choices=Priority.choices,
        default=Priority.MEDIUM
    )
    due_date = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_tasks"
    )
    related_milestone = models.ForeignKey(
        "challenges.Milestone",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.get_status_display()}] {self.title}"

class TaskAssignment(models.Model):
    task = models.ForeignKey(
        TeamTask,
        on_delete=models.CASCADE,
        related_name="assignments"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="assigned_tasks"
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("task", "user")

    def __str__(self):
        return f"{self.user} assigned to {self.task.title}"

class DiscussionThread(models.Model):
    challenge = models.ForeignKey(
        "challenges.Challenge",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="discussions"
    )
    report = models.ForeignKey(
        "reports.ProblemReport",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="discussions"
    )
    team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="discussions"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, help_text="Initial thought or problem context for discussion")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    is_closed = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def comments_count(self):
        return self.comments.count()

class Comment(models.Model):
    thread = models.ForeignKey(
        DiscussionThread,
        on_delete=models.CASCADE,
        related_name="comments"
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="replies"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )
    content = models.TextField()
    upvotes = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="upvoted_comments"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment by {self.author.get_public_name()} on {self.thread.title}"

    def upvotes_count(self):
        return self.upvotes.count()

    def is_root(self):
        return self.parent is None


class CommentUpvote(models.Model):
    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        related_name="upvote_records",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comment_upvote_records",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("comment", "user"),
                name="unique_comment_upvote_per_user",
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.get_public_name()} upvoted comment #{self.comment_id}"
