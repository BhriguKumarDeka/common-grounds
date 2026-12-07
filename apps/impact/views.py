from io import BytesIO
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from PIL import Image, ImageOps

from apps.accounts.models import Notification
from apps.authorities.models import AuthorityCase
from apps.authorities.views import _get_authorized_rep_for_case
from apps.challenges.models import Challenge
from apps.collaboration.models import Team
from apps.geography.models import Locality
from apps.moderation.models import AuditEvent
from apps.moderation.views import is_moderator
from apps.reports.models import ProblemReport
from apps.social.models import Post
from apps.taxonomy.models import Category

from .models import (
    CommunityReview,
    CompletionEvidence,
    CompletionSubmission,
    CompletionVerification,
    ImpactReceipt,
)


def _strip_exif_if_image(uploaded_file):
    name = (uploaded_file.name or "").lower()
    if not any(name.endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp")):
        return uploaded_file
    try:
        uploaded_file.seek(0)
        img = Image.open(uploaded_file)
        img = ImageOps.exif_transpose(img)
        fmt = "PNG" if name.endswith(".png") else ("WEBP" if name.endswith(".webp") else "JPEG")
        if fmt == "JPEG" and img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        buf = BytesIO()
        img.save(buf, format=fmt)
        return ContentFile(buf.getvalue(), name=uploaded_file.name)
    except Exception:
        uploaded_file.seek(0)
        return uploaded_file


def impact_archive_view(request):
    category_slug = request.GET.get("category", "")
    locality_id = request.GET.get("locality", "")
    query = (request.GET.get("q") or "").strip()

    receipts = (
        ImpactReceipt.objects.select_related(
            "problem_report",
            "problem_report__category",
            "problem_report__locality",
            "challenge",
            "challenge__category",
            "challenge__locality",
            "authority_case",
            "authority_case__authority",
            "completion_submission",
            "verified_by",
        )
        .order_by("-published_at")
    )
    if category_slug:
        receipts = receipts.filter(
            Q(problem_report__category__slug=category_slug) | Q(challenge__category__slug=category_slug)
        )
    if locality_id.isdecimal():
        receipts = receipts.filter(
            Q(problem_report__locality_id=locality_id)
            | Q(challenge__locality_id=locality_id)
            | Q(authority_case__locality_id=locality_id)
        )
    if query:
        receipts = receipts.filter(
            Q(summary__icontains=query)
            | Q(problem_report__title__icontains=query)
            | Q(challenge__title__icontains=query)
        )

    pending_submissions = (
        CompletionSubmission.objects.exclude(status=CompletionSubmission.Status.ACCEPTED)
        .select_related("authority_case__authority", "challenge", "problem_report", "submitted_by", "republished_post")
        .prefetch_related("evidences", "community_reviews")
        .order_by("-submitted_at")[:12]
    )

    return render(request, "impact/archive.html", {
        "receipts": receipts[:50],
        "pending_submissions": pending_submissions,
        "categories": Category.objects.filter(is_active=True).order_by("name"),
        "localities": Locality.objects.filter(is_active=True).order_by("name"),
        "selected_category": category_slug,
        "selected_locality": locality_id,
        "query": query,
    })


@login_required
@require_POST
def submit_completion_view(request):
    authority_case_id = (request.POST.get("authority_case_id") or "").strip()
    challenge_id = (request.POST.get("challenge_id") or "").strip()
    problem_report_id = (request.POST.get("problem_report_id") or "").strip()
    description = (request.POST.get("completion_description") or "").strip()
    evidence_type = request.POST.get("evidence_type") or CompletionEvidence.EvidenceType.AFTER_PHOTO
    if evidence_type not in dict(CompletionEvidence.EvidenceType.choices):
        evidence_type = CompletionEvidence.EvidenceType.AFTER_PHOTO
    files = request.FILES.getlist("evidence_files")

    acase = get_object_or_404(AuthorityCase.objects.select_related("problem_report", "authority"), id=authority_case_id) if authority_case_id.isdecimal() else None
    challenge = get_object_or_404(Challenge, id=challenge_id) if challenge_id.isdecimal() else None
    report = get_object_or_404(ProblemReport, id=problem_report_id) if problem_report_id.isdecimal() else None

    if acase and not report:
        report = acase.problem_report

    if not any([acase, challenge, report]):
        messages.error(request, "Select a valid case, challenge, or report to submit completion for.")
        return redirect("impact:archive")

    # Authorization checks
    authorized = request.user.is_platform_moderator
    if acase and _get_authorized_rep_for_case(request.user, acase):
        authorized = True
    if challenge and (
        challenge.steward_id == request.user.id
        or Team.objects.filter(challenge=challenge, lead=request.user).exists()
    ):
        authorized = True
    if not authorized:
        raise PermissionDenied("Only assigned representatives, team leads, stewards, or moderators may submit completion claims.")

    if len(description) < 15:
        messages.error(request, "Describe the completed work clearly (at least 15 characters).")
        return redirect("authorities:case_detail", ref=acase.public_reference) if acase else redirect("impact:archive")

    if not files:
        messages.error(request, "Attach at least one photo or field document as completion evidence.")
        return redirect("authorities:case_detail", ref=acase.public_reference) if acase else redirect("impact:archive")

    open_statuses = (
        CompletionSubmission.Status.SUBMITTED,
        CompletionSubmission.Status.UNDER_REVIEW,
    )
    existing_open = None
    if acase:
        existing_open = CompletionSubmission.objects.filter(authority_case=acase, status__in=open_statuses).first()
    elif challenge:
        existing_open = CompletionSubmission.objects.filter(challenge=challenge, status__in=open_statuses).first()
    elif report:
        existing_open = CompletionSubmission.objects.filter(problem_report=report, status__in=open_statuses).first()
    if existing_open:
        messages.info(request, "A completion submission is already open for review on this record.")
        return redirect("impact:submission_detail", ref=existing_open.public_reference)

    with transaction.atomic():
        submission = CompletionSubmission.objects.create(
            authority_case=acase,
            challenge=challenge,
            problem_report=report,
            submitted_by=request.user,
            completion_description=description,
            status=CompletionSubmission.Status.SUBMITTED,
        )
        for f in files:
            CompletionEvidence.objects.create(
                submission=submission,
                uploaded_by=request.user,
                file=_strip_exif_if_image(f),
                evidence_type=evidence_type,
                description=f.name[:255],
            )
        if acase:
            acase.status = AuthorityCase.Status.COMPLETION_SUBMITTED
            acase.save(update_fields=["status", "updated_at"])
        if report:
            report.resolution_status = ProblemReport.ResolutionStatus.COMPLETION_SUBMITTED
            report.save()
        AuditEvent.objects.create(
            actor=request.user,
            action="impact.completion.submitted",
            target_type="CompletionSubmission",
            target_id=str(submission.public_reference),
            new_data={"evidence_count": len(files)},
        )

    if report and report.submitted_by_id != request.user.id:
        Notification.notify(
            recipient=report.submitted_by,
            actor=request.user,
            verb=f"submitted completion evidence for '{report.title}'",
            category=Notification.Category.CIVIC,
            target_url=f"/impact/submissions/{submission.public_reference}/",
        )
    messages.success(request, "Completion claim and evidence submitted for independent Moderator and Community verification.")
    return redirect("impact:submission_detail", ref=submission.public_reference)


def submission_detail_view(request, ref):
    submission = get_object_or_404(
        CompletionSubmission.objects.select_related(
            "authority_case",
            "authority_case__authority",
            "authority_case__department",
            "challenge",
            "problem_report",
            "submitted_by",
            "republished_post",
        ).prefetch_related("evidences", "verifications__moderator", "community_reviews__user", "impact_receipts"),
        public_reference=ref,
    )
    user_review = (
        submission.community_reviews.filter(user=request.user).first()
        if request.user.is_authenticated
        else None
    )
    can_moderate = request.user.is_authenticated and request.user.is_platform_moderator and request.user.id != submission.submitted_by_id
    receipt = submission.impact_receipts.order_by("-published_at").first()

    return render(request, "impact/submission_detail.html", {
        "submission": submission,
        "evidences": submission.evidences.all(),
        "verifications": submission.verifications.all(),
        "reviews": submission.community_reviews.all(),
        "user_review": user_review,
        "can_moderate": can_moderate,
        "receipt": receipt,
    })


@user_passes_test(is_moderator)
@require_POST
def republish_completion_view(request, ref):
    submission = get_object_or_404(
        CompletionSubmission.objects.select_related("authority_case__authority", "challenge", "problem_report"),
        public_reference=ref,
    )
    if submission.republished_post_id:
        messages.info(request, "This completion update has already been republished to the community feed.")
        return redirect("impact:submission_detail", ref=submission.public_reference)

    locality = (
        submission.authority_case.locality if submission.authority_case_id
        else (submission.problem_report.locality if submission.problem_report_id else (submission.challenge.locality if submission.challenge_id else None))
    )
    category = (
        submission.problem_report.category if submission.problem_report_id
        else (submission.challenge.category if submission.challenge_id else None)
    )
    with transaction.atomic():
        post = Post.objects.create(
            author=request.user,
            post_type=Post.PostType.UPDATE,
            title=f"Completion Evidence: {submission.target_title}"[:200],
            content=(
                f"{submission.completion_description[:1800]}\n\n"
                f"Submitted for public community verification — confirm or dispute on the verification record."
            ),
            locality=locality,
            category=category,
            linked_challenge=submission.challenge,
            visibility=Post.Visibility.PUBLIC,
            is_republication=True,
        )
        submission.republished_post = post
        if submission.status == CompletionSubmission.Status.SUBMITTED:
            submission.status = CompletionSubmission.Status.UNDER_REVIEW
        submission.save(update_fields=["republished_post", "status", "updated_at"])
        if submission.problem_report_id:
            submission.problem_report.resolution_status = ProblemReport.ResolutionStatus.COMMUNITY_REVIEW
            submission.problem_report.save()
        AuditEvent.objects.create(
            actor=request.user,
            action="impact.completion.republished_to_feed",
            target_type="CompletionSubmission",
            target_id=str(submission.public_reference),
            new_data={"post_reference": str(post.public_reference)},
        )

    messages.success(request, "Republished completion update to the public Community Feed for citizen verification.")
    return redirect("impact:submission_detail", ref=submission.public_reference)


@user_passes_test(is_moderator)
@require_POST
def verify_completion_view(request, ref):
    submission = get_object_or_404(
        CompletionSubmission.objects.select_related("authority_case", "challenge", "problem_report", "submitted_by"),
        public_reference=ref,
    )
    if submission.submitted_by_id == request.user.id:
        raise PermissionDenied("Self-verification is strictly prohibited: the submitter cannot verify their own completion work.")

    if submission.authority_case_id and _get_authorized_rep_for_case(request.user, submission.authority_case):
        raise PermissionDenied("Representatives of the executing institution cannot independently verify their own authority case.")

    decision = request.POST.get("decision")
    remarks = (request.POST.get("remarks") or "").strip()
    if decision not in dict(CompletionVerification.Decision.choices) or len(remarks) < 5:
        messages.error(request, "Choose a verification decision and include inspection remarks (min 5 characters).")
        return redirect("impact:submission_detail", ref=submission.public_reference)

    prev_status = submission.status
    with transaction.atomic():
        CompletionVerification.objects.create(
            submission=submission,
            moderator=request.user,
            decision=decision,
            remarks=remarks,
        )
        submission.status = decision
        submission.save(update_fields=["status", "updated_at"])

        if decision == CompletionVerification.Decision.ACCEPTED:
            if submission.authority_case_id:
                submission.authority_case.status = AuthorityCase.Status.CLOSED
                submission.authority_case.save(update_fields=["status", "updated_at"])
            if submission.problem_report_id:
                submission.problem_report.resolution_status = ProblemReport.ResolutionStatus.RESOLVED
                submission.problem_report.save()
            if submission.challenge_id and submission.challenge.stage != Challenge.Stage.CLOSED:
                submission.challenge.stage = Challenge.Stage.OUTCOME_PUBLISHED
                submission.challenge.save(update_fields=["stage", "updated_at"])

            if not submission.impact_receipts.exists():
                ImpactReceipt.objects.create(
                    problem_report=submission.problem_report,
                    challenge=submission.challenge,
                    authority_case=submission.authority_case,
                    completion_submission=submission,
                    verified_by=request.user,
                    summary=remarks if len(remarks) > 20 else submission.completion_description[:500],
                    impact_metrics={
                        "evidence_count": submission.evidences.count(),
                        "community_confirmations": submission.confirm_count,
                        "community_disputes": submission.dispute_count,
                    },
                )
        elif decision == CompletionVerification.Decision.DISPUTED:
            if submission.problem_report_id:
                submission.problem_report.resolution_status = ProblemReport.ResolutionStatus.DISPUTED
                submission.problem_report.save()
            if submission.authority_case_id:
                submission.authority_case.status = AuthorityCase.Status.IN_PROGRESS
                submission.authority_case.save(update_fields=["status", "updated_at"])
        else:
            if submission.problem_report_id:
                submission.problem_report.resolution_status = ProblemReport.ResolutionStatus.IN_PROGRESS
                submission.problem_report.save()
            if submission.authority_case_id:
                submission.authority_case.status = AuthorityCase.Status.IN_PROGRESS
                submission.authority_case.save(update_fields=["status", "updated_at"])

        AuditEvent.objects.create(
            actor=request.user,
            action=f"impact.completion.{decision}",
            target_type="CompletionSubmission",
            target_id=str(submission.public_reference),
            previous_data={"status": prev_status},
            new_data={"status": decision, "remarks": remarks[:200]},
        )

    Notification.notify(
        recipient=submission.submitted_by,
        actor=request.user,
        verb=f"marked completion '{submission.target_title}' as {submission.get_status_display()}",
        category=Notification.Category.CIVIC,
        target_url=f"/impact/submissions/{submission.public_reference}/",
    )
    if decision == CompletionVerification.Decision.ACCEPTED:
        receipt = submission.impact_receipts.order_by("-published_at").first()
        messages.success(request, "Completion independently verified! Public Impact Receipt has been published.")
        if receipt:
            return redirect("impact:receipt_detail", ref=receipt.public_reference)
    else:
        messages.warning(request, f"Completion verification recorded as {submission.get_status_display()}.")

    return redirect("impact:submission_detail", ref=submission.public_reference)


@login_required
@require_POST
def community_review_view(request, ref):
    submission = get_object_or_404(CompletionSubmission.objects.select_related("problem_report", "authority_case"), public_reference=ref)
    if request.user.id == submission.submitted_by_id:
        messages.error(request, "The submitter cannot submit community feedback on their own claim.")
        return redirect("impact:submission_detail", ref=submission.public_reference)

    feedback_type = request.POST.get("feedback_type")
    comment = (request.POST.get("comment") or "").strip()[:1000]
    if feedback_type not in dict(CommunityReview.FeedbackType.choices):
        messages.error(request, "Select Confirm or Dispute.")
        return redirect("impact:submission_detail", ref=submission.public_reference)

    with transaction.atomic():
        CommunityReview.objects.update_or_create(
            submission=submission,
            user=request.user,
            defaults={"feedback_type": feedback_type, "comment": comment},
        )
        AuditEvent.objects.create(
            actor=request.user,
            action=f"impact.community_review.{feedback_type}",
            target_type="CompletionSubmission",
            target_id=str(submission.public_reference),
            new_data={"feedback_type": feedback_type, "comment": comment[:200]},
        )
        # If community disputes reach threshold (>= 2), escalate to disputed state cleanly
        if (
            feedback_type == CommunityReview.FeedbackType.DISPUTE
            and submission.dispute_count >= 2
            and submission.status != CompletionSubmission.Status.DISPUTED
        ):
            submission.status = CompletionSubmission.Status.DISPUTED
            submission.save(update_fields=["status", "updated_at"])
            if submission.problem_report_id:
                submission.problem_report.resolution_status = ProblemReport.ResolutionStatus.DISPUTED
                submission.problem_report.save()

    messages.success(request, "Your community verification feedback has been logged permanently.")
    return redirect("impact:submission_detail", ref=submission.public_reference)


def receipt_detail_view(request, ref):
    receipt = get_object_or_404(
        ImpactReceipt.objects.select_related(
            "problem_report",
            "problem_report__category",
            "problem_report__locality",
            "challenge",
            "challenge__category",
            "challenge__locality",
            "authority_case",
            "authority_case__authority",
            "authority_case__department",
            "completion_submission",
            "completion_submission__submitted_by",
            "verified_by",
        ).prefetch_related(
            "completion_submission__evidences",
            "completion_submission__verifications__moderator",
            "completion_submission__community_reviews__user",
        ),
        public_reference=ref,
    )
    return render(request, "impact/receipt_detail.html", {
        "receipt": receipt,
        "submission": receipt.completion_submission,
    })
