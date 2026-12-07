from django.db import transaction
from django.core.files.base import ContentFile
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageOps

from apps.moderation.models import ModerationCase
from .models import ProblemReport, ReportEvidence


def sanitize_report_image(upload):
    """Re-encode supported report images so camera metadata is not published later."""
    upload.open("rb")
    try:
        with Image.open(upload) as original:
            image_format = original.format
            if image_format not in {"JPEG", "PNG", "WEBP", "GIF"}:
                raise ValueError("Use a JPEG, PNG, WebP, or GIF image for report evidence.")
            original.load()
            image = ImageOps.exif_transpose(original)
            if image_format == "JPEG" and image.mode not in {"RGB", "L"}:
                image = image.convert("RGB")
            output = BytesIO()
            image.save(output, format=image_format)
    except (Image.DecompressionBombError, OSError) as error:
        raise ValueError("The uploaded image could not be safely processed.") from error
    finally:
        upload.seek(0)

    extensions = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "GIF": ".gif"}
    stem = Path(upload.name).stem or "report-evidence"
    return ContentFile(output.getvalue(), name=f"{stem}{extensions[image_format]}")


@transaction.atomic
def submit_report(report, *, submitted_by, evidence_file=None, evidence_description="", evidence_public=False):
    """Persist a report and its review case through the single intake path."""
    existing = ProblemReport.objects.filter(
        submitted_by=submitted_by,
        title=report.title,
        description=report.description,
        locality=report.locality,
        status__in=(
            ProblemReport.Status.SUBMITTED,
            ProblemReport.Status.UNDER_REVIEW,
            ProblemReport.Status.NEEDS_INFO,
        ),
    ).first()
    if existing:
        return existing

    report.submitted_by = submitted_by
    report.status = ProblemReport.Status.SUBMITTED
    if evidence_file and not report.image:
        report.image = evidence_file
    if report.image:
        report.image = sanitize_report_image(report.image)
    report.save()

    if report.image:
        ReportEvidence.objects.create(
            problem_report=report,
            uploaded_by=submitted_by,
            file=report.image,
            description=evidence_description[:255],
            visibility=(
                ReportEvidence.Visibility.PUBLIC if evidence_public
                else ReportEvidence.Visibility.RESTRICTED
            ),
        )

    ModerationCase.objects.get_or_create(
        report=report,
        defaults={
            "status": ModerationCase.Status.OPEN,
            "priority": ModerationCase.Priority.MEDIUM,
        },
    )
    return report
