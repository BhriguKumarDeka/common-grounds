import mimetypes
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import Notification
from apps.challenges.models import Challenge
from apps.moderation.models import AuditEvent
from .forms import AuthorityResponseForm
from .models import (
    Authority,
    AuthorityCase,
    AuthorityDocument,
    AuthorityProgress,
    AuthorityRepresentative,
    AuthorityResponse,
)


def _get_verified_reps(user):
    if not user.is_authenticated:
        return AuthorityRepresentative.objects.none()
    return (
        AuthorityRepresentative.objects.filter(
            user=user,
            is_active=True,
            verification_status=AuthorityRepresentative.VerificationStatus.VERIFIED,
            verified_by__isnull=False,
            verified_at__isnull=False,
            authority__verification_status=Authority.VerificationStatus.VERIFIED,
        )
        .select_related("authority", "department")
        .prefetch_related("jurisdictions", "authority__jurisdictions")
    )


def _get_authorized_rep_for_case(user, acase):
    for rep in _get_verified_reps(user):
        if rep.authority_id != acase.authority_id:
            continue
        if acase.department_id and rep.department_id and acase.department_id != rep.department_id:
            continue
        if rep.has_jurisdiction_for(acase.locality):
            return rep
    return None


@login_required
def workspace_view(request):
    reps = list(_get_verified_reps(request.user))
    if not reps:
        raise PermissionDenied("Verified Municipal Representative credentials required.")

    authority_ids = [rep.authority_id for rep in reps]
    candidate_cases = (
        AuthorityCase.objects.filter(authority_id__in=authority_ids)
        .select_related("problem_report", "problem_report__category", "authority", "department", "locality", "assigned_rep__user")
        .order_by("-created_at")
    )
    visible_cases = [
        acase for acase in candidate_cases
        if any(
            rep.authority_id == acase.authority_id
            and (not acase.department_id or not rep.department_id or acase.department_id == rep.department_id)
            and rep.has_jurisdiction_for(acase.locality)
            for rep in reps
        )
    ]

    status_filter = request.GET.get("status", "all")
    if status_filter != "all":
        visible_cases = [c for c in visible_cases if c.status == status_filter]

    return render(request, "authorities/workspace.html", {
        "reps": reps,
        "cases": visible_cases,
        "status_choices": AuthorityCase.Status.choices,
        "status_filter": status_filter,
    })


def case_detail_view(request, ref):
    acase = get_object_or_404(
        AuthorityCase.objects.select_related(
            "problem_report",
            "problem_report__category",
            "problem_report__submitted_by",
            "authority",
            "department",
            "locality",
            "assigned_rep__user",
            "created_by",
        ),
        public_reference=ref,
    )
    authorized_rep = _get_authorized_rep_for_case(request.user, acase) if request.user.is_authenticated else None
    is_mod_or_reporter = request.user.is_authenticated and (
        request.user.is_platform_moderator or acase.problem_report.submitted_by_id == request.user.id
    )
    if acase.problem_report.visibility_status != "public" and not authorized_rep and not is_mod_or_reporter:
        raise Http404

    documents = acase.documents.select_related("uploaded_by")
    if not authorized_rep and not is_mod_or_reporter:
        documents = documents.filter(is_public=True)

    return render(request, "authorities/case_detail.html", {
        "acase": acase,
        "report": acase.problem_report,
        "authorized_rep": authorized_rep,
        "is_mod_or_reporter": is_mod_or_reporter,
        "responses": acase.responses.select_related("authority", "representative__user"),
        "progress_logs": acase.progress_logs.select_related("representative__user"),
        "documents": documents,
        "completion_submissions": acase.completion_submissions.select_related("submitted_by").prefetch_related("evidences", "verifications__moderator", "community_reviews"),
        "response_types": AuthorityResponse.ResponseType.choices,
        "doc_types": AuthorityDocument.DocumentType.choices,
    })


@login_required
@require_POST
def case_action_view(request, ref):
    acase = get_object_or_404(AuthorityCase.objects.select_related("authority", "problem_report", "locality"), public_reference=ref)
    rep = _get_authorized_rep_for_case(request.user, acase)
    if not rep:
        raise PermissionDenied("You are not a verified representative with jurisdiction for this case.")

    action = request.POST.get("action")
    prev_status = acase.status

    if action == "acknowledge":
        with transaction.atomic():
            acase.status = AuthorityCase.Status.ACKNOWLEDGED
            acase.assigned_rep = rep
            acase.save(update_fields=["status", "assigned_rep", "updated_at"])
            AuthorityProgress.objects.create(
                authority_case=acase,
                representative=rep,
                status=acase.status,
                progress_description=request.POST.get("note", "").strip() or f"Case formally acknowledged by {rep.user.get_public_name()}.",
            )
            AuditEvent.objects.create(
                actor=request.user,
                action="authority.case.acknowledged",
                target_type="AuthorityCase",
                target_id=str(acase.public_reference),
                previous_data={"status": prev_status},
                new_data={"status": acase.status, "rep": rep.user.email},
            )
        Notification.notify(
            recipient=acase.problem_report.submitted_by,
            actor=request.user,
            verb=f"acknowledged your escalated issue at {acase.authority.name}",
            category=Notification.Category.CIVIC,
            target_url=f"/authorities/cases/{acase.public_reference}/",
        )
        messages.success(request, "Case acknowledged and assigned to you.")

    elif action == "update_progress":
        new_status = request.POST.get("status", acase.status)
        allowed_progress_statuses = {
            AuthorityCase.Status.UNDER_REVIEW,
            AuthorityCase.Status.ACTION_PLANNED,
            AuthorityCase.Status.IN_PROGRESS,
        }
        if new_status not in allowed_progress_statuses:
            new_status = AuthorityCase.Status.IN_PROGRESS
        desc = (request.POST.get("progress_description") or "").strip()
        action_plan = (request.POST.get("proposed_action_plan") or "").strip()
        if len(desc) < 5:
            messages.error(request, "Describe the progress update (at least 5 characters).")
            return redirect("authorities:case_detail", ref=acase.public_reference)
        with transaction.atomic():
            acase.status = new_status
            if not acase.assigned_rep_id:
                acase.assigned_rep = rep
            if action_plan:
                acase.proposed_action_plan = action_plan
            acase.save()
            AuthorityProgress.objects.create(
                authority_case=acase,
                representative=rep,
                status=new_status,
                progress_description=desc,
            )
            AuditEvent.objects.create(
                actor=request.user,
                action="authority.case.progress_updated",
                target_type="AuthorityCase",
                target_id=str(acase.public_reference),
                previous_data={"status": prev_status},
                new_data={"status": new_status, "description": desc[:200]},
            )
        Notification.notify(
            recipient=acase.problem_report.submitted_by,
            actor=request.user,
            verb=f"posted an official progress update on '{acase.problem_report.title}'",
            category=Notification.Category.CIVIC,
            target_url=f"/authorities/cases/{acase.public_reference}/",
        )
        messages.success(request, "Official progress update recorded.")

    elif action == "publish_response":
        response_type = request.POST.get("response_type", AuthorityResponse.ResponseType.UPDATE)
        content = (request.POST.get("content") or "").strip()
        ext_ref = (request.POST.get("external_reference") or "").strip()
        if response_type not in dict(AuthorityResponse.ResponseType.choices) or len(content) < 5:
            messages.error(request, "Select a response type and enter your official statement.")
            return redirect("authorities:case_detail", ref=acase.public_reference)
        AuthorityResponse.objects.create(
            authority_case=acase,
            authority=acase.authority,
            representative=rep,
            response_type=response_type,
            content=content,
            external_reference=ext_ref,
        )
        AuditEvent.objects.create(
            actor=request.user,
            action="authority.case.response_published",
            target_type="AuthorityCase",
            target_id=str(acase.public_reference),
            new_data={"response_type": response_type},
        )
        Notification.notify(
            recipient=acase.problem_report.submitted_by,
            actor=request.user,
            verb=f"published an official {response_type} from {acase.authority.name}",
            category=Notification.Category.CIVIC,
            target_url=f"/authorities/cases/{acase.public_reference}/",
        )
        messages.success(request, "Official institutional response published.")

    elif action == "upload_document":
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            messages.error(request, "Choose an official file or inspection document to upload.")
            return redirect("authorities:case_detail", ref=acase.public_reference)
        doc_type = request.POST.get("document_type", AuthorityDocument.DocumentType.LETTER)
        if doc_type not in dict(AuthorityDocument.DocumentType.choices):
            doc_type = AuthorityDocument.DocumentType.OTHER
        is_public = request.POST.get("is_public") == "on"
        doc = AuthorityDocument.objects.create(
            authority_case=acase,
            uploaded_by=request.user,
            file=uploaded_file,
            document_type=doc_type,
            description=(request.POST.get("description") or "").strip()[:255],
            is_public=is_public,
        )
        AuditEvent.objects.create(
            actor=request.user,
            action="authority.case.document_uploaded",
            target_type="AuthorityDocument",
            target_id=str(doc.id),
            new_data={"document_type": doc_type, "is_public": is_public},
        )
        messages.success(request, "Official document attached to the case record.")

    else:
        messages.error(request, "Invalid authority case action.")

    return redirect("authorities:case_detail", ref=acase.public_reference)


def authority_document_download_view(request, doc_id):
    doc = get_object_or_404(AuthorityDocument.objects.select_related("authority_case__problem_report", "authority_case__authority"), id=doc_id)
    acase = doc.authority_case
    rep = _get_authorized_rep_for_case(request.user, acase) if request.user.is_authenticated else None
    is_mod_or_reporter = request.user.is_authenticated and (
        request.user.is_platform_moderator or acase.problem_report.submitted_by_id == request.user.id
    )
    can_view_public = doc.is_public and acase.problem_report.visibility_status == "public"
    if not (can_view_public or rep or is_mod_or_reporter):
        raise Http404
    content_type = mimetypes.guess_type(doc.file.name)[0] or "application/octet-stream"
    return FileResponse(doc.file.open("rb"), content_type=content_type)


@login_required
@require_POST
def submit_authority_response_view(request, challenge_slug, authority_id):
    challenge = get_object_or_404(
        Challenge, slug=challenge_slug, is_public=True
    )
    authority = get_object_or_404(
        Authority,
        id=authority_id,
        verification_status=Authority.VerificationStatus.VERIFIED,
        verified_by__isnull=False,
        verified_at__isnull=False,
    )
    representative = get_object_or_404(
        AuthorityRepresentative.objects.select_related("authority"),
        authority=authority,
        user=request.user,
        is_active=True,
        verified_by__isnull=False,
        verified_at__isnull=False,
    )
    form = AuthorityResponseForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Add a response with valid details and try again.")
        return redirect("challenges:challenge_detail", slug=challenge.slug)
    response = form.save(commit=False)
    response.challenge = challenge
    response.authority = authority
    response.representative = representative
    response.save()
    messages.success(request, "Official response published to the challenge record.")
    return redirect("challenges:challenge_detail", slug=challenge.slug)
