from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.db import transaction
from django.db.models import Q
from .models import SolutionProposal, Team, TeamMembership, TeamTask, DiscussionThread, Comment, CommentUpvote
from .forms import SolutionProposalForm, TeamTaskForm
from apps.challenges.models import Challenge, ChallengeNeed
from apps.moderation.models import AuditEvent
from apps.reports.models import ProblemReport, PUBLIC_REPORT_STATUSES

def _can_view_challenge(user, challenge):
    if challenge.is_public and challenge.stage != Challenge.Stage.DRAFT:
        return True
    return user.is_authenticated and (
        challenge.steward_id == user.id or user.is_staff or user.is_moderator
    )


def _can_access_thread(user, thread):
    if thread.report_id and thread.report.status not in PUBLIC_REPORT_STATUSES:
        if not (
            thread.report.submitted_by_id == user.id
            or user.is_staff
            or user.is_moderator
        ):
            return False
    if thread.challenge_id and not _can_view_challenge(user, thread.challenge):
        return False
    return True


@login_required
def submit_proposal_view(request, slug):
    challenge = get_object_or_404(Challenge, slug=slug)
    if not _can_view_challenge(request.user, challenge):
        from django.http import Http404
        raise Http404

    if challenge.stage == Challenge.Stage.CLOSED:
        messages.error(request, "This challenge is closed and no longer accepting proposals.")
        return redirect("challenges:challenge_detail", slug=challenge.slug)

    need = None
    need_id = request.GET.get("need")
    initial = {}
    if need_id and str(need_id).isdecimal():
        need = ChallengeNeed.objects.filter(id=need_id, challenge=challenge, is_open=True).first()
        if need:
            initial["title"] = f"Contribution for: {need.title}"[:200]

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
        form = SolutionProposalForm(initial=initial)

    return render(request, "collaboration/submit_proposal.html", {
        "challenge": challenge,
        "form": form,
        "need": need,
    })


@login_required
@require_POST
def evaluate_proposal_view(request, ref):
    proposal = get_object_or_404(
        SolutionProposal.objects.select_related("challenge", "author"),
        public_reference=ref,
    )
    challenge = proposal.challenge
    if not (request.user.is_staff or request.user.is_moderator or challenge.steward_id == request.user.id):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the challenge steward or a moderator can evaluate proposals.")

    new_status = request.POST.get("status", "")
    feedback = request.POST.get("feedback_reason", "").strip()
    create_team = request.POST.get("create_team") == "1"
    allowed_statuses = {
        SolutionProposal.Status.UNDER_EVALUATION,
        SolutionProposal.Status.NEEDS_REVISION,
        SolutionProposal.Status.SHORTLISTED,
        SolutionProposal.Status.PILOT_SELECTED,
        SolutionProposal.Status.NOT_SELECTED,
    }
    if new_status not in allowed_statuses:
        messages.error(request, "Choose a valid evaluation status.")
        return redirect("challenges:challenge_detail", slug=challenge.slug)

    with transaction.atomic():
        before_status = proposal.status
        proposal.status = new_status
        if feedback:
            proposal.feedback_reason = feedback
        proposal.save(update_fields=["status", "feedback_reason", "updated_at"])

        if create_team and not proposal.teams.exists():
            team = Team.objects.create(
                challenge=challenge,
                proposal=proposal,
                name=f"{proposal.title[:120]} Team",
                description=proposal.approach[:600],
                lead=proposal.author,
                status=Team.Status.FORMING,
            )
            TeamMembership.objects.get_or_create(
                team=team,
                user=proposal.author,
                defaults={
                    "role": TeamMembership.Role.LEAD,
                    "status": TeamMembership.Status.ACCEPTED,
                    "joined_at": timezone.now(),
                },
            )
            if challenge.stage == Challenge.Stage.OPEN_CONTRIBUTIONS:
                challenge.stage = Challenge.Stage.TEAM_FORMATION
                challenge.save(update_fields=["stage", "updated_at"])

        AuditEvent.objects.create(
            actor=request.user,
            action="proposal.evaluated",
            target_type="SolutionProposal",
            target_id=str(proposal.public_reference),
            details={"from": before_status, "to": new_status, "create_team": create_team},
        )
    messages.success(request, f"Proposal '{proposal.title}' updated.")
    return redirect("challenges:challenge_detail", slug=challenge.slug)

@login_required
def team_workspace_view(request, ref):
    team = get_object_or_404(
        Team.objects.select_related("challenge", "lead", "proposal").prefetch_related("memberships__user"),
        public_reference=ref
    )
    is_lead = (team.lead_id == request.user.id) or (team.challenge.steward_id == request.user.id) or request.user.is_staff
    if not _can_view_challenge(request.user, team.challenge) and not is_lead:
        from django.http import Http404
        raise Http404
    
    # Check if user is a member or lead or steward
    membership = TeamMembership.objects.filter(team=team, user=request.user).first()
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
@require_POST
def manage_team_view(request, ref):
    team = get_object_or_404(Team.objects.select_related("challenge"), public_reference=ref)
    if team.lead_id != request.user.id and team.challenge.steward_id != request.user.id and not request.user.is_staff:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the team lead or challenge steward can manage this team.")
    action = request.POST.get("action")
    if action in {"archive", "reopen"}:
        team.status = Team.Status.ARCHIVED if action == "archive" else Team.Status.ACTIVE
        team.save(update_fields=["status", "updated_at"])
        messages.success(request, "Team archived." if action == "archive" else "Team reopened.")
    return redirect("collaboration:team_workspace", ref=team.public_reference)

@login_required
@require_POST
def request_membership_view(request, ref):
    team = get_object_or_404(Team.objects.select_related("challenge"), public_reference=ref)
    if not _can_view_challenge(request.user, team.challenge):
        from django.http import Http404
        raise Http404
    if team.status == Team.Status.ARCHIVED or team.challenge.stage == Challenge.Stage.CLOSED:
        messages.error(request, "This team or its challenge is closed to new members.")
        return redirect("collaboration:team_workspace", ref=team.public_reference)
    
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
@require_POST
def manage_membership_htmx(request, membership_id, action):
    membership = get_object_or_404(TeamMembership.objects.select_related("team__challenge", "user"), id=membership_id)
    team = membership.team
    
    # Check permission
    if not (request.user.is_staff or team.lead_id == request.user.id or team.challenge.steward_id == request.user.id):
        return render(request, "collaboration/partials/membership_error.html", {"error": "Permission denied."}, status=403)

    if action == "accept":
        if membership.status != TeamMembership.Status.ACCEPTED and not team.has_capacity():
            return render(request, "collaboration/partials/membership_error.html", {"error": "This team is already at full capacity."})
        membership.status = TeamMembership.Status.ACCEPTED
        membership.joined_at = timezone.now()
        membership.save()
    elif action == "decline":
        membership.status = TeamMembership.Status.DECLINED
        membership.save()

    return render(request, "collaboration/partials/member_item.html", {"member": membership, "is_lead": True})

@login_required
@require_POST
def update_task_status_htmx(request, task_id):
    task = get_object_or_404(TeamTask, id=task_id)
    can_manage = (
        request.user.is_staff
        or
        task.team.lead_id == request.user.id
        or task.team.challenge.steward_id == request.user.id
        or task.team.memberships.filter(user=request.user, status=TeamMembership.Status.ACCEPTED).exists()
    )
    if not can_manage:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only team members can update this task.")
    new_status = request.POST.get("status")
    
    if new_status in dict(TeamTask.Status.choices):
        task.status = new_status
        task.save()

    return render(request, "collaboration/partials/task_card.html", {"task": task})

@login_required
def create_task_view(request, ref):
    team = get_object_or_404(Team.objects.select_related("challenge"), public_reference=ref)
    can_manage = request.user.is_staff or team.lead_id == request.user.id or team.challenge.steward_id == request.user.id
    if not can_manage:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the team lead or challenge steward can create tasks.")
    if team.status == Team.Status.ARCHIVED or team.challenge.stage == Challenge.Stage.CLOSED:
        messages.error(request, "This team or challenge is closed to new tasks.")
        return redirect("collaboration:team_workspace", ref=team.public_reference)
    
    if request.method == "POST":
        form = TeamTaskForm(request.POST)
        if form.is_valid():
            task = form.save(commit=False)
            task.team = team
            task.created_by = request.user
            task.save()
            messages.success(request, f"Task '{task.title}' created.")

    return redirect("collaboration:team_workspace", ref=team.public_reference)

# --------------------------------------------------------------------------
# Community Forum & Threading Views
# --------------------------------------------------------------------------

@login_required
def forum_index_view(request):
    """Community-wide forum and discussion directory."""
    threads = (
        DiscussionThread.objects.select_related("created_by", "challenge", "report", "team")
        .prefetch_related("comments")
        .order_by("-created_at")
    )
    if not (request.user.is_staff or request.user.is_moderator):
        threads = threads.filter(
            Q(report__isnull=True)
            | Q(report__status__in=PUBLIC_REPORT_STATUSES)
            | Q(report__submitted_by=request.user)
        )

    filter_type = request.GET.get("type", "all")
    selected_report = None
    selected_challenge = None
    if filter_type == "challenges":
        threads = threads.filter(challenge__isnull=False)
    elif filter_type == "reports":
        threads = threads.filter(report__isnull=False)

    report_id = request.GET.get("report")
    challenge_id = request.GET.get("challenge")
    if report_id and report_id.isdecimal():
        selected_report = ProblemReport.objects.filter(
            id=report_id, status__in=PUBLIC_REPORT_STATUSES
        ).first()
        if selected_report:
            threads = threads.filter(report=selected_report)
    elif challenge_id and challenge_id.isdecimal():
        selected_challenge = Challenge.objects.filter(
            id=challenge_id, is_public=True
        ).exclude(stage=Challenge.Stage.DRAFT).first()
        if selected_challenge:
            threads = threads.filter(challenge=selected_challenge)

    return render(request, "collaboration/forum_index.html", {
        "threads": threads,
        "filter_type": filter_type,
        "selected_report": selected_report,
        "selected_challenge": selected_challenge,
        "open_create": request.GET.get("create") == "1" and request.user.is_authenticated,
        "challenges": Challenge.objects.filter(is_public=True).exclude(stage=Challenge.Stage.DRAFT).order_by("title"),
        "reports": ProblemReport.objects.filter(status__in=PUBLIC_REPORT_STATUSES).order_by("-submitted_at")[:100],
    })

@login_required
def thread_detail_view(request, thread_id):
    """Detailed view for an individual discussion thread with nested comments."""
    thread = get_object_or_404(
        DiscussionThread.objects.select_related("created_by", "challenge", "report", "team"),
        id=thread_id
    )
    if not _can_access_thread(request.user, thread):
        from django.http import Http404
        raise Http404
    
    root_comments = (
        thread.comments.filter(parent__isnull=True)
        .select_related("author")
        .prefetch_related("replies__author", "replies__upvotes", "upvotes")
        .order_by("created_at")
    )

    from django.contrib.auth import get_user_model
    User = get_user_model()
    participants = User.objects.filter(comment__thread=thread).distinct()[:30]

    return render(request, "collaboration/thread_detail.html", {
        "thread": thread,
        "root_comments": root_comments,
        "is_owner": thread.created_by_id == request.user.id,
        "can_delete_thread": not thread.comments.exists(),
        "participants": participants,
    })


@login_required
@require_POST
def manage_thread_view(request, thread_id):
    thread = get_object_or_404(DiscussionThread, id=thread_id)
    if thread.created_by_id != request.user.id and not request.user.is_staff:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the thread creator can manage this discussion.")
    action = request.POST.get("action")
    if action in {"close", "reopen"}:
        thread.is_closed = action == "close"
        thread.save(update_fields=["is_closed"])
        messages.success(request, "Discussion closed." if thread.is_closed else "Discussion reopened.")
    elif action == "delete":
        if thread.comments.exists():
            messages.error(request, "This discussion has replies. Close it to preserve the conversation.")
        else:
            thread.delete()
            messages.success(request, "Discussion deleted.")
            return redirect("collaboration:forum_index")
    return redirect("collaboration:thread_detail", thread_id=thread.id)

@login_required
def create_thread_view(request):
    """Create a new discussion thread attached to a challenge, report, or general topic."""
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "").strip()
        challenge_id = request.POST.get("challenge_id")
        report_id = request.POST.get("report_id")

        if challenge_id and report_id:
            messages.error(request, "Choose one source post for a discussion.")
            return redirect("collaboration:forum_index")

        if not title:
            messages.error(request, "Thread title is required.")
            return redirect("collaboration:forum_index")

        thread = DiscussionThread(
            title=title,
            description=description,
            created_by=request.user,
        )

        if challenge_id:
            thread.challenge = Challenge.objects.filter(
                id=challenge_id, is_public=True
            ).exclude(stage=Challenge.Stage.DRAFT).first()
            if not thread.challenge:
                messages.error(request, "That challenge is unavailable for discussion.")
                return redirect("collaboration:forum_index")
        if report_id:
            thread.report = ProblemReport.objects.filter(
                status__in=PUBLIC_REPORT_STATUSES
            ).filter(id=report_id).first()
            if not thread.report:
                messages.error(request, "That report is unavailable for discussion.")
                return redirect("collaboration:forum_index")

        thread.save()

        # If initial comment provided
        initial_comment = request.POST.get("comment", "").strip()
        if initial_comment:
            Comment.objects.create(
                thread=thread,
                author=request.user,
                content=initial_comment
            )

        messages.success(request, f"Discussion '{thread.title}' started!")
        return redirect("collaboration:thread_detail", thread_id=thread.id)

    return redirect("collaboration:forum_index")

@login_required
@require_POST
def post_comment_htmx(request, thread_id):
    """Post a comment or nested reply to a discussion thread."""
    thread = get_object_or_404(DiscussionThread.objects.select_related("report", "challenge"), id=thread_id)
    if not _can_access_thread(request.user, thread):
        from django.http import Http404
        raise Http404
    if thread.is_closed:
        if request.headers.get("HX-Request"):
            return render(request, "collaboration/partials/comment_error.html", {"error": "This discussion is closed."})
        messages.error(request, "This discussion is closed.")
        return redirect("collaboration:thread_detail", thread_id=thread.id)
    content = request.POST.get("content", "").strip()
    parent_id = request.POST.get("parent_id")

    if not content:
        if request.headers.get("HX-Request"):
            return render(request, "collaboration/partials/comment_error.html", {"error": "Content cannot be empty."})
        return redirect("collaboration:thread_detail", thread_id=thread.id)

    parent_comment = None
    if parent_id:
        parent_comment = Comment.objects.filter(id=parent_id, thread=thread).first()

    comment = Comment.objects.create(
        thread=thread,
        author=request.user,
        content=content,
        parent=parent_comment
    )

    if request.headers.get("HX-Request"):
        return render(request, "collaboration/partials/comment_added.html", {
            "comment": comment,
            "thread": thread,
            "is_reply": bool(parent_comment),
        })

    return redirect("collaboration:thread_detail", thread_id=thread.id)

@login_required
@require_POST
def upvote_comment_htmx(request, comment_id):
    """Toggle upvote on a comment."""
    comment = get_object_or_404(
        Comment.objects.select_related("thread__report", "thread__challenge"), id=comment_id
    )
    if not _can_access_thread(request.user, comment.thread):
        from django.http import Http404
        raise Http404
    
    if request.user in comment.upvotes.all():
        comment.upvotes.remove(request.user)
        CommentUpvote.objects.filter(comment=comment, user=request.user).delete()
        has_upvoted = False
    else:
        comment.upvotes.add(request.user)
        CommentUpvote.objects.get_or_create(comment=comment, user=request.user)
        has_upvoted = True

    return render(request, "collaboration/partials/comment_upvote_btn.html", {
        "comment": comment,
        "has_upvoted": has_upvoted,
    })
