import uuid
from datetime import timedelta
from django.db import models
from django.conf import settings
from django.utils.text import slugify
from django.utils import timezone
from django.db.models import Q


class Community(models.Model):
    """
    Geographic or interest-based civic community bringing residents,
    researchers, students, and local organizers together.
    """
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CLOSED = "closed", "Closed"
        DELETED = "deleted", "Deleted"

    public_reference = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=140, unique=True)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    description = models.TextField(max_length=600)
    category = models.ForeignKey(
        "taxonomy.Category",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="communities",
    )
    locality = models.ForeignKey(
        "geography.Locality",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="communities",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_communities",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Communities"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        if self.status != self.Status.ACTIVE:
            self.is_active = False
        elif not self.is_active:
            self.status = self.Status.CLOSED
        super().save(*args, **kwargs)

    def member_count(self):
        return self.memberships.filter(status=CommunityMembership.Status.ACTIVE).count()

    def __str__(self):
        return self.name


class CommunityMembership(models.Model):
    class Role(models.TextChoices):
        MEMBER = "member", "Member"
        ORGANIZER = "organizer", "Organizer"
        ADMIN = "admin", "Administrator"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        REMOVED = "removed", "Removed"

    community = models.ForeignKey(
        Community,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_memberships",
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MEMBER)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    removed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="removed_community_memberships",
    )
    removal_reason = models.CharField(max_length=300, blank=True)
    removed_at = models.DateTimeField(null=True, blank=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("community", "user")
        ordering = ["-joined_at"]

    def __str__(self):
        return f"{self.user.get_public_name()} in {self.community.name}"


class Post(models.Model):
    """
    General-purpose community post (observation, knowledge sharing, discussion,
    activity, awareness) that can optionally escalate into a formal ProblemReport.
    """
    class PostType(models.TextChoices):
        OBSERVATION = "observation", "Observation"
        DISCUSSION = "discussion", "Discussion"
        KNOWLEDGE = "knowledge", "Knowledge"
        PROPOSAL = "proposal", "Proposal"
        ACTIVITY = "activity", "Activity"
        UPDATE = "update", "Progress Update"
        AWARENESS = "awareness", "Awareness"

    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public Feed"
        COMMUNITY_ONLY = "community_only", "Community Members Only"

    public_reference = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        unique=True,
        db_index=True,
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
    )
    post_type = models.CharField(
        max_length=20,
        choices=PostType.choices,
        default=PostType.OBSERVATION,
        db_index=True,
    )
    title = models.CharField(max_length=200, blank=True)
    content = models.TextField(max_length=2500)
    image = models.ImageField(upload_to="posts/", blank=True, null=True)
    image_url = models.URLField(blank=True, help_text="External artwork/photo URL")
    locality = models.ForeignKey(
        "geography.Locality",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )
    category = models.ForeignKey(
        "taxonomy.Category",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )
    community = models.ForeignKey(
        Community,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    has_map_pin = models.BooleanField(default=False)
    likes = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="liked_posts",
    )
    escalated_report = models.OneToOneField(
        "reports.ProblemReport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="source_post",
    )
    linked_challenge = models.ForeignKey(
        "challenges.Challenge",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="linked_posts",
    )
    visibility = models.CharField(
        max_length=20,
        choices=Visibility.choices,
        default=Visibility.PUBLIC,
        db_index=True,
    )
    is_republication = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def likes_count(self):
        return self.likes.count()

    def comments_count(self):
        return self.comments.count()

    @property
    def delete_window_open(self):
        return not self.escalated_report_id and self.created_at >= timezone.now() - timedelta(hours=24)

    def get_image_url(self):
        if self.image:
            return self.image.url
        return self.image_url or ""

    def __str__(self):
        label = self.title or self.content[:50]
        return f"[{self.get_post_type_display()}] {label}"


class PostComment(models.Model):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="replies",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_comments",
    )
    content = models.TextField(max_length=1500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment by {self.author.get_public_name()}"


class PostMedia(models.Model):
    class MediaType(models.TextChoices):
        IMAGE = "image", "Photo"
        DOCUMENT = "document", "Document"

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="media_items")
    file = models.FileField(upload_to="posts/media/%Y/%m/")
    media_type = models.CharField(max_length=20, choices=MediaType.choices, default=MediaType.IMAGE)
    caption = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at"]

    def __str__(self):
        return f"{self.get_media_type_display()} on Post #{self.post_id}"


class PostReaction(models.Model):
    class ReactionType(models.TextChoices):
        LIKE = "like", "Like"
        HELPFUL = "helpful", "Helpful"
        SUPPORT = "support", "Support"

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_reactions",
    )
    reaction_type = models.CharField(max_length=20, choices=ReactionType.choices, default=ReactionType.LIKE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("post", "user"), name="unique_post_reaction_per_user"),
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.get_public_name()} reacted ({self.reaction_type}) on Post #{self.post_id}"


class PostBookmark(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bookmarks",
    )
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="bookmarks",
    )
    challenge = models.ForeignKey(
        "challenges.Challenge",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="bookmarks",
    )
    problem_report = models.ForeignKey(
        "reports.ProblemReport",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="bookmarks",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("user", "post"),
                condition=Q(post__isnull=False),
                name="unique_bookmark_post_per_user",
            ),
            models.UniqueConstraint(
                fields=("user", "challenge"),
                condition=Q(challenge__isnull=False),
                name="unique_bookmark_challenge_per_user",
            ),
            models.UniqueConstraint(
                fields=("user", "problem_report"),
                condition=Q(problem_report__isnull=False),
                name="unique_bookmark_report_per_user",
            ),
        ]

    def __str__(self):
        return f"Bookmark by {self.user.get_public_name()}"
