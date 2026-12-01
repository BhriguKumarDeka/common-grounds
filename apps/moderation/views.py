from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.core.paginator import Paginator
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import ModerationCase, ModerationAction, AuditEvent, ReportAppeal, ModerationWorkUpdate, ModerationWorkResponse
from apps.reports.models import (
    ProblemReport,
    ReportFolder,
    PUBLIC_REPORT_STATUSES,
    REVIEW_QUEUE_STATUSES,
)
from apps.challenges.models import Challenge, ChallengeSource
from apps.geography.models import Locality
from apps.taxonomy.models import Category
from .services import DuplicateAnalysisError, find_similar_reports, resolve_groq_api_key

def is_moderator(user):
    return user.is_authenticated and (user.is_staff or user.is_moderator)

@user_passes_test(is_moderator)
def queue_view(request):
    status_filter = request.GET.get("status", ModerationCase.Status.OPEN)
    valid_statuses = {value for value, _label in ModerationCase.Status.choices}
    if status_filter not in valid_statuses:
        status_filter = ModerationCase.Status.OPEN
    cases = ModerationCase.objects.filter(status=status_filter).select_related(
        "report", "report__submitted_by", "report__category", "report__locality", "assigned_moderator"
    ).prefetch_related("report__evidence", "actions")
    category_id = request.GET.get("category", "")
    locality_id = request.GET.get("locality", "")
    query = request.GET.get("q", "").strip()
    if category_id.isdecimal():
        cases = cases.filter(report__category_id=category_id)
    if locality_id.isdecimal():
        cases = cases.filter(report__locality_id=locality_id)
    if query:
        cases = cases.filter(Q(report__title__icontains=query) | Q(report__description__icontains=query))
    cases = Paginator(cases.order_by("-priority", "opened_at"), 12).get_page(request.GET.get("page"))
    counts = {
        "open": ModerationCase.objects.filter(status=ModerationCase.Status.OPEN).count(),
        "under_review": ModerationCase.objects.filter(status=ModerationCase.Status.UNDER_REVIEW).count(),
        "resolved": ModerationCase.objects.filter(status=ModerationCase.Status.RESOLVED).count(),
        "pending_appeals": ReportAppeal.objects.filter(status=ReportAppeal.Status.PENDING).count(),
    }
    return render(request, "moderation/queue.html", {
        "cases": cases,
        "selected_status": status_filter,
        "selected_category": category_id,
        "selected_locality": locality_id,
        "query": query,
        "categories": Category.objects.filter(is_active=True).order_by("name"),
        "localities": Locality.objects.filter(is_active=True).order_by("name"),
        "report_folders_count": ReportFolder.objects.count(),
        "counts": counts,
    })


@user_passes_test(is_moderator)
def duplicate_review_view(request, report_ref):
    report = get_object_or_404(
        ProblemReport.objects.select_related("category", "locality"),
        public_reference=report_ref,
    )
    comparable_statuses = (*REVIEW_QUEUE_STATUSES, *PUBLIC_REPORT_STATUSES)
    candidate_reports = list(
        ProblemReport.objects.filter(
            status__in=comparable_statuses,
            category=report.category,
            locality=report.locality,
        ).exclude(pk=report.pk).order_by("-submitted_at")[:15]
    )
    matches = []
    selected_refs = set()
    analysis_error = ""

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "analyze":
            try:
                suggestions = find_similar_reports(report, candidate_reports)
                candidate_by_ref = {str(item.public_reference): item for item in candidate_reports}
                matches = [
                    {
                        **suggestion,
                        "confidence_percent": round(suggestion["confidence"] * 100),
                        "report": candidate_by_ref[suggestion["reference"]],
                    }
                    for suggestion in suggestions
                    if suggestion["reference"] in candidate_by_ref
                ]
                selected_refs = {match["reference"] for match in matches}
                if not candidate_reports:
                    messages.info(request, "No reports share this report's category and locality yet.")
            except DuplicateAnalysisError as error:
                analysis_error = str(error)

        elif action == "create_folder":
            selected_ids = set(request.POST.getlist("selected_reports"))
            selected_candidates = [
                item for item in candidate_reports
                if str(item.public_reference) in selected_ids
            ]
            if not selected_candidates:
                analysis_error = "Select at least one related report to create a folder."
            else:
                name = request.POST.get("folder_name", "").strip()[:180]
                summary = request.POST.get("folder_summary", "").strip()[:500]
                if not name:
                    name = f"Related issue: {report.title}"[:180]
                with transaction.atomic():
                    folder = ReportFolder.objects.create(
                        name=name,
                        summary=summary,
                        created_by=request.user,
                    )
                    folder.reports.add(report, *selected_candidates)
                    AuditEvent.objects.create(
                        actor=request.user,
                        action="moderation.reports_foldered",
                        target_type="ReportFolder",
                        target_id=str(folder.id),
                        details={
                            "report_references": [
                                str(item.public_reference)
                                for item in [report, *selected_candidates]
                            ]
                        },
                    )
                messages.success(request, "The related reports were grouped in a moderator folder.")
                return redirect("moderation:report_folder_detail", folder_id=folder.id)

    return render(request, "moderation/duplicate_review.html", {
        "report": report,
        "case": report.moderation_cases.order_by("-opened_at").first(),
        "candidate_reports": candidate_reports,
        "matches": matches,
        "selected_refs": selected_refs,
        "analysis_error": analysis_error,
        "groq_configured": bool(resolve_groq_api_key()),
    })


@user_passes_test(is_moderator)
def report_folders_view(request):
    folders = ReportFolder.objects.select_related("created_by").annotate(
        report_count=Count("reports", distinct=True)
    )
    return render(request, "moderation/report_folders.html", {"folders": folders})


@user_passes_test(is_moderator)
def report_folder_detail_view(request, folder_id):
    folder = get_object_or_404(
        ReportFolder.objects.select_related("created_by").prefetch_related(
            "reports__category", "reports__locality"
        ),
        id=folder_id,
    )
    return render(request, "moderation/report_folder_detail.html", {"folder": folder})


@user_passes_test(is_moderator)
def appeals_queue_view(request):
    appeals = ReportAppeal.objects.filter(status=ReportAppeal.Status.PENDING).select_related(
        "report", "appellant", "report__submitted_by"
    )
    return render(request, "moderation/appeals_queue.html", {"appeals": appeals})


@user_passes_test(is_moderator)
def review_appeal_view(request, appeal_id):
    appeal = get_object_or_404(
        ReportAppeal.objects.select_related("report", "appellant"),
        id=appeal_id,
        status=ReportAppeal.Status.PENDING,
    )
    case = appeal.report.moderation_cases.order_by("-opened_at").first()

    if request.method == "POST":
        decision = request.POST.get("decision")
        reason = request.POST.get("decision_reason", "").strip()
        if decision not in {"reopen", "uphold"} or len(reason) < 10:
            messages.error(request, "Choose a decision and provide a clear reason (at least 10 characters).")
            return redirect("moderation:appeal_review", appeal_id=appeal.id)
        if case and case.assigned_moderator_id == request.user.id:
            messages.error(request, "For an independent review, another moderator must decide this appeal.")
            return redirect("moderation:appeals")

        with transaction.atomic():
            report = appeal.report
            before_state = report.status
            appeal.status = (
                ReportAppeal.Status.REOPENED if decision == "reopen" else ReportAppeal.Status.UPHELD
            )
            appeal.decision_reason = reason
            appeal.reviewed_by = request.user
            appeal.reviewed_at = timezone.now()
            appeal.save(update_fields=("status", "decision_reason", "reviewed_by", "reviewed_at"))

            if decision == "reopen":
                report.status = ProblemReport.Status.UNDER_REVIEW
                report.save(update_fields=("status", "updated_at"))
                if case:
                    case.status = ModerationCase.Status.OPEN
                    case.assigned_moderator = None
                    case.closed_at = None
                    case.save(update_fields=("status", "assigned_moderator", "closed_at"))

            if case:
                ModerationAction.objects.create(
                    case=case,
                    moderator=request.user,
                    action=f"appeal_{decision}",
                    reason=reason,
                    before_state=before_state,
                    after_state=report.status,
                )
            AuditEvent.objects.create(
                actor=request.user,
                action=f"moderation.appeal_{decision}",
                target_type="ProblemReport",
                target_id=str(report.public_reference),
                details={"appeal_id": appeal.id, "reason": reason},
            )

        messages.success(request, "Appeal reviewed. The report was reopened for fresh review." if decision == "reopen" else "Appeal reviewed; the original decision stands.")
        return redirect("moderation:appeals")

    return render(request, "moderation/appeal_review.html", {"appeal": appeal, "case": case})

@user_passes_test(is_moderator)
def case_review_view(request, case_id):
    case = get_object_or_404(
        ModerationCase.objects.select_related("report", "report__submitted_by"),
        id=case_id
    )
    report = case.report
    evidence_items = report.evidence.all()
    actions = case.actions.select_related("moderator").order_by("-created_at")

    if request.method == "POST":
        action_type = request.POST.get("action_type")
        reason = request.POST.get("reason", "").strip()
        internal_notes = request.POST.get("internal_notes", "").strip()
        if action_type not in {"accept", "request_info", "decline"} or not reason:
            messages.error(request, "Choose an action and record a reason before saving the review.")
            return redirect("moderation:case_review", case_id=case.id)

        before_state = report.status

        with transaction.atomic():
            if action_type == "accept":
                report.status = ProblemReport.Status.ACCEPTED
                case.status = ModerationCase.Status.RESOLVED
                case.closed_at = timezone.now()
                messages.success(request, f"Report #{report.public_reference} accepted for challenge consideration.")

            elif action_type == "request_info":
                report.status = ProblemReport.Status.NEEDS_INFO
                report.clarification_notes = reason
                case.status = ModerationCase.Status.UNDER_REVIEW
                messages.info(request, "Clarification requested from submitter.")

            elif action_type == "decline":
                report.status = ProblemReport.Status.DECLINED
                report.decline_reason = reason
                case.status = ModerationCase.Status.RESOLVED
                case.closed_at = timezone.now()
                messages.warning(request, f"Report declined: {reason}")

            report.reviewed_at = timezone.now()
            report.save()
            case.assigned_moderator = request.user
            case.save()

            # Record immutable audit action
            ModerationAction.objects.create(
                case=case,
                moderator=request.user,
                action=action_type,
                reason=reason,
                internal_notes=internal_notes,
                before_state=before_state,
                after_state=report.status,
            )

            AuditEvent.objects.create(
                actor=request.user,
                action=f"moderation.{action_type}",
                target_type="ProblemReport",
                target_id=str(report.public_reference),
                details={"case_id": case.id, "reason": reason}
            )

        return redirect("moderation:queue")

    return render(request, "moderation/case_review.html", {
        "case": case,
        "report": report,
        "evidence_items": evidence_items,
        "actions": actions,
    })


@user_passes_test(is_moderator)
@require_POST
def publish_work_update(request, case_id):
    case = get_object_or_404(ModerationCase.objects.select_related("report"), id=case_id)
    summary = request.POST.get("summary", "").strip()
    details = request.POST.get("details", "").strip()
    evidence_url = request.POST.get("evidence_url", "").strip()
    if len(summary) < 5 or len(details) < 20:
        messages.error(request, "Add a short summary and at least 20 characters describing the work and evidence.")
        return redirect("moderation:case_review", case_id=case.id)
    update = ModerationWorkUpdate.objects.create(case=case, author=request.user, summary=summary, details=details, evidence_url=evidence_url)
    AuditEvent.objects.create(actor=request.user, action="moderation.work_update_published", target_type="ModerationWorkUpdate", target_id=str(update.id), details={"case_id": case.id})
    messages.success(request, "Work update published to the public report timeline.")
    return redirect("reports:report_tracking", ref=case.report.public_reference)


@user_passes_test(lambda user: user.is_authenticated)
@require_POST
def respond_to_work_update(request, update_id):
    update = get_object_or_404(ModerationWorkUpdate.objects.select_related("case__report", "author"), id=update_id)
    report = update.case.report
    if report.status not in {ProblemReport.Status.ACCEPTED, ProblemReport.Status.LINKED}:
        messages.error(request, "Community responses are available after the report is public.")
    elif request.user == update.author or request.user.is_staff or request.user.is_moderator:
        messages.error(request, "Only community members who are not moderators can respond to this update.")
    else:
        value = request.POST.get("response")
        if value not in dict(ModerationWorkResponse.Response.choices):
            messages.error(request, "Choose confirm or raise a concern.")
        else:
            ModerationWorkResponse.objects.update_or_create(
                update=update, user=request.user,
                defaults={"response": value, "note": request.POST.get("note", "").strip()[:500]},
            )
            AuditEvent.objects.create(actor=request.user, action="moderation.work_update_community_response", target_type="ModerationWorkUpdate", target_id=str(update.id), details={"response": value})
            messages.success(request, "Your response was added to the public work record.")
    return redirect("reports:report_tracking", ref=report.public_reference)
