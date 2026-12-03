from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.core.paginator import Paginator
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .forms import (
    CustomUserCreationForm,
    EmailLoginForm,
    ProfileForm,
    VerificationRequestForm,
    ModeratorApplicationForm,
)
from .models import (
    User,
    Skill,
    UserFollow,
    Notification,
    VerificationRequest,
    ModeratorApplication,
)
from .avatars import randomized_avatar
from apps.reports.models import ProblemReport, PUBLIC_REPORT_STATUSES
from apps.challenges.models import Challenge
from apps.collaboration.models import Team, TeamMembership, TeamTask
from apps.geography.models import Locality

def signup_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:home")

    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                user = form.save()
                profile = user.profile
                profile.avatar_style, profile.avatar_seed = randomized_avatar()
                profile.save()
            auth_login(request, user)
            request.session["start_onboarding_tour"] = True
            messages.success(request, f"Welcome to Common Grounds, {user.get_public_name()}!")
            return redirect("accounts:home")
    else:
        form = CustomUserCreationForm()

    return render(request, "accounts/signup.html", {"form": form})

def login_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:home")

    if request.method == "POST":
        form = EmailLoginForm(request.POST)
        if form.is_valid():
            auth_login(request, form.user)
            messages.success(request, f"Welcome back, {form.user.get_public_name()}!")
            next_url = request.POST.get("next") or request.GET.get("next") or ""
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect("accounts:home")
    else:
        form = EmailLoginForm()

    demo_presets = [
        ("Resident", "resident@commongrounds.local"),
        ("Community steward", "steward@commongrounds.local"),
        ("Student volunteer", "student@commongrounds.local"),
        ("Moderator", "moderator@commongrounds.local"),
        ("Appeal reviewer", "reviewer@commongrounds.local"),
        ("SuperAdmin", "superadmin@commongrounds.local"),
    ]
    demo_role_accounts = []
    if settings.DEMO_MODE or getattr(settings, "ALLOW_LOCAL_INSECURE_SECRET", False):
        demo_role_accounts = demo_presets
    else:
        existing_demo_emails = set(
            User.objects.filter(email__in=[email for _, email in demo_presets]).values_list("email", flat=True)
        )
        if existing_demo_emails:
            demo_role_accounts = [(role, email) for role, email in demo_presets if email in existing_demo_emails]
    return render(request, "accounts/login.html", {
        "form": form,
        "demo_role_accounts": demo_role_accounts,
    })

@require_POST
def logout_view(request):
    auth_logout(request)
    messages.info(request, "You have been signed out.")
    return redirect("public:landing")

@login_required
def home_view(request):
    """Personalized Member Workspace / Home"""
    user_reports = ProblemReport.objects.filter(submitted_by=request.user)[:5]
    followed_challenges = Challenge.objects.filter(followers__user=request.user)[:5]
    team_memberships = TeamMembership.objects.filter(
        user=request.user,
        status=TeamMembership.Status.ACCEPTED
    ).select_related("team", "team__challenge")
    
    assigned_tasks = TeamTask.objects.filter(
        assignments__user=request.user,
        status__in=[TeamTask.Status.OPEN, TeamTask.Status.ASSIGNED, TeamTask.Status.IN_PROGRESS]
    )[:5]

    context = {
        "user_reports": user_reports,
        "followed_challenges": followed_challenges,
        "team_memberships": team_memberships,
        "assigned_tasks": assigned_tasks,
    }
    return render(request, "accounts/home.html", context)

@login_required
def profile_view(request):
    profile = request.user.profile
    if request.method == "POST":
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:profile")
    else:
        form = ProfileForm(instance=profile)

    verification_requests = request.user.verification_requests.all()[:5]
    moderator_applications = request.user.moderator_applications.select_related("locality")[:5]

    return render(request, "accounts/profile.html", {
        "form": form,
        "profile": profile,
        "verif_form": VerificationRequestForm(),
        "mod_app_form": ModeratorApplicationForm(),
        "verification_requests": verification_requests,
        "moderator_applications": moderator_applications,
    })


@login_required
@require_POST
def request_verification_view(request):
    form = VerificationRequestForm(request.POST, request.FILES)
    if form.is_valid():
        badge_type = form.cleaned_data["badge_type"]
        if VerificationRequest.objects.filter(
            user=request.user,
            badge_type=badge_type,
            status=VerificationRequest.Status.PENDING,
        ).exists():
            messages.info(request, "You already have a pending verification request for this badge.")
            return redirect("accounts:profile")
        req = form.save(commit=False)
        req.user = request.user
        req.save()
        messages.success(request, f"Your {req.get_badge_type_display()} verification request was submitted for Platform Admin review.")
    else:
        messages.error(request, "Please provide a valid domain summary and credential details.")
    return redirect("accounts:profile")


@login_required
@require_POST
def apply_moderator_view(request):
    if request.user.is_platform_moderator:
        messages.info(request, "You already have Moderator privileges.")
        return redirect("accounts:profile")
    if ModeratorApplication.objects.filter(user=request.user, status=ModeratorApplication.Status.PENDING).exists():
        messages.info(request, "You already have a pending Moderator application under review.")
        return redirect("accounts:profile")
    form = ModeratorApplicationForm(request.POST)
    if form.is_valid():
        app = form.save(commit=False)
        app.user = request.user
        app.save()
        messages.success(request, "Your Moderator application has been submitted to the Platform Admin.")
    else:
        messages.error(request, "Please complete your Moderator motivation before submitting.")
    return redirect("accounts:profile")

def member_detail_view(request, user_id):
    """Public Civic Member & Steward Profile"""
    member = get_object_or_404(
        User.objects.select_related("profile", "profile__locality").prefetch_related("profile__skills", "profile__interests"),
        id=user_id
    )
    is_moderator = request.user.is_authenticated and (request.user.is_staff or request.user.is_moderator)
    is_self = request.user.is_authenticated and member == request.user
    if member.is_superuser and not is_self and not (request.user.is_authenticated and request.user.is_superuser):
        from django.http import Http404
        raise Http404
    if not member.profile.public_profile_visibility and not is_self and not is_moderator:
        from django.http import Http404
        raise Http404
    stewarded_challenges = Challenge.objects.filter(steward=member, is_public=True).exclude(
        stage__in=[Challenge.Stage.DRAFT, Challenge.Stage.UNDER_REVIEW]
    ).select_related("category", "locality").annotate(team_count=Count("teams", distinct=True)).order_by("-created_at")
    teams = Team.objects.filter(
        memberships__user=member,
        memberships__status=TeamMembership.Status.ACCEPTED,
        status__in=[Team.Status.FORMING, Team.Status.ACTIVE],
    ).select_related("challenge", "challenge__locality").distinct().order_by("-created_at")
    
    from apps.social.models import Post, CommunityMembership
    posts_qs = Post.objects.filter(author=member).select_related("category", "locality", "community").order_by("-created_at")
    member_posts_count = posts_qs.count()
    member_posts = Paginator(posts_qs, 6).get_page(request.GET.get("posts_page"))
    member_reports = ProblemReport.objects.filter(submitted_by=member, status__in=PUBLIC_REPORT_STATUSES).select_related("category", "locality")
    if is_self or is_moderator:
        member_reports = ProblemReport.objects.filter(submitted_by=member).exclude(status=ProblemReport.Status.DRAFT)
    member_reports = member_reports.select_related("category", "locality")
    member_reports_count = member_reports.count()
    member_reports = Paginator(member_reports, 6).get_page(request.GET.get("reports_page"))
    stewarded_challenges_count = stewarded_challenges.count()
    teams_count = teams.count()
    if is_self:
        from apps.moderation.models import ModerationCase
        moderation_queue_count = ModerationCase.objects.filter(status__in=(ModerationCase.Status.OPEN, ModerationCase.Status.ESCALATED)).count() if (member.is_staff or member.is_moderator) else 0
    else:
        moderation_queue_count = 0
    stewarded_challenges = Paginator(stewarded_challenges, 6).get_page(request.GET.get("challenges_page"))
    teams = Paginator(teams, 6).get_page(request.GET.get("teams_page"))
    communities = CommunityMembership.objects.filter(user=member).select_related("community")

    followers_count = member.follower_relations.count()
    following_count = member.following_relations.count()
    is_following = False
    if request.user.is_authenticated and request.user != member:
        is_following = UserFollow.objects.filter(follower=request.user, following=member).exists()

    context = {
        "member": member,
        "profile": getattr(member, "profile", None),
        "stewarded_challenges": stewarded_challenges,
        "teams": teams,
        "member_posts": member_posts,
        "member_reports": member_reports,
        "communities": communities,
        "followers_count": followers_count,
        "following_count": following_count,
        "is_following": is_following,
        "profile_is_self": is_self,
        "member_posts_count": member_posts_count,
        "member_reports_count": member_reports_count,
        "stewarded_challenges_count": stewarded_challenges_count,
        "teams_count": teams_count,
        "active_profile_tab": request.GET.get("tab") if request.GET.get("tab") in {"posts", "reports", "challenges", "teams"} else "posts",
        "moderation_queue_count": moderation_queue_count,
        "contribution_count": member_posts_count + member_reports_count + stewarded_challenges_count,
    }
    return render(request, "accounts/member_detail.html", context)

@login_required
def member_connect_view(request, user_id):
    """Member Connection / Collaboration Request Action"""
    member = get_object_or_404(User.objects.select_related("profile"), id=user_id)
    is_moderator = request.user.is_staff or request.user.is_moderator
    if member.is_superuser and member != request.user and not request.user.is_superuser:
        from django.http import Http404
        raise Http404
    if not member.profile.public_profile_visibility and member != request.user and not is_moderator:
        from django.http import Http404
        raise Http404
    if member == request.user:
        messages.info(request, "You cannot send a collaboration request to yourself.")
        return redirect("accounts:member_detail", user_id=user_id)
    if request.method == "POST":
        note = request.POST.get("note", "").strip()
        if not note:
            messages.error(request, "Include a short note explaining what you would like to work on.")
            return redirect("accounts:member_detail", user_id=user_id)
        intent_labels = {
            "collaboration": "collaboration",
            "team_inquiry": "team inquiry",
            "local_lead": "local coordination",
        }
        intent = intent_labels.get(request.POST.get("intent", "collaboration"), "collaboration")
        Notification.notify(
            recipient=member,
            actor=request.user,
            verb=f"sent a {intent} request: \"{note[:80]}\"",
            category=Notification.Category.SOCIAL,
            target_url=f"/accounts/members/{request.user.id}/",
        )
        messages.success(request, f"Collaboration request sent to {member.get_public_name()}! They have received your notification.")
        return redirect("accounts:member_detail", user_id=user_id)

    return render(request, "accounts/partials/connect_modal.html", {"member": member})

@login_required
@require_POST
def follow_toggle_htmx(request, user_id):
    target_user = get_object_or_404(User.objects.filter(is_superuser=False), id=user_id)
    if target_user == request.user:
        return render(request, "accounts/partials/follow_btn.html", {"member": target_user, "is_following": False, "followers_count": target_user.follower_relations.count()})

    follow_obj = UserFollow.objects.filter(follower=request.user, following=target_user).first()
    if follow_obj:
        follow_obj.delete()
        is_following = False
    else:
        UserFollow.objects.create(follower=request.user, following=target_user)
        is_following = True
        Notification.notify(
            recipient=target_user,
            actor=request.user,
            verb="started following your civic activity",
            category=Notification.Category.SOCIAL,
            target_url=f"/accounts/members/{request.user.id}/",
        )

    return render(request, "accounts/partials/follow_btn.html", {
        "member": target_user,
        "is_following": is_following,
        "followers_count": target_user.follower_relations.count(),
        "variant": request.GET.get("variant") or request.POST.get("variant") or "",
    })

@login_required
def discover_people_view(request):
    """Discover community members by skill, locality, or expertise."""
    query = request.GET.get("q", "").strip()
    skill_slug = request.GET.get("skill", "")
    locality_id = request.GET.get("locality", "")
    badge_filter = request.GET.get("badge", "")

    members = (
        User.objects.filter(is_active=True, is_superuser=False, profile__public_profile_visibility=True)
        .select_related("profile", "profile__locality")
        .prefetch_related(
            "profile__skills",
            "profile__interests",
            "verification_requests",
            "authority_representations",
        )
        .order_by("-date_joined")
    )

    if query:
        members = members.filter(
            Q(display_name__icontains=query)
            | Q(profile__bio__icontains=query)
            | Q(profile__skills__name__icontains=query)
        ).distinct()
    if skill_slug:
        members = members.filter(profile__skills__slug=skill_slug)
    if locality_id:
        members = members.filter(profile__locality_id=locality_id)
    if badge_filter in {"expert", "volunteer"}:
        members = members.filter(
            verification_requests__badge_type=badge_filter,
            verification_requests__status="approved",
        ).distinct()

    following_ids = set()
    if request.user.is_authenticated:
        following_ids = set(
            UserFollow.objects.filter(follower=request.user).values_list("following_id", flat=True)
        )

    return render(request, "accounts/discover.html", {
        "members": members[:40],
        "skills": Skill.objects.all(),
        "localities": Locality.objects.filter(is_active=True),
        "following_ids": following_ids,
        "query": query,
        "selected_skill": skill_slug,
        "selected_locality": locality_id,
        "selected_badge": badge_filter,
    })

@login_required
def notifications_view(request):
    """Activity notifications center."""
    notifications = request.user.notifications.select_related("actor")[:50]
    if request.GET.get("mark_read") == "1":
        request.user.notifications.filter(is_read=False).update(is_read=True)
    return render(request, "accounts/notifications.html", {
        "notifications": notifications,
    })

@login_required
@require_POST
def mark_notifications_read_htmx(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return render(request, "accounts/partials/notification_popover_list.html", {
        "recent_notifications": request.user.notifications.select_related("actor")[:6],
        "unread_notifications_count": 0,
    })
