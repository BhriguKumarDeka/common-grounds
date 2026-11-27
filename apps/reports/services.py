from django.db import transaction
from django.core.files import File

from apps.moderation.models import ModerationCase
from .storage import private_report_storage

from .models import ProblemReport, ReportEvidence


@transaction.atomic
def submit_report(report, *, submitted_by, evidence_file=None, evidence_description=""):
    """Persist a report and its review case through the single intake path."""
    report.submitted_by = submitted_by
    report.status = ProblemReport.Status.SUBMITTED
    if evidence_file and not report.image:
        report.image = evidence_file

    # Social posts use public media storage. Copy their attachment into private
    # report storage before it is associated with a pending formal report.
    if report.image and report.image.storage != private_report_storage:
        source = report.image
        source.open("rb")
        private_name = private_report_storage.save(source.name, File(source))
        report.image = private_name
    report.save()

    if report.image:
        ReportEvidence.objects.create(
            problem_report=report,
            uploaded_by=submitted_by,
            file=report.image,
            description=evidence_description[:255],
            visibility=ReportEvidence.Visibility.RESTRICTED,
        )

    ModerationCase.objects.get_or_create(
        report=report,
        defaults={
            "status": ModerationCase.Status.OPEN,
            "priority": ModerationCase.Priority.MEDIUM,
        },
    )
    return report
