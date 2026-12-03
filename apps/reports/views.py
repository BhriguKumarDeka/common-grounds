from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.db.models import Q
from django.http import Http404
from django.http import FileResponse
import mimetypes
from .models import ProblemReport, ReportEvidence, ProblemReportAddendum, PUBLIC_REPORT_STATUSES
from .forms import ProblemReportWizardForm, QuickProblemReportForm
from .services import submit_report
from apps.moderation.models import ReportAppeal, AuditEvent
from apps.authorities.models import AuthorityCase, AuthorityRepresentative


def private_report_file_view(request, name):
    """Serve report media only to its owner, reviewers, or everyone after publication."""
    # Evidence visibility is authoritative even when the same file is also the
    # report's cover image. Check it first so publication of the report cannot
    # accidentally publish restricted evidence.
    evidence = ReportEvidence.objects.filter(file=name).select_related(
        "problem_report", "problem_report__submitted_by", "uploaded_by"
    ).first()
    if evidence:
        report = evidence.problem_report
    else:
        report = ProblemReport.objects.filter(image=name).select_related("submitted_by").first()
    if report is None:
        raise Http404

    is_reviewer = request.user.is_authenticated and (
        request.user.is_staff or request.user.is_moderator
    )
    is_owner = request.user.is_authenticated and report.submitted_by_id == request.user.id
    is_public = (
        report.status in PUBLIC_REPORT_STATUSES
        and evidence is not None
        and evidence.visibility == ReportEvidence.Visibility.PUBLIC
    )
    is_authorized_rep = False
    if request.user.is_authenticated and not (is_public or is_owner or is_reviewer):
        active_reps = AuthorityRepresentative.objects.filter(
            user=request.user,
            is_active=True,
            verification_status=AuthorityRepresentative.VerificationStatus.VERIFIED,
            verified_at__isnull=False,
        ).select_related("authority").prefetch_related("jurisdictions", "authority__jurisdictions")
        for rep in active_reps:
            if AuthorityCase.objects.filter(problem_report=report, authority=rep.authority).exists() and rep.has_jurisdiction_for(report.locality):
                is_authorized_rep = True
                break
    if not (is_public or is_owner or is_reviewer or is_authorized_rep):
        raise Http404

    field_file = evidence.file if evidence else report.image
    content_type = mimetypes.guess_type(field_file.name)[0] or "application/octet-stream"
    return FileResponse(field_file.open("rb"), content_type=content_type)

@login_required
def report_wizard_view(request):
    if request.method == "POST":
        form = ProblemReportWizardForm(request.POST, request.FILES)
        if form.is_valid():
            report = form.save(commit=False)
            submit_report(
                report,
                submitted_by=request.user,
                evidence_file=form.cleaned_data.get("evidence_file"),
                evidence_description=form.cleaned_data.get("evidence_description", ""),
                evidence_public=form.cleaned_data.get("evidence_public", False),
            )

            messages.success(request, "Your observation is saved privately while the community team reviews it.")
            return redirect("reports:report_tracking", ref=report.public_reference)
    else:
        form = ProblemReportWizardForm()

    error_steps = {
        "category": 1,
        "locality": 1,
        "title": 2,
        "description": 2,
        "affected_group": 3,
        "recurrence": 3,
        "approximate_location": 3,
        "evidence_file": 4,
        "evidence_description": 4,
        "image": 4,
        "public_alias": 4,
    }
    initial_step = next(
        (error_steps[field] for field in form.errors if field in error_steps),
        1,
    )
    return render(request, "reports/report_wizard.html", {
        "form": form,
        "initial_step": initial_step,
    })

@login_required
def my_reports_view(request):
    reports = ProblemReport.objects.filter(submitted_by=request.user).order_by("-submitted_at")
    return render(request, "reports/my_reports.html", {"reports": reports})

@login_required
def report_tracking_view(request, ref):
    report = get_object_or_404(
        ProblemReport.objects.exclude(status=ProblemReport.Status.DRAFT),
        public_reference=ref,
    )

    can_manage = request.user.is_authenticated and (
        report.submitted_by == request.user
        or request.user.is_staff
        or request.user.is_moderator
    )

    if not can_manage and report.status not in PUBLIC_REPORT_STATUSES:
        raise Http404

    latest_case = report.moderation_cases.order_by("-opened_at").first()
    review_actions = latest_case.actions.select_related("moderator").order_by("created_at") if latest_case else []
    work_updates = latest_case.work_updates.select_related("author").prefetch_related("responses") if latest_case and report.status in PUBLIC_REPORT_STATUSES else []

    if report.submitted_by == request.user and request.method == "POST":
        addendum_text = (request.POST.get("addendum_content") or "").strip()
        response_text = (request.POST.get("submitter_response") or "").strip()
        note_body = addendum_text or response_text
        if note_body:
            ProblemReportAddendum.objects.create(
                problem_report=report,
                author=request.user,
                content=note_body[:2500],
            )
            if response_text:
                report.clarification_notes = (
                    f"{report.clarification_notes}\n[Submitter Update]: {response_text}".strip()
                )
            if report.status == ProblemReport.Status.NEEDS_INFO:
                report.status = ProblemReport.Status.UNDER_REVIEW
            report.save()
            AuditEvent.objects.create(
                actor=request.user,
                action="report.addendum_created",
                target_type="ProblemReport",
                target_id=str(report.public_reference),
                details={"length": len(note_body)},
            )
            messages.success(request, "Your immutable addendum has been recorded on this report.")
            return redirect("reports:report_tracking", ref=report.public_reference)

    addenda = report.addenda.select_related("author").all()
    authority_cases = report.authority_cases.select_related("authority", "department", "assigned_rep__user").prefetch_related("responses", "progress_logs")
    completion_submissions = report.completion_submissions.select_related("submitted_by").prefetch_related("evidences", "verifications__moderator", "community_reviews")

    return render(request, "reports/report_tracking.html", {
        "report": report,
        "can_manage": can_manage,
        "report_image_url": (
            report.image.url if report.image and can_manage
            else report.get_public_image_url()
        ),
        "appeals": report.appeals.select_related("reviewed_by").all(),
        "has_pending_appeal": report.appeals.filter(status=ReportAppeal.Status.PENDING).exists(),
        "review_actions": review_actions,
        "work_updates": work_updates,
        "latest_case": latest_case,
        "addenda": addenda,
        "authority_cases": authority_cases,
        "completion_submissions": completion_submissions,
    })


@login_required
@require_POST
def submit_report_appeal(request, ref):
    report = get_object_or_404(
        ProblemReport,
        public_reference=ref,
        submitted_by=request.user,
        status=ProblemReport.Status.DECLINED,
    )
    reason = request.POST.get("reason", "").strip()
    if len(reason) < 20:
        messages.error(request, "Explain what you believe the review missed (at least 20 characters).")
        return redirect("reports:report_tracking", ref=ref)
    if report.appeals.filter(status=ReportAppeal.Status.PENDING).exists():
        messages.info(request, "Your report already has an appeal awaiting review.")
        return redirect("reports:report_tracking", ref=ref)

    appeal = ReportAppeal.objects.create(report=report, appellant=request.user, reason=reason)
    AuditEvent.objects.create(
        actor=request.user,
        action="report.appeal_submitted",
        target_type="ProblemReport",
        target_id=str(report.public_reference),
        details={"appeal_id": appeal.id},
    )
    messages.success(request, "Your appeal was submitted for review by a different moderator.")
    return redirect("reports:report_tracking", ref=ref)

def suggest_related_htmx(request):
    """HTMX endpoint to suggest potentially related reports as user types"""
    query = request.GET.get("title", "").strip()
    category_id = request.GET.get("category", "")
    
    if len(query) < 3:
        return render(request, "reports/partials/related_suggestions.html", {"suggestions": []})

    q_filter = Q(title__icontains=query) | Q(description__icontains=query)
    if category_id:
        q_filter &= Q(category_id=category_id)

    suggestions = ProblemReport.objects.filter(q_filter, status__in=PUBLIC_REPORT_STATUSES)[:4]

    return render(request, "reports/partials/related_suggestions.html", {
        "suggestions": suggestions,
        "query": query
    })

@login_required
@require_POST
def endorse_report_htmx(request, ref):
    report = get_object_or_404(
        ProblemReport.objects.filter(status__in=PUBLIC_REPORT_STATUSES),
        public_reference=ref,
    )
    is_endorsed = False
    
    if request.user.is_authenticated:
        if report.endorsements.filter(id=request.user.id).exists():
            report.endorsements.remove(request.user)
            is_endorsed = False
        else:
            report.endorsements.add(request.user)
            is_endorsed = True
    else:
        # Prompt login via header or state
        pass

    return render(request, "reports/partials/endorse_button.html", {
        "report": report,
        "is_endorsed": is_endorsed,
        "count": report.endorsements.count(),
    })

@login_required
def quick_create_report(request):
    """Center-column quick composer for problem reports with optional map pin"""
    if request.method == "POST":
        form_data = request.POST.copy()
        form_data["category"] = form_data.get("category_id", "")
        form_data["locality"] = form_data.get("locality_id", "")
        form = QuickProblemReportForm(form_data, request.FILES)
        if form.is_valid():
            report = submit_report(
                form.save(commit=False),
                submitted_by=request.user,
                evidence_public=form.cleaned_data.get("evidence_public", False),
            )
            messages.success(request, "Your observation is saved privately while the community team reviews it.")
            return redirect("reports:report_tracking", ref=report.public_reference)

        for field, errors in form.errors.items():
            label = "Form" if field == "__all__" else field.replace("_", " ").capitalize()
            for error in errors:
                messages.error(request, f"{label}: {error}")
    return redirect("public:feed")
