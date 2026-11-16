from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import SolutionProposal, Team, TeamMembership, TeamTask, DiscussionThread, Comment
from .forms import SolutionProposalForm, TeamTaskForm
from apps.challenges.models import Challenge

@login_required
def submit_proposal_view(request, slug):
    challenge = get_object_or_404(Challenge, slug=slug)

    if request.method == "POST":
        form = SolutionProposalForm(request.POST)
        if form.is_valid():
            proposal = form.save(commit=False)
            proposal.challenge = challenge
            proposal.author = request.user
            proposal.status = SolutionProposal.Status.SUBMITTED
            proposal.save()
            messages.success(request, f"Your proposal '{proposal.title}' has been submitted for evaluation.")
            return redirect("challenges:challenge_detail", slug=challenge.slug)
    else:
        form = SolutionProposalForm()

    return render(request, "collaboration/submit_proposal.html", {
        "challenge": challenge,
        "form": form
    })

@login_required
def team_workspace_view(request, ref):
    team = get_object_or_404(
        Team.objects.select_related("challenge", "lead", "proposal"),
        public_reference=ref
    )
    
    # Check if user is a member or lead or steward
    membership = TeamMembership.objects.filter(team=team, user=request.user).first()
    is_lead = (team.lead == request.user) or (team.challenge.steward == request.user)
    is_active_member = membership and membership.status == TeamMembership.Status.ACCEPTED

    # Gather tasks categorized by status
    tasks = team.tasks.select_related("created_by").prefetch_related("assignments__user")
    tasks_open = tasks.filter(status=TeamTask.Status.OPEN)
    tasks_in_progress = tasks.filter(status__in=[TeamTask.Status.ASSIGNED, TeamTask.Status.IN_PROGRESS])
    tasks_in_review = tasks.filter(status=TeamTask.Status.IN_REVIEW)
    tasks_completed = tasks.filter(status=TeamTask.Status.COMPLETED)

    # Membership requests (for leads)
    pending_requests = []
    if is_lead:
        pending_requests = team.memberships.filter(status=TeamMembership.Status.REQUESTED).select_related("user")

    # Team discussion threads
    threads = team.discussions.prefetch_related("comments__author").order_by("-created_at")[:5]

    task_form = TeamTaskForm()

    context = {
        "team": team,
        "is_lead": is_lead,
        "is_active_member": is_active_member,
        "membership": membership,
        "tasks_open": tasks_open,
        "tasks_in_progress": tasks_in_progress,
        "tasks_in_review": tasks_in_review,
        "tasks_completed": tasks_completed,
        "pending_requests": pending_requests,
        "threads": threads,
        "task_form": task_form,
    }
    return render(request, "collaboration/team_workspace.html", context)

@login_required
def request_membership_view(request, ref):
    team = get_object_or_404(Team, public_reference=ref)
    
    if request.method == "POST":
        motivation = request.POST.get("motivation", "").strip()
        existing = TeamMembership.objects.filter(team=team, user=request.user).first()
        
        if existing:
            messages.info(request, f"Your membership status is already: {existing.get_status_display()}")
        elif not team.has_capacity():
            messages.error(request, "This team has reached its current maximum capacity.")
        else:
            TeamMembership.objects.create(
                team=team,
                user=request.user,
                role=TeamMembership.Role.MEMBER,
                status=TeamMembership.Status.REQUESTED,
                motivation=motivation
            )
            messages.success(request, f"Your request to join '{team.name}' has been sent to the team lead.")

    return redirect("collaboration:team_workspace", ref=team.public_reference)

@login_required
def manage_membership_htmx(request, membership_id, action):
    membership = get_object_or_404(TeamMembership, id=membership_id)
    team = membership.team
    
    # Check permission
    if team.lead != request.user and team.challenge.steward != request.user:
        return render(request, "collaboration/partials/membership_error.html", {"error": "Permission denied."})

    if action == "accept":
        membership.status = TeamMembership.Status.ACCEPTED
        membership.joined_at = timezone.now()
        membership.save()
    elif action == "decline":
        membership.status = TeamMembership.Status.DECLINED
        membership.save()

    return render(request, "collaboration/partials/member_item.html", {"member": membership, "is_lead": True})

@login_required
def update_task_status_htmx(request, task_id):
    task = get_object_or_404(TeamTask, id=task_id)
    new_status = request.POST.get("status")
    
    if new_status in dict(TeamTask.Status.choices):
        task.status = new_status
        task.save()

    return render(request, "collaboration/partials/task_card.html", {"task": task})

@login_required
def create_task_view(request, ref):
    team = get_object_or_404(Team, public_reference=ref)
    
    if request.method == "POST":
        form = TeamTaskForm(request.POST)
        if form.is_valid():
            task = form.save(commit=False)
            task.team = team
            task.created_by = request.user
            task.save()
            messages.success(request, f"Task '{task.title}' created.")

    return redirect("collaboration:team_workspace", ref=team.public_reference)
