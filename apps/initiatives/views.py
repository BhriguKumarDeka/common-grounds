from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.challenges.models import Challenge
from apps.moderation.models import AuditEvent
from .forms import InitiativeForm, InitiativeOutcomeForm, InitiativeTeamsForm, InitiativeUpdateForm
from .models import Initiative, InitiativeUpdate
from apps.challenges.forms import OutcomeVerificationForm


def can_manage_initiative(user, initiative):
    return user.is_staff or user.is_moderator or user.pk in {
        initiative.lead_id, initiative.created_by_id, initiative.challenge.steward_id
    }


@login_required
def create_initiative_view(request, challenge_slug):
    challenge = get_object_or_404(Challenge, slug=challenge_slug)
    if not (request.user.is_staff or request.user.is_moderator or challenge.steward_id == request.user.id):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the challenge steward or a moderator can create an initiative.")

    form = InitiativeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        initiative = form.save(commit=False)
        initiative.challenge = challenge
        initiative.created_by = request.user
        initiative.lead = request.user
        initiative.status = Initiative.Status.PLANNED
        initiative.save()
        InitiativeUpdate.objects.create(
            initiative=initiative,
            author=request.user,
            title="Initiative created",
            content="The initiative plan was published.",
            previous_status=Initiative.Status.DRAFT,
            new_status=Initiative.Status.PLANNED,
        )
        AuditEvent.objects.create(
            actor=request.user,
            action="initiative.created",
            target_type="Initiative",
            target_id=str(initiative.id),
            details={"challenge": str(challenge.public_reference)},
        )
        messages.success(request, "Initiative created. Add a team and publish progress as work continues.")
        return redirect("initiatives:detail", initiative_id=initiative.id)

    return render(request, "initiatives/create.html", {"challenge": challenge, "form": form})


@login_required
def initiative_detail_view(request, initiative_id):
    initiative = get_object_or_404(
        Initiative.objects.select_related("challenge", "lead", "created_by").prefetch_related(
            "updates__author", "teams__lead"
        ), id=initiative_id
    )
    if (
        initiative.status == Initiative.Status.DRAFT
        or not initiative.challenge.is_public
        or initiative.challenge.stage == Challenge.Stage.DRAFT
    ) and not can_manage_initiative(request.user, initiative):
        from django.http import Http404
        raise Http404
    return render(request, "initiatives/detail.html", {
        "initiative": initiative,
        "can_manage": can_manage_initiative(request.user, initiative),
        "update_form": InitiativeUpdateForm(),
        "teams_form": InitiativeTeamsForm(challenge=initiative.challenge, initiative=initiative),
        "outcome_form": InitiativeOutcomeForm(instance=initiative),
        "verification_form": OutcomeVerificationForm(),
        "can_verify_outcome": (
            (request.user.is_staff or request.user.is_moderator)
            and request.user.pk not in {initiative.lead_id, initiative.created_by_id, initiative.challenge.steward_id}
        ),
    })


@login_required
@require_POST
def add_initiative_update_view(request, initiative_id):
    initiative = get_object_or_404(Initiative.objects.select_related("challenge", "lead"), id=initiative_id)
    if not can_manage_initiative(request.user, initiative):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only initiative leads, challenge stewards, or moderators can update this initiative.")
    form = InitiativeUpdateForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Add a title and a useful update before publishing.")
        return redirect("initiatives:detail", initiative_id=initiative.id)

    new_status = form.cleaned_data.get("new_status") or initiative.status
    update = form.save(commit=False)
    update.initiative = initiative
    update.author = request.user
    update.previous_status = initiative.status
    update.new_status = new_status
    with transaction.atomic():
        update.save()
        if new_status != initiative.status:
            initiative.status = new_status
            initiative.save(update_fields=("status", "updated_at"))
            AuditEvent.objects.create(
                actor=request.user,
                action="initiative.status_changed",
                target_type="Initiative",
                target_id=str(initiative.id),
                details={"from": update.previous_status, "to": new_status, "reason": update.content},
            )
    messages.success(request, "Initiative progress published.")
    return redirect("initiatives:detail", initiative_id=initiative.id)


@login_required
@require_POST
def update_initiative_teams_view(request, initiative_id):
    initiative = get_object_or_404(Initiative.objects.select_related("challenge", "lead"), id=initiative_id)
    if not can_manage_initiative(request.user, initiative):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only initiative leads, challenge stewards, or moderators can assign teams.")
    form = InitiativeTeamsForm(request.POST, challenge=initiative.challenge, initiative=initiative)
    if form.is_valid():
        form.save(initiative)
        messages.success(request, "Initiative teams updated.")
    else:
        messages.error(request, "Choose only teams that belong to this challenge and are not assigned elsewhere.")
    return redirect("initiatives:detail", initiative_id=initiative.id)


@login_required
@require_POST
def publish_initiative_outcome_view(request, initiative_id):
    initiative = get_object_or_404(Initiative.objects.select_related("challenge", "lead"), id=initiative_id)
    if not can_manage_initiative(request.user, initiative):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only initiative leads, challenge stewards, or moderators can submit an outcome.")
    form = InitiativeOutcomeForm(request.POST, instance=initiative)
    if not form.is_valid():
        messages.error(request, "Add a result summary and clearly state limitations before publishing.")
        return redirect("initiatives:detail", initiative_id=initiative.id)
    previous_status = initiative.status
    with transaction.atomic():
        initiative = form.save(commit=False)
        initiative.status = Initiative.Status.COMPLETED
        initiative.verification_status = "claimed"
        initiative.verified_by = None
        initiative.verified_at = None
        initiative.verification_notes = ""
        initiative.save()
        InitiativeUpdate.objects.create(
            initiative=initiative,
            author=request.user,
            title="Outcome submitted",
            content=initiative.result_summary,
            previous_status=previous_status,
            new_status=Initiative.Status.COMPLETED,
        )
        AuditEvent.objects.create(
            actor=request.user,
            action="initiative.outcome_submitted",
            target_type="Initiative",
            target_id=str(initiative.id),
            details={"limitations": initiative.limitations},
        )
    messages.success(request, "Team-reported outcome published. It is not independently verified yet.")
    return redirect("initiatives:detail", initiative_id=initiative.id)


@login_required
@require_POST
def review_initiative_outcome_view(request, initiative_id):
    initiative = get_object_or_404(
        Initiative.objects.select_related("challenge", "lead", "created_by"), id=initiative_id
    )
    if not (request.user.is_staff or request.user.is_moderator) or request.user.pk in {
        initiative.lead_id, initiative.created_by_id, initiative.challenge.steward_id
    }:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("An independent moderator must review this outcome.")
    form = OutcomeVerificationForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a review status and explain the decision in at least 20 characters.")
        return redirect("initiatives:detail", initiative_id=initiative.id)
    initiative.verification_status = form.cleaned_data["verification_status"]
    initiative.verification_notes = form.cleaned_data["verification_notes"]
    initiative.verified_by = request.user
    initiative.verified_at = timezone.now()
    initiative.save(update_fields=("verification_status", "verification_notes", "verified_by", "verified_at", "updated_at"))
    AuditEvent.objects.create(
        actor=request.user,
        action="initiative.outcome_reviewed",
        target_type="Initiative",
        target_id=str(initiative.id),
        details={"status": initiative.verification_status, "reason": initiative.verification_notes},
    )
    messages.success(request, "Initiative outcome review published.")
    return redirect("initiatives:detail", initiative_id=initiative.id)
