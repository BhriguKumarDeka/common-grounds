from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import CustomUserCreationForm, EmailLoginForm, ProfileForm
from .models import User
from apps.reports.models import ProblemReport
from apps.challenges.models import Challenge
from apps.collaboration.models import TeamMembership, TeamTask

def signup_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:home")

    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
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

    return render(request, "accounts/login.html", {"form": form})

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
