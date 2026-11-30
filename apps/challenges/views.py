from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.views.decorators.http import require_POST
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from .models import Challenge, ChallengeFollow, ChallengeNeed, ChallengeSource, Milestone, OutcomeReport
from .forms import (
    ChallengeCreateForm,
    ChallengePriorityForm,
    ChallengeUpdateForm,
    MilestoneForm,
    OutcomeReportForm,
    OutcomeVerificationForm,
)
from apps.moderation.models import AuditEvent
from apps.moderation.models import ModerationCase
from apps.reports.models import ProblemReport, ReportFolder, PUBLIC_REPORT_STATUSES
from apps.authorities.models import Authority, AuthorityRepresentative
from apps.authorities.forms import AuthorityResponseForm
from apps.taxonomy.models import Category
from apps.geography.models import Locality

@login_required
def explore_view(request):
    """Explore Challenges by problem, locality, and contribution needs."""
    challenges_qs = Challenge.objects.filter(is_public=True).exclude(stage=Challenge.Stage.DRAFT).select_related(
        "category", "locality", "steward"
    ).prefetch_related("endorsements", "contribution_needs", "discussions__comments")

    query = request.GET.get("q", "").strip()
    category_slug = request.GET.get("category", "").strip()
    locality_id = request.GET.get("locality", "").strip()
    stage = request.GET.get("stage", "").strip()
    contribution_type = request.GET.get("need", "").strip()

    if query:
        challenges_qs = challenges_qs.filter(
            Q(title__icontains=query) |
            Q(problem_statement__icontains=query) |
            Q(background__icontains=query)
        )
    if category_slug:
        challenges_qs = challenges_qs.filter(category__slug=category_slug)
    if locality_id:
        challenges_qs = challenges_qs.filter(locality_id=locality_id)
    if stage:
        challenges_qs = challenges_qs.filter(stage=stage)
    if contribution_type:
        challenges_qs = challenges_qs.filter(contribution_needs__contribution_type=contribution_type, contribution_needs__is_open=True)

    challenges = Paginator(challenges_qs.distinct(), 12).get_page(request.GET.get("page"))
    categories = Category.objects.filter(is_active=True, parent__isnull=True)
    localities = Locality.objects.filter(is_active=True)[:15]

    context = {
        "challenges": challenges,
        "categories": categories,
        "localities": localities,
        "selected_category": category_slug,
        "selected_locality": locality_id,
        "selected_stage": stage,
        "selected_need": contribution_type,
        "query": query,
    }

    # If HTMX request specifically targeting the challenge grid, render only the partial
    if (
        request.headers.get("HX-Request")
        and request.headers.get("HX-Target") == "challenge-grid-container"
        and not request.headers.get("HX-Boosted")
    ):
        return render(request, "challenges/partials/challenge_grid.html", context)

    return render(request, "challenges/explore.html", context)

@login_required
def challenge_detail_view(request, slug):
    challenge = get_object_or_404(
        Challenge.objects.select_related("category", "locality", "steward"),
        slug=slug
    )
    if (not challenge.is_public or challenge.stage == Challenge.Stage.DRAFT) and not (
        challenge.steward_id == request.user.id or request.user.is_staff or request.user.is_moderator
    ):
        from django.http import Http404
        raise Http404
    is_following = False
    if request.user.is_authenticated:
        is_following = ChallengeFollow.objects.filter(challenge=challenge, user=request.user).exists()

    needs = challenge.contribution_needs.filter(is_open=True)
    teams = challenge.teams.filter(status__in=["forming", "active"]).select_related("lead")
    proposals = challenge.proposals.exclude(status="draft").select_related("author").prefetch_related("teams")
    milestones = challenge.milestones.all()
    updates = challenge.updates.select_related("author")[:10]
    discussions = challenge.discussions.select_related("created_by").prefetch_related("comments").order_by("-created_at")
    
    # Check for outcome report
    outcome = getattr(challenge, "outcome_report", None)

    context = {
        "challenge": challenge,
        "is_steward": challenge.steward_id == request.user.id,
        "is_following": is_following,
        "needs": needs,
        "teams": teams,
        "proposals": proposals,
        "milestones": milestones,
        "updates": updates,
        "discussions": discussions,
        "outcome": outcome,
        "outcome_form": OutcomeReportForm(instance=outcome),
        "milestone_form": MilestoneForm(),
        "challenge_update_form": ChallengeUpdateForm(),
        "outcome_verification_form": OutcomeVerificationForm(),
        "priority_form": ChallengePriorityForm(instance=challenge),
        "source_reports": challenge.sources.filter(
            problem_report__status__in=("accepted", "linked")
        ).select_related("problem_report"),
        "initiatives": challenge.initiatives.exclude(status="draft").select_related("lead"),
        "authority_responses": challenge.authority_responses.filter(
            authority__verification_status=Authority.VerificationStatus.VERIFIED,
            authority__verified_by__isnull=False,
            authority__verified_at__isnull=False,
            representative__is_active=True,
            representative__verified_by__isnull=False,
            representative__verified_at__isnull=False,
        ).select_related("authority", "representative__user"),
        "respondent_authorities": Authority.objects.filter(
            verification_status=Authority.VerificationStatus.VERIFIED,
            verified_by__isnull=False,
            verified_at__isnull=False,
            representatives__user=request.user,
            representatives__is_active=True,
            representatives__verified_by__isnull=False,
            representatives__verified_at__isnull=False,
        ).distinct(),
        "authority_response_form": AuthorityResponseForm(),
    }
    return render(request, "challenges/challenge_detail.html", context)


@login_required
def create_challenge_view(request):
    if not (request.user.is_staff or request.user.is_moderator):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only moderators or staff can synthesize a public challenge.")

    source_reports = []
    report_ref = request.GET.get("report") or request.POST.get("report_ref")
    folder_id = request.GET.get("folder") or request.POST.get("folder_id")

    if report_ref:
        rep = ProblemReport.objects.filter(
            public_reference=report_ref, status__in=PUBLIC_REPORT_STATUSES
        ).select_related("category", "locality").first()
        if rep:
            source_reports.append(rep)
    elif folder_id and str(folder_id).isdecimal():
        folder = ReportFolder.objects.filter(id=folder_id).prefetch_related(
            "reports__category", "reports__locality"
        ).first()
        if folder:
            source_reports = [r for r in folder.reports.all() if r.status in PUBLIC_REPORT_STATUSES]

    initial = {}
    if source_reports:
        first_rep = source_reports[0]
        initial = {
            "title": first_rep.title,
            "category": first_rep.category_id,
            "locality": first_rep.locality_id,
            "problem_statement": first_rep.description,
            "background": f"Synthesized from {len(source_reports)} reviewed community observation(s).",
            "stage": Challenge.Stage.OPEN_CONTRIBUTIONS,
        }

    form = ChallengeCreateForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            challenge = form.save(commit=False)
            challenge.steward = request.user
            challenge.is_public = challenge.stage != Challenge.Stage.DRAFT
            if challenge.is_public:
                challenge.published_at = timezone.now()
            if source_reports and source_reports[0].location_public and source_reports[0].has_map_pin:
                challenge.latitude = source_reports[0].latitude
                challenge.longitude = source_reports[0].longitude
                challenge.has_map_pin = True
            challenge.save()
            for rep in source_reports:
                ChallengeSource.objects.get_or_create(
                    challenge=challenge,
                    problem_report=rep,
                    defaults={"linked_by": request.user, "relationship_note": "Synthesized from reviewed report."},
                )
            AuditEvent.objects.create(
                actor=request.user,
                action="challenge.created",
                target_type="Challenge",
                target_id=str(challenge.public_reference),
                details={"source_report_count": len(source_reports)},
            )
        messages.success(request, f"Challenge '{challenge.title}' created.")
        return redirect("challenges:challenge_detail", slug=challenge.slug)

    return render(request, "challenges/create_challenge.html", {
        "form": form,
        "source_reports": source_reports,
        "report_ref": report_ref or "",
        "folder_id": folder_id or "",
    })


@login_required
@require_POST
def add_milestone_view(request, slug):
    challenge = get_object_or_404(Challenge, slug=slug)
    if not (request.user.is_staff or request.user.is_moderator or challenge.steward_id == request.user.id):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the challenge steward or a moderator can add milestones.")
    form = MilestoneForm(request.POST)
    if form.is_valid():
        milestone = form.save(commit=False)
        milestone.challenge = challenge
        if milestone.status == Milestone.Status.COMPLETED:
            milestone.completed_at = timezone.now()
        milestone.save()
        messages.success(request, "Milestone added.")
    else:
        messages.error(request, "Please check the milestone fields.")
    return redirect("challenges:challenge_detail", slug=challenge.slug)


@login_required
@require_POST
def add_challenge_update_view(request, slug):
    challenge = get_object_or_404(Challenge, slug=slug)
    if not (request.user.is_staff or request.user.is_moderator or challenge.steward_id == request.user.id):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the challenge steward or a moderator can post updates.")
    form = ChallengeUpdateForm(request.POST)
    if form.is_valid():
        update = form.save(commit=False)
        update.challenge = challenge
        update.author = request.user
        update.save()
        messages.success(request, "Progress update published.")
    else:
        messages.error(request, "Add a title and update content.")
    return redirect("challenges:challenge_detail", slug=challenge.slug)


@login_required
@require_POST
def publish_outcome_view(request, slug):
    challenge = get_object_or_404(Challenge, slug=slug)
    if not (request.user.is_staff or request.user.is_moderator or challenge.steward_id == request.user.id):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the challenge steward or a moderator can publish an outcome.")
    existing = getattr(challenge, "outcome_report", None)
    form = OutcomeReportForm(request.POST, instance=existing)
    if not form.is_valid():
        messages.error(request, "Complete all outcome report fields before publishing.")
        return redirect("challenges:challenge_detail", slug=challenge.slug)
    with transaction.atomic():
        outcome = form.save(commit=False)
        outcome.challenge = challenge
        outcome.verification_status = OutcomeReport.VerificationStatus.CLAIMED
        outcome.verified_by = None
        outcome.verified_at = None
        outcome.verification_notes = ""
        outcome.save()
        challenge.stage = Challenge.Stage.OUTCOME_PUBLISHED
        challenge.save(update_fields=["stage", "updated_at"])
        AuditEvent.objects.create(
            actor=request.user,
            action="challenge.outcome_published",
            target_type="OutcomeReport",
            target_id=str(outcome.id),
            details={"challenge": str(challenge.public_reference)},
        )
    messages.success(request, "Outcome report published. Independent verification remains separate.")
    return redirect("challenges:challenge_detail", slug=challenge.slug)


@login_required
@require_POST
def manage_challenge_view(request, slug):
    challenge = get_object_or_404(Challenge, slug=slug)
    if challenge.steward_id != request.user.id and not request.user.is_staff:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the challenge steward can manage this challenge.")
    action = request.POST.get("action")
    if action in {"close", "reopen"}:
        challenge.stage = Challenge.Stage.CLOSED if action == "close" else Challenge.Stage.OPEN_CONTRIBUTIONS
        challenge.save(update_fields=["stage", "updated_at"])
        messages.success(request, "Challenge closed." if action == "close" else "Challenge reopened for contributions.")
    elif action == "delete":
        if challenge.stage != Challenge.Stage.DRAFT or challenge.teams.exists() or challenge.sources.exists() or challenge.proposals.exists() or challenge.discussions.exists() or challenge.updates.exists():
            messages.error(request, "This challenge has entered civic work. Close it to preserve its history.")
        else:
            challenge.delete()
            messages.success(request, "Draft challenge deleted.")
            return redirect("challenges:explore")
    return redirect("challenges:challenge_detail", slug=challenge.slug)


@login_required
@require_POST
def update_priority_view(request, slug):
    challenge = get_object_or_404(Challenge, slug=slug)
    if not (request.user.is_staff or request.user.is_moderator or challenge.steward_id == request.user.id):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the steward or a moderator can update this assessment.")

    form = ChallengePriorityForm(request.POST, instance=challenge)
    if not form.is_valid():
        for error in form.non_field_errors():
            messages.error(request, error)
        for field_errors in form.errors.values():
            for error in field_errors:
                messages.error(request, error)
        return redirect("challenges:challenge_detail", slug=slug)

    challenge = form.save(commit=False)
    challenge.priority_updated_by = request.user
    challenge.priority_updated_at = timezone.now()
    challenge.save()
    urgent_cases = 0
    if challenge.urgent_review:
        urgent_cases = ModerationCase.objects.filter(
            report__challenge_links__challenge=challenge,
            status__in=(ModerationCase.Status.OPEN, ModerationCase.Status.UNDER_REVIEW, ModerationCase.Status.ESCALATED),
        ).update(priority=ModerationCase.Priority.URGENT)
    AuditEvent.objects.create(
        actor=request.user,
        action="challenge.priority_assessed",
        target_type="Challenge",
        target_id=str(challenge.public_reference),
        details={
            "score": challenge.priority_score,
            "urgent_review": challenge.urgent_review,
            "reason": challenge.priority_reason,
            "urgent_review_reason": challenge.urgent_review_reason,
            "linked_open_cases_marked_urgent": urgent_cases,
        },
    )
    messages.success(request, "The transparent priority assessment was updated.")
    return redirect("challenges:challenge_detail", slug=slug)


@login_required
@require_POST
def review_outcome_view(request, slug):
    outcome = get_object_or_404(
        OutcomeReport.objects.select_related("challenge"), challenge__slug=slug
    )
    if not (request.user.is_staff or request.user.is_moderator) or outcome.challenge.steward_id == request.user.id:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("A moderator who is not the challenge steward must review this outcome.")
    form = OutcomeVerificationForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a review status and explain the decision in at least 20 characters.")
        return redirect("challenges:challenge_detail", slug=slug)

    outcome.verification_status = form.cleaned_data["verification_status"]
    outcome.verification_notes = form.cleaned_data["verification_notes"]
    outcome.verified_by = request.user
    outcome.verified_at = timezone.now()
    outcome.save(update_fields=("verification_status", "verification_notes", "verified_by", "verified_at"))
    AuditEvent.objects.create(
        actor=request.user,
        action="challenge.outcome_reviewed",
        target_type="OutcomeReport",
        target_id=str(outcome.id),
        details={"status": outcome.verification_status, "reason": outcome.verification_notes},
    )
    messages.success(request, "Outcome review published.")
    return redirect("challenges:challenge_detail", slug=slug)

@login_required
@require_POST
def follow_toggle_htmx(request, slug):
    challenge = get_object_or_404(Challenge, slug=slug)
    if (not challenge.is_public or challenge.stage == Challenge.Stage.DRAFT) and not (
        challenge.steward_id == request.user.id or request.user.is_staff or request.user.is_moderator
    ):
        from django.http import Http404
        raise Http404
    follow_record = ChallengeFollow.objects.filter(challenge=challenge, user=request.user).first()
    
    if follow_record:
        follow_record.delete()
        is_following = False
    else:
        ChallengeFollow.objects.create(challenge=challenge, user=request.user)
        is_following = True

    return render(request, "challenges/partials/follow_button.html", {
        "challenge": challenge,
        "is_following": is_following
    })

@login_required
@require_POST
def endorse_challenge_htmx(request, slug):
    challenge = get_object_or_404(Challenge, slug=slug)
    if (not challenge.is_public or challenge.stage == Challenge.Stage.DRAFT) and not (
        challenge.steward_id == request.user.id or request.user.is_staff or request.user.is_moderator
    ):
        from django.http import Http404
        raise Http404
    is_endorsed = False
    
    if request.user.is_authenticated:
        if challenge.endorsements.filter(id=request.user.id).exists():
            challenge.endorsements.remove(request.user)
            is_endorsed = False
        else:
            challenge.endorsements.add(request.user)
            is_endorsed = True

    return render(request, "challenges/partials/endorse_button.html", {
        "challenge": challenge,
        "is_endorsed": is_endorsed,
        "count": challenge.endorsements.count(),
    })
