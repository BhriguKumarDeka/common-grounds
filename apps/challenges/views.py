from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.db.models import Q
from .models import Challenge, ChallengeFollow, ChallengeNeed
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
        "source_reports": challenge.sources.filter(
            problem_report__status__in=("accepted", "linked")
        ).select_related("problem_report"),
    }
    return render(request, "challenges/challenge_detail.html", context)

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
