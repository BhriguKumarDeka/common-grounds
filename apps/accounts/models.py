import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.utils.text import slugify
from .avatars import AVATAR_STYLE_CHOICES, dicebear_avatar_url

class UserManager(BaseUserManager):
    """Custom user manager where email is the unique identifier for authentication."""

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)

class User(AbstractUser):
    """
    Custom user model for Common Grounds.
    Email is used for authentication; public display names protect citizen privacy.
    """
    username = None  # Remove username field
    email = models.EmailField("email address", unique=True, db_index=True)
    public_reference = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        unique=True,
        help_text="Public opaque UUID reference"
    )
    display_name = models.CharField(
        max_length=80,
        blank=True,
        help_text="Public-facing name or pseudonym"
    )
    is_moderator = models.BooleanField(
        default=False,
        help_text="Grants access to review queues and report moderation"
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"

    def get_public_name(self):
        if self.display_name:
            return self.display_name
        # Masked email fallback: j***e@example.com
        parts = self.email.split("@")
        name = parts[0]
        domain = parts[1] if len(parts) > 1 else ""
        if len(name) > 2:
            masked = f"{name[0]}***{name[-1]}@{domain}"
        else:
            masked = f"{name[0]}***@{domain}"
        return masked

    def get_avatar_url(self):
        profile = getattr(self, "profile", None)
        if profile:
            if profile.profile_image:
                return profile.profile_image.url
            return dicebear_avatar_url(profile.avatar_style, profile.avatar_seed)
        return dicebear_avatar_url("lorelei", self.public_reference)

    def __str__(self):
        return self.get_public_name()

class Skill(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Skill"
        verbose_name_plural = "Skills"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class Language(models.Model):
    name = models.CharField(max_length=60, unique=True)
    code = models.CharField(max_length=10, unique=True, help_text="e.g. en, hi, ta, bn")

    class Meta:
        verbose_name = "Language"
        verbose_name_plural = "Languages"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    bio = models.TextField(blank=True, max_length=500)
    profile_image = models.ImageField(upload_to="profiles/", blank=True, null=True)
    avatar_style = models.CharField(max_length=32, choices=AVATAR_STYLE_CHOICES, default="lorelei")
    avatar_seed = models.UUIDField(default=uuid.uuid4, editable=False)
    locality = models.ForeignKey(
        "geography.Locality",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="residents"
    )
    skills = models.ManyToManyField(Skill, blank=True, related_name="users")
    interests = models.ManyToManyField("taxonomy.Category", blank=True, related_name="interested_users")
    languages = models.ManyToManyField(Language, blank=True, related_name="speakers")
    public_profile_visibility = models.BooleanField(
        default=True,
        help_text="Allow other participants to view public profile and skills"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile of {self.user.get_public_name()}"

class UserFollow(models.Model):
    """Directional follow relationship between community members."""
    follower = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="following_relations",
    )
    following = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="follower_relations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("follower", "following")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.follower.get_public_name()} -> {self.following.get_public_name()}"

class Notification(models.Model):
    """Activity notifications for replies, follows, endorsements, and civic updates."""
    class Category(models.TextChoices):
        SOCIAL = "social", "Social"
        CIVIC = "civic", "Civic Workflow"
        TEAM = "team", "Team & Tasks"
        SYSTEM = "system", "System"

    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_notifications",
    )
    verb = models.CharField(max_length=160)
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.SOCIAL,
    )
    target_url = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Notification for {self.recipient.get_public_name()}: {self.verb}"

    @classmethod
    def notify(cls, recipient, actor, verb, category=Category.SOCIAL, target_url=""):
        if recipient and actor and recipient.id == actor.id:
            return None
        return cls.objects.create(
            recipient=recipient,
            actor=actor,
            verb=verb,
            category=category,
            target_url=target_url,
        )

from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=User)
def create_or_save_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)
    else:
        if hasattr(instance, "profile"):
            instance.profile.save()

