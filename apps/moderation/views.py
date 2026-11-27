from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.utils import timezone
from .models import ModerationCase, ModerationAction, AuditEvent
from apps.reports.models import ProblemReport, ReportRelation
from apps.challenges.models import Challenge, ChallengeSource

def is_moderator(user):
    return user.is_authenticated and (user.is_staff or user.is_moderator)

@user_passes_test(is_moderator)
def queue_view(request):
    status_filter = request.GET.get("status", ModerationCase.Status.OPEN)
    cases = ModerationCase.objects.filter(status=status_filter).select_related(
        "report", "report__submitted_by", "report__category", "report__locality"
    )
    counts = {
        "open": ModerationCase.objects.filter(status=ModerationCase.Status.OPEN).count(),
        "under_review": ModerationCase.objects.filter(status=ModerationCase.Status.UNDER_REVIEW).count(),
        "resolved": ModerationCase.objects.filter(status=ModerationCase.Status.RESOLVED).count(),
    }
    return render(request, "moderation/queue.html", {
        "cases": cases,
        "selected_status": status_filter,
        "counts": counts,
    })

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

        if action_type == "accept":
            report.status = ProblemReport.Status.ACCEPTED
            case.status = ModerationCase.Status.RESOLVED
            case.closed_at = timezone.now()
            report.evidence.update(visibility="public")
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
