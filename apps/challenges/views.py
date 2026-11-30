from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.db.models import Q
from django.utils import timezone
from .models import Challenge, ChallengeFollow, ChallengeNeed, OutcomeReport
from .forms import ChallengePriorityForm, OutcomeVerificationForm
from apps.moderation.models import AuditEvent
from apps.moderation.models import ModerationCase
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

    challenges = challenges_qs.distinct()[:20]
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
    proposals = challenge.proposals.exclude(status="draft").select_related("author")
    milestones = challenge.milestones.all()
    updates = challenge.updates.select_related("author")[:10]
    discussions = challenge.discussions.select_related("created_by").prefetch_related("comments").order_by("-created_at")
    
    # Check for outcome report
    outcome = getattr(challenge, "outcome_report", None)

    context = {
        "challenge": challenge,
        "is_following": is_following,
        "needs": needs,
        "teams": teams,
        "proposals": proposals,
        "milestones": milestones,
        "updates": updates,
        "discussions": discussions,
        "outcome": outcome,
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
def follow_toggle_htmx(request, slug):
    challenge = get_object_or_404(Challenge, slug=slug)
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
