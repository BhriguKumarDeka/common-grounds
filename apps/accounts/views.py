from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.views.decorators.http import require_POST
from .forms import CustomUserCreationForm, EmailLoginForm, ProfileForm
from .models import User, Skill, UserFollow, Notification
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
            next_url = request.GET.get("next", "accounts:home")
            return redirect(next_url)
    else:
        form = EmailLoginForm()

    demo_role_accounts = []
    if settings.DEMO_MODE:
        demo_role_accounts = [
            ("Resident", "resident@commongrounds.local"),
            ("Community steward", "steward@commongrounds.local"),
            ("Student volunteer", "student@commongrounds.local"),
            ("Moderator", "moderator@commongrounds.local"),
            ("Appeal reviewer", "reviewer@commongrounds.local"),
        ]
    return render(request, "accounts/login.html", {
        "form": form,
        "demo_role_accounts": demo_role_accounts,
    })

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

    return render(request, "accounts/profile.html", {"form": form, "profile": profile})

def member_detail_view(request, user_id):
    """Public Civic Member & Steward Profile"""
    member = get_object_or_404(
        User.objects.select_related("profile", "profile__locality").prefetch_related("profile__skills", "profile__interests"),
        id=user_id
    )
    is_moderator = request.user.is_authenticated and (request.user.is_staff or request.user.is_moderator)
    is_self = request.user.is_authenticated and member == request.user
    if not member.profile.public_profile_visibility and not is_self and not is_moderator:
        from django.http import Http404
        raise Http404
    stewarded_challenges = Challenge.objects.filter(steward=member, is_public=True).exclude(
        stage__in=[Challenge.Stage.DRAFT, Challenge.Stage.UNDER_REVIEW]
    ).select_related("category", "locality").annotate(team_count=Count("teams", distinct=True))
    teams = Team.objects.filter(
        memberships__user=member,
        memberships__status=TeamMembership.Status.ACCEPTED,
        status__in=[Team.Status.FORMING, Team.Status.ACTIVE],
    ).select_related("challenge", "challenge__locality").distinct()
    
    from apps.social.models import Post, CommunityMembership
    posts_qs = Post.objects.filter(author=member).select_related("category", "locality", "community").order_by("-created_at")
    member_posts_count = posts_qs.count()
    member_posts = posts_qs[:9]
    member_reports = ProblemReport.objects.filter(submitted_by=member, status__in=PUBLIC_REPORT_STATUSES).select_related("category", "locality")
    if is_self or is_moderator:
        member_reports = ProblemReport.objects.filter(submitted_by=member).exclude(status=ProblemReport.Status.DRAFT)
    member_reports = member_reports.select_related("category", "locality")
    member_reports_count = member_reports.count()
    member_reports = member_reports[:6]
    stewarded_challenges_count = stewarded_challenges.count()
    teams_count = teams.count()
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
        "contribution_count": member_posts_count + member_reports_count + stewarded_challenges_count,
    }
    return render(request, "accounts/member_detail.html", context)

def member_connect_view(request, user_id):
    """Member Connection / Collaboration Request Action"""
    member = get_object_or_404(User, id=user_id)
    if request.method == "POST":
        if not request.user.is_authenticated:
            messages.warning(request, "Please sign in to connect with community members.")
            return redirect(f"/accounts/login/?next=/accounts/members/{user_id}/")

        note = request.POST.get("note", "").strip()
        intent = request.POST.get("intent", "collaboration")
        Notification.notify(
            recipient=member,
            actor=request.user,
            verb=f"sent a {intent} request" + (f": \"{note[:80]}\"" if note else ""),
            category=Notification.Category.SOCIAL,
            target_url=f"/accounts/members/{request.user.id}/",
        )
        messages.success(request, f"Collaboration request sent to {member.get_public_name()}! They have received your notification.")
        return redirect("accounts:member_detail", user_id=user_id)

    return render(request, "accounts/partials/connect_modal.html", {"member": member})

@login_required
@require_POST
def follow_toggle_htmx(request, user_id):
    target_user = get_object_or_404(User, id=user_id)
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
    })

@login_required
def discover_people_view(request):
    """Discover community members by skill, locality, or expertise."""
    query = request.GET.get("q", "").strip()
    skill_slug = request.GET.get("skill", "")
    locality_id = request.GET.get("locality", "")

    members = (
        User.objects.filter(is_active=True, profile__public_profile_visibility=True)
        .select_related("profile", "profile__locality")
        .prefetch_related("profile__skills", "profile__interests")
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
