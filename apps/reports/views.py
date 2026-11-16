from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from .models import ProblemReport, ReportEvidence
from .forms import ProblemReportWizardForm
from apps.moderation.models import ModerationCase

@login_required
def report_wizard_view(request):
    if request.method == "POST":
        form = ProblemReportWizardForm(request.POST, request.FILES)
        if form.is_valid():
            report = form.save(commit=False)
            report.submitted_by = request.user
            report.status = ProblemReport.Status.SUBMITTED
            report.save()

            # Handle optional evidence attachment
            evidence_file = form.cleaned_data.get("evidence_file")
            if evidence_file:
                ReportEvidence.objects.create(
                    problem_report=report,
                    uploaded_by=request.user,
                    file=evidence_file,
                    description=form.cleaned_data.get("evidence_description", "")
                )

            # Auto-create open moderation case for review queue
            ModerationCase.objects.create(
                report=report,
                status=ModerationCase.Status.OPEN,
                priority=ModerationCase.Priority.MEDIUM
            )

            messages.success(request, f"Problem report #{report.public_reference} submitted successfully for review.")
            return redirect("reports:report_tracking", ref=report.public_reference)
    else:
        form = ProblemReportWizardForm()

    return render(request, "reports/report_wizard.html", {"form": form})

@login_required
def my_reports_view(request):
    reports = ProblemReport.objects.filter(submitted_by=request.user).order_by("-submitted_at")
    return render(request, "reports/my_reports.html", {"reports": reports})

@login_required
def report_tracking_view(request, ref):
    report = get_object_or_404(ProblemReport, public_reference=ref)
    
    # Access control: only submitter or staff/moderator
    if report.submitted_by != request.user and not request.user.is_staff and not request.user.is_moderator:
        messages.error(request, "You do not have permission to view this report.")
        return redirect("reports:my_reports")

    if request.method == "POST" and "submitter_response" in request.POST:
        response_text = request.POST.get("submitter_response", "").strip()
        if response_text:
            report.clarification_notes += f"\n[Submitter Update]: {response_text}"
            if report.status == ProblemReport.Status.NEEDS_INFO:
                report.status = ProblemReport.Status.UNDER_REVIEW
            report.save()
            messages.success(request, "Your clarification has been submitted to the moderation team.")
            return redirect("reports:report_tracking", ref=report.public_reference)

    return render(request, "reports/report_tracking.html", {"report": report})

def suggest_related_htmx(request):
    """HTMX endpoint to suggest potentially related reports as user types"""
    query = request.GET.get("title", "").strip()
    category_id = request.GET.get("category", "")
    
    if len(query) < 3:
        return render(request, "reports/partials/related_suggestions.html", {"suggestions": []})

    q_filter = Q(title__icontains=query) | Q(description__icontains=query)
    if category_id:
        q_filter &= Q(category_id=category_id)

    suggestions = ProblemReport.objects.filter(q_filter).exclude(
        status=ProblemReport.Status.DRAFT
    )[:4]

    return render(request, "reports/partials/related_suggestions.html", {
        "suggestions": suggestions,
        "query": query
    })

def endorse_report_htmx(request, ref):
    report = get_object_or_404(ProblemReport, public_reference=ref)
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
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "").strip()
        category_id = request.POST.get("category_id")
        locality_id = request.POST.get("locality_id")
        lat = request.POST.get("latitude")
        lng = request.POST.get("longitude")
        location_desc = request.POST.get("approximate_location", "").strip()

        if title and description and category_id and locality_id:
            report = ProblemReport.objects.create(
                submitted_by=request.user,
                category_id=category_id,
                locality_id=locality_id,
                title=title,
                description=description,
                affected_group=request.POST.get("affected_group", "Community Members"),
                approximate_location=location_desc,
                latitude=float(lat) if lat else None,
                longitude=float(lng) if lng else None,
                has_map_pin=bool(lat and lng),
                status=ProblemReport.Status.SUBMITTED,
            )
            ModerationCase.objects.create(
                report=report,
                status=ModerationCase.Status.OPEN,
                priority=ModerationCase.Priority.MEDIUM,
            )
            messages.success(request, f"Observation '#{report.title}' posted for moderation review.")
            
            if request.headers.get("HX-Request"):
                return render(request, "public/partials/feed_report_card.html", {
                    "item": report,
                    "is_just_posted": True,
                })
            return redirect("public:landing")
            
    return redirect("public:landing")
