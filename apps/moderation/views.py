from functools import wraps
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.core.paginator import Paginator
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST
from .models import (
    ModerationCase,
    ModerationAction,
    AuditEvent,
    ReportAppeal,
    ModerationWorkUpdate,
    ModerationWorkResponse,
    ContentFlag,
)
from apps.accounts.avatars import randomized_avatar
from apps.accounts.models import (
    Notification,
    UserRole,
    VerificationRequest,
    ModeratorApplication,
)
from apps.authorities.models import (
    Authority,
    Department,
    InstitutionJurisdiction,
    AuthorityRepresentative,
    AuthorityCase,
)
from apps.reports.models import (
    ProblemReport,
    ReportFolder,
    ReportFolderItem,
    PUBLIC_REPORT_STATUSES,
    REVIEW_QUEUE_STATUSES,
)
from apps.challenges.models import Challenge, ChallengeSource
from apps.collaboration.models import Team
from apps.social.models import Community, Post
from apps.geography.models import Locality
from apps.taxonomy.models import Category
from .services import DuplicateAnalysisError, find_similar_reports, resolve_groq_api_key

def is_moderator(user):
    return user.is_authenticated and (user.is_superuser or user.is_staff or user.is_moderator)


def is_superadmin(user):
    return user.is_authenticated and user.is_superuser


def superadmin_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not is_superadmin(request.user):
            raise PermissionDenied("SuperAdmin privileges required.")
        return view_func(request, *args, **kwargs)
    return _wrapped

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
        "open_flags": ContentFlag.objects.filter(status=ContentFlag.Status.OPEN).count(),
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
                    for item in [report, *selected_candidates]:
                        ReportFolderItem.objects.get_or_create(
                            folder=folder,
                            problem_report=item,
                            defaults={"added_by": request.user},
                        )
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

    verified_authorities = Authority.objects.filter(
        verification_status=Authority.VerificationStatus.VERIFIED
    ).prefetch_related("departments").order_by("name")
    available_challenges = Challenge.objects.select_related("category", "locality").order_by("-created_at")[:50]
    existing_folders = ReportFolder.objects.order_by("-updated_at")[:30]
    authority_cases = report.authority_cases.select_related("authority", "department", "assigned_rep__user").order_by("-created_at")
    linked_sources = report.challenge_links.select_related("challenge").all()

    return render(request, "moderation/case_review.html", {
        "case": case,
        "report": report,
        "evidence_items": evidence_items,
        "actions": actions,
        "verified_authorities": verified_authorities,
        "available_challenges": available_challenges,
        "existing_folders": existing_folders,
        "authority_cases": authority_cases,
        "linked_sources": linked_sources,
    })


@user_passes_test(is_moderator)
@require_POST
def moderator_route_report_view(request, case_id):
    case = get_object_or_404(ModerationCase.objects.select_related("report", "report__submitted_by", "report__locality"), id=case_id)
    report = case.report
    route_action = request.POST.get("route_action")

    if route_action == "keep_independent":
        prev = {"status": report.status, "visibility": report.visibility_status}
        with transaction.atomic():
            if report.status not in PUBLIC_REPORT_STATUSES:
                report.status = ProblemReport.Status.ACCEPTED
                report.reviewed_at = timezone.now()
            report.save()
            case.status = ModerationCase.Status.RESOLVED
            case.closed_at = timezone.now()
            case.save(update_fields=["status", "closed_at"])
            ModerationAction.objects.create(
                case=case,
                moderator=request.user,
                action="keep_independent",
                reason="Verified and kept as an independent public report.",
                before_state=prev["status"],
                after_state=report.status,
            )
            AuditEvent.objects.create(
                actor=request.user,
                action="moderation.report.kept_independent",
                target_type="ProblemReport",
                target_id=str(report.public_reference),
                previous_data=prev,
                new_data={"status": report.status, "visibility": report.visibility_status},
            )
        messages.success(request, "Report verified and kept independent.")

    elif route_action in {"link_challenge", "transfer_challenge"}:
        challenge = get_object_or_404(Challenge, id=request.POST.get("challenge_id"))
        rel_type = (
            ChallengeSource.RelationshipType.TRANSFERRED
            if route_action == "transfer_challenge"
            else ChallengeSource.RelationshipType.LINKED
        )
        note = (request.POST.get("relationship_note") or "").strip()[:255]
        prev = {"status": report.status, "resolution_status": report.resolution_status}
        with transaction.atomic():
            source, _ = ChallengeSource.objects.update_or_create(
                challenge=challenge,
                problem_report=report,
                defaults={
                    "relationship_type": rel_type,
                    "linked_by": request.user,
                    "relationship_note": note,
                },
            )
            if route_action == "transfer_challenge":
                report.status = ProblemReport.Status.LINKED
                report.resolution_status = ProblemReport.ResolutionStatus.IN_PROGRESS
            elif report.status not in PUBLIC_REPORT_STATUSES:
                report.status = ProblemReport.Status.ACCEPTED
            report.reviewed_at = timezone.now()
            report.save()
            case.status = ModerationCase.Status.RESOLVED
            case.closed_at = timezone.now()
            case.save(update_fields=["status", "closed_at"])
            ModerationAction.objects.create(
                case=case,
                moderator=request.user,
                action=route_action,
                reason=f"{rel_type.title()} with challenge '{challenge.title}'.",
                before_state=prev["status"],
                after_state=report.status,
            )
            AuditEvent.objects.create(
                actor=request.user,
                action=f"moderation.report.{route_action}",
                target_type="ProblemReport",
                target_id=str(report.public_reference),
                previous_data=prev,
                new_data={"challenge_id": challenge.id, "relationship_type": rel_type},
            )
        Notification.notify(
            recipient=report.submitted_by,
            actor=request.user,
            verb=f"{rel_type} your report to Challenge: {challenge.title}",
            category=Notification.Category.CIVIC,
            target_url=f"/challenges/{challenge.slug}/",
        )
        messages.success(request, f"Report {rel_type} to challenge '{challenge.title}'.")

    elif route_action == "add_to_folder":
        folder_id = (request.POST.get("folder_id") or "").strip()
        new_folder_name = (request.POST.get("new_folder_name") or "").strip()[:180]
        if folder_id.isdecimal():
            folder = get_object_or_404(ReportFolder, id=folder_id)
        elif new_folder_name:
            folder = ReportFolder.objects.create(name=new_folder_name, created_by=request.user)
        else:
            messages.error(request, "Choose an existing folder or enter a new folder name.")
            return redirect("moderation:case_review", case_id=case.id)

        folder.reports.add(report)
        ReportFolderItem.objects.get_or_create(
            folder=folder,
            problem_report=report,
            defaults={"added_by": request.user},
        )
        AuditEvent.objects.create(
            actor=request.user,
            action="moderation.report.added_to_folder",
            target_type="ReportFolder",
            target_id=str(folder.id),
            details={"report_reference": str(report.public_reference)},
        )
        messages.success(request, f"Added report to folder '{folder.name}'.")

    elif route_action == "escalate_authority":
        authority = get_object_or_404(
            Authority,
            id=request.POST.get("authority_id"),
            verification_status=Authority.VerificationStatus.VERIFIED,
        )
        dept_id = (request.POST.get("department_id") or "").strip()
        department = Department.objects.filter(id=dept_id, authority=authority).first() if dept_id.isdecimal() else None
        priority = request.POST.get("priority") or AuthorityCase.Priority.MEDIUM
        if priority not in dict(AuthorityCase.Priority.choices):
            priority = AuthorityCase.Priority.MEDIUM
        escalation_reason = (request.POST.get("escalation_reason") or "").strip()
        if len(escalation_reason) < 10:
            messages.error(request, "Provide at least 10 characters explaining why this case is escalated to the authority.")
            return redirect("moderation:case_review", case_id=case.id)

        prev = {"report_status": report.status, "resolution_status": report.resolution_status, "case_status": case.status}
        with transaction.atomic():
            if report.status not in PUBLIC_REPORT_STATUSES:
                report.status = ProblemReport.Status.ACCEPTED
            report.resolution_status = ProblemReport.ResolutionStatus.IN_PROGRESS
            report.reviewed_at = timezone.now()
            report.save()

            case.status = ModerationCase.Status.ESCALATED
            case.save(update_fields=["status"])

            acase = AuthorityCase.objects.create(
                problem_report=report,
                authority=authority,
                department=department,
                locality=report.locality,
                created_by=request.user,
                priority=priority,
                escalation_reason=escalation_reason,
                status=AuthorityCase.Status.ASSIGNED if department else AuthorityCase.Status.CREATED,
            )
            ModerationAction.objects.create(
                case=case,
                moderator=request.user,
                action="escalate_authority",
                reason=escalation_reason,
                before_state=prev["report_status"],
                after_state=report.status,
            )
            AuditEvent.objects.create(
                actor=request.user,
                action="moderation.report.escalated_to_authority",
                target_type="AuthorityCase",
                target_id=str(acase.public_reference),
                previous_data=prev,
                new_data={"authority": authority.name, "department": department.name if department else "", "status": acase.status},
            )

        reps = AuthorityRepresentative.objects.filter(
            authority=authority,
            is_active=True,
            verification_status=AuthorityRepresentative.VerificationStatus.VERIFIED,
            verified_at__isnull=False,
        ).select_related("user")
        if department:
            dept_reps = reps.filter(Q(department=department) | Q(department__isnull=True))
            if dept_reps.exists():
                reps = dept_reps
        for rep in reps:
            if rep.has_jurisdiction_for(report.locality):
                Notification.notify(
                    recipient=rep.user,
                    actor=request.user,
                    verb=f"escalated civic case '{report.title}' to {authority.name}",
                    category=Notification.Category.CIVIC,
                    target_url=f"/authorities/cases/{acase.public_reference}/",
                )
        Notification.notify(
            recipient=report.submitted_by,
            actor=request.user,
            verb=f"escalated your report to {authority.name}",
            category=Notification.Category.CIVIC,
            target_url=f"/authorities/cases/{acase.public_reference}/",
        )
        messages.success(request, f"Escalated report to {authority.name} (Case #{str(acase.public_reference)[:8]}).")

    else:
        messages.error(request, "Unknown routing action.")

    return redirect("moderation:case_review", case_id=case.id)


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


# --------------------------------------------------------------------------
# SuperAdmin Platform Governance Console
# --------------------------------------------------------------------------

def _platform_admin_redirect(tab="users"):
    response = redirect("moderation:platform_admin")
    response["Location"] = f"{response['Location']}?tab={tab}"
    return response


@superadmin_required
def platform_admin_view(request):
    User = get_user_model()
    query = request.GET.get("q", "").strip()
    role_filter = request.GET.get("role", "all")
    active_tab = request.GET.get("tab", "users")
    valid_tabs = {"users", "verifications", "authorities", "reports", "challenges", "communities", "teams", "infra", "audits"}
    if active_tab not in valid_tabs:
        active_tab = "users"

    users_qs = User.objects.select_related("profile__locality").order_by(
        "-is_superuser", "-is_moderator", "-is_staff", "-date_joined"
    )
    if query:
        users_qs = users_qs.filter(Q(email__icontains=query) | Q(display_name__icontains=query))
    if role_filter == "superadmin":
        users_qs = users_qs.filter(is_superuser=True)
    elif role_filter == "moderator":
        users_qs = users_qs.filter(Q(is_moderator=True) | Q(is_staff=True))
    elif role_filter == "member":
        users_qs = users_qs.filter(is_superuser=False, is_moderator=False, is_staff=False)
    elif role_filter == "inactive":
        users_qs = users_qs.filter(is_active=False)

    users_page = Paginator(users_qs, 20).get_page(request.GET.get("page"))

    reports_list = (
        ProblemReport.objects.select_related("submitted_by", "category", "locality")
        .prefetch_related("moderation_cases")
        .order_by("-submitted_at")[:50]
    )
    challenges_list = (
        Challenge.objects.select_related("steward", "category", "locality")
        .order_by("-created_at")[:50]
    )
    communities_list = (
        Community.objects.select_related("category", "locality", "created_by")
        .annotate(num_members=Count("memberships", distinct=True), num_posts=Count("posts", distinct=True))
        .order_by("-created_at")[:50]
    )
    posts_list = (
        Post.objects.select_related("author", "category", "locality", "community")
        .order_by("-created_at")[:40]
    )
    teams_list = (
        Team.objects.select_related("challenge", "lead")
        .order_by("-created_at")[:50]
    )

    metrics = {
        "total_users": User.objects.count(),
        "moderators": User.objects.filter(Q(is_moderator=True) | Q(is_staff=True), is_active=True).count(),
        "superadmins": User.objects.filter(is_superuser=True, is_active=True).count(),
        "reports": ProblemReport.objects.count(),
        "open_cases": ModerationCase.objects.filter(
            status__in=[ModerationCase.Status.OPEN, ModerationCase.Status.UNDER_REVIEW]
        ).count(),
        "challenges": Challenge.objects.count(),
        "active_teams": Team.objects.count(),
        "communities": Community.objects.count(),
        "posts": Post.objects.count(),
    }

    return render(request, "moderation/platform_admin.html", {
        "metrics": metrics,
        "active_tab": active_tab,
        "users_page": users_page,
        "reports_list": reports_list,
        "challenges_list": challenges_list,
        "communities_list": communities_list,
        "posts_list": posts_list,
        "teams_list": teams_list,
        "query": query,
        "role_filter": role_filter,
        "categories": Category.objects.order_by("order", "name"),
        "localities": Locality.objects.select_related("parent").order_by("locality_type", "name"),
        "locality_types": Locality.LocalityType.choices,
        "recent_audits": AuditEvent.objects.select_related("actor")[:40],
        "verification_requests": VerificationRequest.objects.select_related("user", "reviewed_by").order_by("-submitted_at")[:50],
        "moderator_applications": ModeratorApplication.objects.select_related("user", "locality", "reviewed_by").order_by("-submitted_at")[:50],
        "authorities_list": Authority.objects.select_related("locality").prefetch_related("departments", "jurisdictions__locality").order_by("name"),
        "departments_list": Department.objects.select_related("authority").order_by("authority__name", "name"),
        "reps_list": AuthorityRepresentative.objects.select_related("authority", "department", "user").prefetch_related("jurisdictions").order_by("authority__name", "user__display_name"),
        "institution_types": Authority.InstitutionType.choices,
        "all_active_users": User.objects.filter(is_active=True).order_by("display_name", "email")[:200],
    })


@superadmin_required
@require_POST
def platform_admin_create_user(request):
    User = get_user_model()
    email = (request.POST.get("email") or "").strip().lower()
    display_name = (request.POST.get("display_name") or "").strip()
    password = request.POST.get("password") or ""
    role = request.POST.get("role", "member")
    locality_id = (request.POST.get("locality_id") or "").strip()

    try:
        validate_email(email)
    except ValidationError:
        messages.error(request, "Enter a valid email address.")
        return _platform_admin_redirect("users")

    if User.objects.filter(email__iexact=email).exists():
        messages.error(request, f"An account with email '{email}' already exists.")
        return _platform_admin_redirect("users")

    if len(display_name) < 2:
        messages.error(request, "Display name must be at least 2 characters.")
        return _platform_admin_redirect("users")

    temp_user = User(email=email, display_name=display_name)
    try:
        validate_password(password, user=temp_user)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
        return _platform_admin_redirect("users")

    if role == "superadmin":
        messages.error(request, "SuperAdmin accounts cannot be created from the dashboard.")
        return _platform_admin_redirect("users")

    if role not in {"member", "moderator"}:
        role = "member"

    with transaction.atomic():
        user = User.objects.create_user(
            email=email,
            password=password,
            display_name=display_name,
            is_moderator=role == "moderator",
            is_staff=role == "moderator",
            is_superuser=False,
            is_active=True,
        )
        profile = user.profile
        profile.avatar_style, profile.avatar_seed = randomized_avatar()
        if locality_id.isdecimal():
            loc = Locality.objects.filter(id=locality_id).first()
            if loc:
                profile.locality = loc
        profile.save()
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.user.created",
            target_type="User",
            target_id=str(user.public_reference),
            details={"email": user.email, "role": role},
        )

    messages.success(request, f"Created {role} account for {user.get_public_name()} ({user.email}).")
    return _platform_admin_redirect("users")


@superadmin_required
@require_POST
def platform_admin_user_action(request, user_id):
    User = get_user_model()
    target = get_object_or_404(User, id=user_id)
    action = request.POST.get("action", "")

    if target.id == request.user.id:
        messages.error(request, "You cannot modify or delete your own active SuperAdmin session here.")
        return _platform_admin_redirect("users")

    if target.is_superuser:
        messages.error(request, "SuperAdmin accounts cannot be modified or deleted from the dashboard.")
        return _platform_admin_redirect("users")

    if action == "toggle_moderator":
        new_mod = not target.is_moderator
        target.is_moderator = new_mod
        target.is_staff = new_mod or target.is_superuser
        target.save(update_fields=["is_moderator", "is_staff"])
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.user.role_updated",
            target_type="User",
            target_id=str(target.public_reference),
            details={"email": target.email, "is_moderator": target.is_moderator, "is_staff": target.is_staff},
        )
        state_label = "granted Moderator rights to" if new_mod else "revoked Moderator rights from"
        messages.success(request, f"Successfully {state_label} {target.get_public_name()}.")

    elif action == "toggle_active":
        target.is_active = not target.is_active
        target.save(update_fields=["is_active"])
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.user.status_updated",
            target_type="User",
            target_id=str(target.public_reference),
            details={"email": target.email, "is_active": target.is_active},
        )
        status_label = "reactivated" if target.is_active else "suspended"
        messages.success(request, f"Account {target.get_public_name()} has been {status_label}.")

    elif action == "delete_user":
        target_email = target.email
        target_name = target.get_public_name()
        target_ref = str(target.public_reference)
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.user.deleted",
            target_type="User",
            target_id=target_ref,
            details={"email": target_email, "display_name": target_name},
        )
        target.delete()
        messages.success(request, f"Deleted user account {target_name} ({target_email}).")

    elif action == "toggle_superadmin":
        messages.error(request, "Promoting or demoting SuperAdmins is disabled in the dashboard.")

    else:
        messages.error(request, "Unknown user management action.")

    return _platform_admin_redirect("users")


@superadmin_required
@require_POST
def platform_admin_content_action(request):
    kind = request.POST.get("kind", "")
    tab = request.POST.get("tab", "reports")

    if kind == "delete_report":
        report = get_object_or_404(ProblemReport, id=request.POST.get("report_id"))
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.report.deleted",
            target_type="ProblemReport",
            target_id=str(report.public_reference),
            details={"title": report.title},
        )
        title = report.title
        report.delete()
        messages.success(request, f"Deleted problem report '{title}'.")
        return _platform_admin_redirect("reports")

    elif kind == "toggle_challenge_public":
        challenge = get_object_or_404(Challenge, id=request.POST.get("challenge_id"))
        challenge.is_public = not challenge.is_public
        challenge.save(update_fields=["is_public"])
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.challenge.visibility_toggled",
            target_type="Challenge",
            target_id=str(challenge.id),
            details={"title": challenge.title, "is_public": challenge.is_public},
        )
        messages.success(request, f"Challenge '{challenge.title}' is now {'public' if challenge.is_public else 'hidden'}.")
        return _platform_admin_redirect("challenges")

    elif kind == "delete_challenge":
        challenge = get_object_or_404(Challenge, id=request.POST.get("challenge_id"))
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.challenge.deleted",
            target_type="Challenge",
            target_id=str(challenge.id),
            details={"title": challenge.title},
        )
        title = challenge.title
        challenge.delete()
        messages.success(request, f"Deleted challenge '{title}'.")
        return _platform_admin_redirect("challenges")

    elif kind == "toggle_community_active":
        comm = get_object_or_404(Community, id=request.POST.get("community_id"))
        comm.is_active = not comm.is_active
        comm.save(update_fields=["is_active"])
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.community.toggled",
            target_type="Community",
            target_id=str(comm.id),
            details={"name": comm.name, "is_active": comm.is_active},
        )
        messages.success(request, f"Community '{comm.name}' is now {'active' if comm.is_active else 'hidden'}.")
        return _platform_admin_redirect("communities")

    elif kind == "delete_post":
        post = get_object_or_404(Post, id=request.POST.get("post_id"))
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.post.deleted",
            target_type="Post",
            target_id=str(post.public_reference),
            details={"title": post.title or post.content[:60]},
        )
        post.delete()
        messages.success(request, "Deleted community post.")
        return _platform_admin_redirect("communities")

    elif kind == "delete_team":
        team = get_object_or_404(Team, id=request.POST.get("team_id"))
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.team.deleted",
            target_type="Team",
            target_id=str(team.public_reference),
            details={"name": team.name},
        )
        name = team.name
        team.delete()
        messages.success(request, f"Deleted team '{name}'.")
        return _platform_admin_redirect("teams")

    messages.error(request, "Unknown content management action.")
    return _platform_admin_redirect(tab)


@superadmin_required
@require_POST
def platform_admin_taxonomy_action(request):
    kind = request.POST.get("kind", "")

    if kind == "create_category":
        name = request.POST.get("name", "").strip()
        description = request.POST.get("description", "").strip()
        if len(name) < 2:
            messages.error(request, "Category name must be at least 2 characters.")
            return _platform_admin_redirect("infra")
        slug = slugify(name)
        if Category.objects.filter(Q(name__iexact=name) | Q(slug=slug)).exists():
            messages.error(request, f"A category named '{name}' already exists.")
            return _platform_admin_redirect("infra")
        cat = Category.objects.create(name=name, slug=slug, description=description, is_active=True)
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.category.created",
            target_type="Category",
            target_id=str(cat.id),
            details={"name": cat.name, "slug": cat.slug},
        )
        messages.success(request, f"Created category '{cat.name}'.")

    elif kind == "toggle_category":
        cat = get_object_or_404(Category, id=request.POST.get("category_id"))
        cat.is_active = not cat.is_active
        cat.save(update_fields=["is_active"])
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.category.toggled",
            target_type="Category",
            target_id=str(cat.id),
            details={"name": cat.name, "is_active": cat.is_active},
        )
        messages.success(request, f"Updated category '{cat.name}' ({'active' if cat.is_active else 'hidden'}).")

    elif kind == "delete_category":
        cat = get_object_or_404(Category, id=request.POST.get("category_id"))
        if ProblemReport.objects.filter(category=cat).exists() or Challenge.objects.filter(category=cat).exists():
            messages.error(request, f"Cannot delete '{cat.name}' while reports or challenges reference it. Hide it instead.")
            return _platform_admin_redirect("infra")
        name = cat.name
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.category.deleted",
            target_type="Category",
            target_id=str(cat.id),
            details={"name": name},
        )
        cat.delete()
        messages.success(request, f"Deleted category '{name}'.")

    elif kind == "create_locality":
        name = request.POST.get("name", "").strip()
        locality_type = request.POST.get("locality_type", Locality.LocalityType.NEIGHBOURHOOD)
        parent_id = request.POST.get("parent_id", "").strip()
        if len(name) < 2:
            messages.error(request, "Locality name must be at least 2 characters.")
            return _platform_admin_redirect("infra")
        if locality_type not in dict(Locality.LocalityType.choices):
            messages.error(request, "Invalid locality type.")
            return _platform_admin_redirect("infra")
        parent = Locality.objects.filter(id=parent_id).first() if parent_id.isdecimal() else None
        loc = Locality.objects.create(name=name, locality_type=locality_type, parent=parent, is_active=True)
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.locality.created",
            target_type="Locality",
            target_id=str(loc.id),
            details={"name": loc.name, "type": loc.locality_type},
        )
        messages.success(request, f"Added locality '{loc.name}'.")

    elif kind == "toggle_locality":
        loc = get_object_or_404(Locality, id=request.POST.get("locality_id"))
        loc.is_active = not loc.is_active
        loc.save(update_fields=["is_active"])
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.locality.toggled",
            target_type="Locality",
            target_id=str(loc.id),
            details={"name": loc.name, "is_active": loc.is_active},
        )
        messages.success(request, f"Updated locality '{loc.name}' ({'active' if loc.is_active else 'inactive'}).")

    elif kind == "delete_locality":
        loc = get_object_or_404(Locality, id=request.POST.get("locality_id"))
        if ProblemReport.objects.filter(locality=loc).exists() or Challenge.objects.filter(locality=loc).exists():
            messages.error(request, f"Cannot delete '{loc.name}' while reports or challenges reference it. Mark it inactive instead.")
            return _platform_admin_redirect("infra")
        name = loc.name
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.locality.deleted",
            target_type="Locality",
            target_id=str(loc.id),
            details={"name": name},
        )
        loc.delete()
        messages.success(request, f"Deleted locality '{name}'.")

    else:
        messages.error(request, "Invalid platform infrastructure action.")

    return _platform_admin_redirect("infra")


@superadmin_required
@require_POST
def platform_admin_verification_action(request):
    kind = request.POST.get("kind")
    notes = request.POST.get("review_notes", "").strip()[:500]

    if kind in {"approve_verification", "reject_verification", "revoke_verification"}:
        vr = get_object_or_404(VerificationRequest.objects.select_related("user"), id=request.POST.get("request_id"))
        prev_status = vr.status
        if kind == "approve_verification":
            vr.approve(request.user, notes=notes)
            AuditEvent.objects.create(
                actor=request.user,
                action="platform_admin.verification.approved",
                target_type="VerificationRequest",
                target_id=str(vr.id),
                previous_data={"status": prev_status},
                new_data={"status": vr.status, "badge_type": vr.badge_type},
                details={"user_email": vr.user.email, "badge_type": vr.badge_type},
            )
            Notification.notify(
                recipient=vr.user,
                actor=request.user,
                verb=f"approved your {vr.get_badge_type_display()} verification badge",
                category=Notification.Category.SYSTEM,
                target_url="/accounts/profile/",
            )
            messages.success(request, f"Approved {vr.get_badge_type_display()} badge for {vr.user.get_public_name()}.")
        else:
            vr.status = (
                VerificationRequest.Status.REVOKED
                if kind == "revoke_verification"
                else VerificationRequest.Status.REJECTED
            )
            vr.reviewed_by = request.user
            vr.review_notes = notes
            vr.reviewed_at = timezone.now()
            vr.save()
            AuditEvent.objects.create(
                actor=request.user,
                action=f"platform_admin.verification.{vr.status}",
                target_type="VerificationRequest",
                target_id=str(vr.id),
                previous_data={"status": prev_status},
                new_data={"status": vr.status},
                details={"user_email": vr.user.email, "notes": notes},
            )
            messages.warning(request, f"Marked verification request as {vr.get_status_display()}.")

    elif kind in {"approve_moderator_app", "reject_moderator_app"}:
        app = get_object_or_404(ModeratorApplication.objects.select_related("user"), id=request.POST.get("application_id"))
        prev_status = app.status
        if kind == "approve_moderator_app":
            with transaction.atomic():
                app.status = ModeratorApplication.Status.APPROVED
                app.reviewed_by = request.user
                app.review_notes = notes
                app.reviewed_at = timezone.now()
                app.save()
                app.user.is_moderator = True
                app.user.is_staff = True
                app.user.save(update_fields=["is_moderator", "is_staff"])
                UserRole.objects.get_or_create(
                    user=app.user,
                    role=UserRole.Role.MODERATOR,
                    defaults={"granted_by": request.user},
                )
                AuditEvent.objects.create(
                    actor=request.user,
                    action="platform_admin.moderator_app.approved",
                    target_type="ModeratorApplication",
                    target_id=str(app.id),
                    previous_data={"status": prev_status, "is_moderator": False},
                    new_data={"status": app.status, "is_moderator": True},
                    details={"user_email": app.user.email},
                )
            Notification.notify(
                recipient=app.user,
                actor=request.user,
                verb="approved your Moderator application",
                category=Notification.Category.SYSTEM,
                target_url="/moderation/",
            )
            messages.success(request, f"{app.user.get_public_name()} is now a Moderator.")
        else:
            app.status = ModeratorApplication.Status.REJECTED
            app.reviewed_by = request.user
            app.review_notes = notes
            app.reviewed_at = timezone.now()
            app.save()
            AuditEvent.objects.create(
                actor=request.user,
                action="platform_admin.moderator_app.rejected",
                target_type="ModeratorApplication",
                target_id=str(app.id),
                previous_data={"status": prev_status},
                new_data={"status": app.status},
                details={"user_email": app.user.email, "notes": notes},
            )
            messages.info(request, f"Declined Moderator application from {app.user.get_public_name()}.")

    else:
        messages.error(request, "Invalid verification action.")

    return _platform_admin_redirect("verifications")


@superadmin_required
@require_POST
def platform_admin_authority_action(request):
    User = get_user_model()
    kind = request.POST.get("kind")

    if kind == "create_authority":
        name = (request.POST.get("name") or "").strip()
        institution_type = request.POST.get("institution_type") or Authority.InstitutionType.MUNICIPAL_CORP
        jurisdiction = (request.POST.get("jurisdiction") or "").strip()
        address = (request.POST.get("address") or "").strip()
        website = (request.POST.get("website") or "").strip()
        locality_id = (request.POST.get("locality_id") or "").strip()
        if len(name) < 2 or not jurisdiction:
            messages.error(request, "Institution name and jurisdiction description are required.")
            return _platform_admin_redirect("authorities")
        if Authority.objects.filter(name__iexact=name).exists():
            messages.error(request, f"Institution '{name}' already exists.")
            return _platform_admin_redirect("authorities")
        locality = Locality.objects.filter(id=locality_id).first() if locality_id.isdecimal() else None
        with transaction.atomic():
            authority = Authority.objects.create(
                name=name,
                institution_type=institution_type,
                jurisdiction=jurisdiction,
                address=address,
                website=website,
                locality=locality,
                verification_status=Authority.VerificationStatus.VERIFIED,
                verified_by=request.user,
                verified_at=timezone.now(),
            )
            if locality:
                InstitutionJurisdiction.objects.get_or_create(authority=authority, locality=locality)
            AuditEvent.objects.create(
                actor=request.user,
                action="platform_admin.authority.created",
                target_type="Authority",
                target_id=str(authority.id),
                new_data={"name": authority.name, "status": authority.verification_status},
            )
        messages.success(request, f"Registered and verified institution '{authority.name}'.")

    elif kind == "toggle_authority_status":
        authority = get_object_or_404(Authority, id=request.POST.get("authority_id"))
        prev_status = authority.verification_status
        if authority.verification_status == Authority.VerificationStatus.VERIFIED:
            authority.verification_status = Authority.VerificationStatus.SUSPENDED
        else:
            authority.verification_status = Authority.VerificationStatus.VERIFIED
            authority.verified_by = request.user
            authority.verified_at = timezone.now()
        authority.save()
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.authority.status_changed",
            target_type="Authority",
            target_id=str(authority.id),
            previous_data={"verification_status": prev_status},
            new_data={"verification_status": authority.verification_status},
        )
        messages.success(request, f"Updated '{authority.name}' status to {authority.get_verification_status_display()}.")

    elif kind == "create_department":
        authority = get_object_or_404(Authority, id=request.POST.get("authority_id"))
        name = (request.POST.get("name") or "").strip()
        responsibility = (request.POST.get("responsibility") or "").strip()
        if len(name) < 2:
            messages.error(request, "Department name must be at least 2 characters.")
            return _platform_admin_redirect("authorities")
        dept, created = Department.objects.get_or_create(
            authority=authority,
            name=name,
            defaults={"responsibility": responsibility, "is_active": True},
        )
        if created:
            AuditEvent.objects.create(
                actor=request.user,
                action="platform_admin.department.created",
                target_type="Department",
                target_id=str(dept.id),
                new_data={"authority": authority.name, "name": dept.name},
            )
            messages.success(request, f"Added department '{dept.name}' under {authority.name}.")
        else:
            messages.info(request, f"Department '{dept.name}' already exists under {authority.name}.")

    elif kind == "onboard_rep":
        authority = get_object_or_404(Authority, id=request.POST.get("authority_id"))
        rep_user = get_object_or_404(User, id=request.POST.get("user_id"))
        dept_id = (request.POST.get("department_id") or "").strip()
        department = Department.objects.filter(id=dept_id, authority=authority).first() if dept_id.isdecimal() else None
        title = (request.POST.get("title") or "").strip()
        jurisdiction_ids = [jid for jid in request.POST.getlist("jurisdiction_ids") if str(jid).isdecimal()]
        with transaction.atomic():
            rep, _created = AuthorityRepresentative.objects.update_or_create(
                authority=authority,
                user=rep_user,
                defaults={
                    "department": department,
                    "title": title,
                    "is_active": True,
                    "verification_status": AuthorityRepresentative.VerificationStatus.VERIFIED,
                    "verified_by": request.user,
                    "verified_at": timezone.now(),
                },
            )
            if jurisdiction_ids:
                rep.jurisdictions.set(Locality.objects.filter(id__in=jurisdiction_ids))
            UserRole.objects.get_or_create(
                user=rep_user,
                role=UserRole.Role.MUNICIPAL_REP,
                defaults={"granted_by": request.user},
            )
            AuditEvent.objects.create(
                actor=request.user,
                action="platform_admin.representative.onboarded",
                target_type="AuthorityRepresentative",
                target_id=str(rep.id),
                new_data={
                    "user": rep_user.email,
                    "authority": authority.name,
                    "department": department.name if department else "",
                },
            )
        Notification.notify(
            recipient=rep_user,
            actor=request.user,
            verb=f"verified you as Municipal Representative for {authority.name}",
            category=Notification.Category.SYSTEM,
            target_url="/authorities/workspace/",
        )
        messages.success(request, f"Verified {rep_user.get_public_name()} as Municipal Representative for {authority.name}.")

    elif kind == "toggle_rep":
        rep = get_object_or_404(AuthorityRepresentative.objects.select_related("user", "authority"), id=request.POST.get("rep_id"))
        if rep.is_verified:
            rep.is_active = False
            rep.verification_status = AuthorityRepresentative.VerificationStatus.SUSPENDED
        else:
            rep.is_active = True
            rep.verification_status = AuthorityRepresentative.VerificationStatus.VERIFIED
            rep.verified_by = request.user
            rep.verified_at = timezone.now()
        rep.save()
        AuditEvent.objects.create(
            actor=request.user,
            action="platform_admin.representative.toggled",
            target_type="AuthorityRepresentative",
            target_id=str(rep.id),
            new_data={"is_active": rep.is_active, "status": rep.verification_status},
        )
        messages.success(request, f"Updated representative status for {rep.user.get_public_name()}.")

    else:
        messages.error(request, "Invalid institution action.")

    return _platform_admin_redirect("authorities")


def _flag_target_exists(target_type, target_id):
    from apps.social.models import Post, PostComment
    from apps.collaboration.models import DiscussionThread, Comment

    if not str(target_id).isdecimal():
        return False
    oid = int(target_id)
    if target_type == ContentFlag.TargetType.POST:
        return Post.objects.filter(id=oid).exists()
    if target_type == ContentFlag.TargetType.POST_COMMENT:
        return PostComment.objects.filter(id=oid).exists()
    if target_type == ContentFlag.TargetType.THREAD:
        return DiscussionThread.objects.filter(id=oid).exists()
    if target_type == ContentFlag.TargetType.COMMENT:
        return Comment.objects.filter(id=oid).exists()
    if target_type == ContentFlag.TargetType.CHALLENGE:
        return Challenge.objects.filter(id=oid).exists()
    return False


@login_required
@require_POST
def flag_content_view(request):
    from django.db import IntegrityError
    from django.utils.http import url_has_allowed_host_and_scheme

    target_type = request.POST.get("target_type")
    target_id = (request.POST.get("target_id") or "").strip()[:80]
    reason = request.POST.get("reason", ContentFlag.Reason.OTHER)
    details = (request.POST.get("details") or "").strip()[:1500]
    if target_type not in dict(ContentFlag.TargetType.choices) or not _flag_target_exists(target_type, target_id):
        messages.error(request, "Invalid content flag request.")
        return redirect("public:feed")
    if reason not in dict(ContentFlag.Reason.choices):
        reason = ContentFlag.Reason.OTHER

    referer = request.META.get("HTTP_REFERER", "")
    safe_target = (
        referer
        if referer and url_has_allowed_host_and_scheme(
            referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        )
        else "public:feed"
    )

    if ContentFlag.objects.filter(
        reporter=request.user,
        target_type=target_type,
        target_id=target_id,
        status=ContentFlag.Status.OPEN,
    ).exists():
        messages.info(request, "You have already flagged this content for moderator review.")
        return redirect(safe_target)

    try:
        with transaction.atomic():
            flag = ContentFlag.objects.create(
                reporter=request.user,
                target_type=target_type,
                target_id=target_id,
                reason=reason,
                details=details,
            )
            AuditEvent.objects.create(
                actor=request.user,
                action="moderation.content_flagged",
                target_type=target_type,
                target_id=target_id,
                new_data={"flag_id": flag.id, "reason": reason},
            )
    except IntegrityError:
        messages.info(request, "You have already flagged this content for moderator review.")
        return redirect(safe_target)

    messages.success(request, "Content flagged for Moderator safety review.")
    return redirect(safe_target)


def _attach_flag_previews(flags):
    """Resolve previews and navigation links for flagged objects without N+1 queries."""
    from django.urls import reverse
    from apps.social.models import Post, PostComment
    from apps.collaboration.models import DiscussionThread, Comment

    ids_by_type = {t: [] for t, _ in ContentFlag.TargetType.choices}
    for flag in flags:
        try:
            ids_by_type.setdefault(flag.target_type, []).append(int(flag.target_id))
        except (TypeError, ValueError):
            pass

    posts = (
        Post.objects.select_related("author", "category", "locality", "community")
        .in_bulk(ids_by_type.get(ContentFlag.TargetType.POST, []))
        if ids_by_type.get(ContentFlag.TargetType.POST)
        else {}
    )
    post_comments = (
        PostComment.objects.select_related("author", "post", "post__community", "post__locality")
        .in_bulk(ids_by_type.get(ContentFlag.TargetType.POST_COMMENT, []))
        if ids_by_type.get(ContentFlag.TargetType.POST_COMMENT)
        else {}
    )
    threads = (
        DiscussionThread.objects.select_related("created_by", "challenge")
        .in_bulk(ids_by_type.get(ContentFlag.TargetType.THREAD, []))
        if ids_by_type.get(ContentFlag.TargetType.THREAD)
        else {}
    )
    comments = (
        Comment.objects.select_related("author", "thread")
        .in_bulk(ids_by_type.get(ContentFlag.TargetType.COMMENT, []))
        if ids_by_type.get(ContentFlag.TargetType.COMMENT)
        else {}
    )
    challenges = (
        Challenge.objects.select_related("category", "locality", "created_by")
        .in_bulk(ids_by_type.get(ContentFlag.TargetType.CHALLENGE, []))
        if ids_by_type.get(ContentFlag.TargetType.CHALLENGE)
        else {}
    )

    for flag in flags:
        preview = None
        try:
            oid = int(flag.target_id)
        except (TypeError, ValueError):
            oid = None

        if oid is not None:
            if flag.target_type == ContentFlag.TargetType.POST and oid in posts:
                obj = posts[oid]
                ctx_parts = [obj.get_post_type_display()]
                if obj.community:
                    ctx_parts.append(obj.community.name)
                    url = reverse("social:community_detail", kwargs={"slug": obj.community.slug})
                elif obj.locality:
                    ctx_parts.append(obj.locality.name)
                    url = f"{reverse('public:feed')}?locality={obj.locality_id}"
                else:
                    url = reverse("public:feed")
                preview = {
                    "exists": True,
                    "title": obj.title or f"{obj.get_post_type_display()} post",
                    "body": obj.content,
                    "author": obj.author,
                    "created_at": obj.created_at,
                    "context_label": " · ".join(ctx_parts),
                    "image_url": obj.get_image_url(),
                    "url": url,
                }
            elif flag.target_type == ContentFlag.TargetType.POST_COMMENT and oid in post_comments:
                obj = post_comments[oid]
                parent = obj.post
                url = (
                    reverse("social:community_detail", kwargs={"slug": parent.community.slug})
                    if parent.community
                    else (f"{reverse('public:feed')}?locality={parent.locality_id}" if parent.locality_id else reverse("public:feed"))
                )
                preview = {
                    "exists": True,
                    "title": f"Comment on: {parent.title or 'Community post'}",
                    "body": obj.content,
                    "author": obj.author,
                    "created_at": obj.created_at,
                    "context_label": parent.community.name if parent.community else "Public feed",
                    "image_url": "",
                    "url": url,
                }
            elif flag.target_type == ContentFlag.TargetType.THREAD and oid in threads:
                obj = threads[oid]
                preview = {
                    "exists": True,
                    "title": obj.title,
                    "body": obj.description or "",
                    "author": obj.created_by,
                    "created_at": obj.created_at,
                    "context_label": obj.challenge.title if obj.challenge else "Community Forum",
                    "image_url": "",
                    "url": reverse("collaboration:thread_detail", kwargs={"thread_id": obj.id}),
                }
            elif flag.target_type == ContentFlag.TargetType.COMMENT and oid in comments:
                obj = comments[oid]
                preview = {
                    "exists": True,
                    "title": f"Reply in: {obj.thread.title}",
                    "body": obj.content,
                    "author": obj.author,
                    "created_at": obj.created_at,
                    "context_label": "Discussion thread",
                    "image_url": "",
                    "url": reverse("collaboration:thread_detail", kwargs={"thread_id": obj.thread_id}),
                }
            elif flag.target_type == ContentFlag.TargetType.CHALLENGE and oid in challenges:
                obj = challenges[oid]
                preview = {
                    "exists": True,
                    "title": obj.title,
                    "body": obj.problem_statement,
                    "author": obj.created_by,
                    "created_at": obj.created_at,
                    "context_label": f"{obj.category.name} · {obj.locality.name}",
                    "image_url": "",
                    "url": reverse("challenges:challenge_detail", kwargs={"slug": obj.slug}),
                }

        flag.preview = preview or {"exists": False}


@user_passes_test(is_moderator)
def flags_queue_view(request):
    status_filter = request.GET.get("status", "all")
    qs = ContentFlag.objects.select_related("reporter", "resolved_by").order_by("status", "-created_at")
    open_count = ContentFlag.objects.filter(status=ContentFlag.Status.OPEN).count()
    reviewed_count = ContentFlag.objects.exclude(status=ContentFlag.Status.OPEN).count()
    if status_filter == "open":
        qs = qs.filter(status=ContentFlag.Status.OPEN)
    elif status_filter == "closed":
        qs = qs.exclude(status=ContentFlag.Status.OPEN)
    else:
        status_filter = "all"
    flags = list(qs[:80])
    _attach_flag_previews(flags)
    return render(
        request,
        "moderation/flags_queue.html",
        {
            "flags": flags,
            "status_filter": status_filter,
            "open_count": open_count,
            "reviewed_count": reviewed_count,
        },
    )


@user_passes_test(is_moderator)
@require_POST
def resolve_flag_view(request, flag_id):
    flag = get_object_or_404(ContentFlag, id=flag_id)
    decision = request.POST.get("decision")
    if decision not in {ContentFlag.Status.RESOLVED, ContentFlag.Status.DISMISSED}:
        messages.error(request, "Choose Resolve or Dismiss.")
        return redirect("moderation:flags_queue")
    prev = flag.status
    flag.status = decision
    flag.resolved_by = request.user
    flag.resolution_note = (request.POST.get("resolution_note") or "").strip()[:500]
    flag.resolved_at = timezone.now()
    flag.save(update_fields=["status", "resolved_by", "resolution_note", "resolved_at"])
    AuditEvent.objects.create(
        actor=request.user,
        action=f"moderation.content_flag.{decision}",
        target_type="ContentFlag",
        target_id=str(flag.id),
        previous_data={"status": prev},
        new_data={"status": decision, "note": flag.resolution_note},
    )
    messages.success(request, f"Content flag marked as {flag.get_status_display()}.")
    return redirect("moderation:flags_queue")
