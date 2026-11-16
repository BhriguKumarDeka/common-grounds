from django.shortcuts import render
from apps.challenges.models import Challenge
from apps.reports.models import ProblemReport
from apps.taxonomy.models import Category

def landing(request):
    featured_challenges = Challenge.objects.filter(is_public=True).exclude(stage=Challenge.Stage.DRAFT)[:4]
    categories = Category.objects.filter(is_active=True, parent__isnull=True)[:8]
    
    # Impact counters
    total_challenges = Challenge.objects.exclude(stage=Challenge.Stage.DRAFT).count()
    total_reports = ProblemReport.objects.exclude(status=ProblemReport.Status.DRAFT).count()
    outcomes_count = Challenge.objects.filter(stage=Challenge.Stage.OUTCOME_PUBLISHED).count()

    context = {
        "featured_challenges": featured_challenges,
        "categories": categories,
        "total_challenges": total_challenges,
        "total_reports": total_reports,
        "outcomes_count": outcomes_count,
    }
    return render(request, "public/landing.html", context)

def how_it_works(request):
    return render(request, "public/how_it_works.html")

def guidelines(request):
    return render(request, "public/guidelines.html")
