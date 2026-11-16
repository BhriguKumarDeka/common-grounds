import json
from django.shortcuts import render
from django.http import JsonResponse
from django.db.models import Q
from apps.challenges.models import Challenge, ChallengeNeed
from apps.reports.models import ProblemReport
from apps.taxonomy.models import Category
from apps.geography.models import Locality
from apps.collaboration.models import Team

def landing(request):
    """
    Main 3-Column Community Hub inspired by Reddit/Twitter:
    Left: Civic Navigation, Locality selector, Category filters, Profile quick card
    Center: Quick problem composer with optional map pin, stream tabs, interactive feed cards
    Right: Live Neighbourhood Radar Map, Open Skills/Needs, Active Teams, Guidelines
    """
    # Locality selection
    selected_locality_id = request.GET.get("locality")
    localities = Locality.objects.filter(is_active=True)
    current_locality = None
    if selected_locality_id:
        current_locality = localities.filter(id=selected_locality_id).first()
    if not current_locality:
        current_locality = localities.first()

    # Stream filter & Category filter
    stream_type = request.GET.get("stream", "all")
    category_slug = request.GET.get("category", "")
    pinned_only = request.GET.get("pinned") == "1"
    query = request.GET.get("q", "").strip()

    # Base QuerySets
    reports_qs = ProblemReport.objects.exclude(status=ProblemReport.Status.DRAFT).select_related(
        "category", "locality", "submitted_by"
    ).prefetch_related("endorsements", "evidence")
    
    challenges_qs = Challenge.objects.filter(is_public=True).exclude(stage=Challenge.Stage.DRAFT).select_related(
        "category", "locality", "steward"
    ).prefetch_related("endorsements", "contribution_needs__required_skills", "teams")

    # Apply Locality filter
    if current_locality:
        reports_qs = reports_qs.filter(locality=current_locality)
        challenges_qs = challenges_qs.filter(locality=current_locality)

    # Apply Category filter
    if category_slug:
        reports_qs = reports_qs.filter(category__slug=category_slug)
        challenges_qs = challenges_qs.filter(category__slug=category_slug)

    # Apply Pinned Only filter
    if pinned_only:
        reports_qs = reports_qs.filter(has_map_pin=True, latitude__isnull=False)
        challenges_qs = challenges_qs.filter(has_map_pin=True, latitude__isnull=False)

    # Apply Search query
    if query:
        reports_qs = reports_qs.filter(Q(title__icontains=query) | Q(description__icontains=query))
        challenges_qs = challenges_qs.filter(Q(title__icontains=query) | Q(problem_statement__icontains=query))

    # Combine items into unified feed stream
    feed_items = []
    
    if stream_type in ["all", "reports"]:
        for r in reports_qs[:25]:
            feed_items.append({
                "type": "report",
                "id": str(r.public_reference),
                "obj": r,
                "timestamp": r.submitted_at,
            })

    if stream_type in ["all", "challenges", "outcomes"]:
        if stream_type == "outcomes":
            c_qs = challenges_qs.filter(stage=Challenge.Stage.OUTCOME_PUBLISHED)
        else:
            c_qs = challenges_qs
            
        for c in c_qs[:25]:
            feed_items.append({
                "type": "challenge",
                "id": str(c.slug),
                "obj": c,
                "timestamp": c.created_at,
            })

    # Sort reverse-chronologically
    feed_items.sort(key=lambda x: x["timestamp"], reverse=True)

    # Map markers for the Right Column Radar
    radar_markers = []
    marker_reports = ProblemReport.objects.filter(has_map_pin=True, latitude__isnull=False)
    marker_challenges = Challenge.objects.filter(has_map_pin=True, latitude__isnull=False, is_public=True)
    if current_locality:
        marker_reports = marker_reports.filter(locality=current_locality)
        marker_challenges = marker_challenges.filter(locality=current_locality)

    for r in marker_reports[:40]:
        radar_markers.append({
            "id": f"report-{r.public_reference}",
            "type": "report",
            "title": r.title,
            "category": r.category.name,
            "lat": float(r.latitude),
            "lng": float(r.longitude),
            "description": r.description[:110] + "..." if len(r.description) > 110 else r.description,
            "url": f"/reports/track/{r.public_reference}/",
        })

    for c in marker_challenges[:40]:
        radar_markers.append({
            "id": f"challenge-{c.slug}",
            "type": "challenge",
            "title": c.title,
            "category": c.category.name,
            "lat": float(c.latitude),
            "lng": float(c.longitude),
            "description": c.problem_statement[:110] + "..." if len(c.problem_statement) > 110 else c.problem_statement,
            "url": f"/challenges/{c.slug}/",
        })

    # Right Column Contextual Widgets
    categories = Category.objects.filter(is_active=True, parent__isnull=True)
    open_needs = ChallengeNeed.objects.filter(is_open=True, challenge__is_public=True).select_related("challenge")[:4]
    active_teams = Team.objects.filter(status__in=[Team.Status.FORMING, Team.Status.ACTIVE]).select_related("challenge", "lead")[:3]

    context = {
        "feed_items": feed_items,
        "categories": categories,
        "localities": localities,
        "current_locality": current_locality,
        "stream_type": stream_type,
        "selected_category": category_slug,
        "pinned_only": pinned_only,
        "query": query,
        "radar_markers_json": json.dumps(radar_markers),
        "open_needs": open_needs,
        "active_teams": active_teams,
    }

    # Partial HTMX update for stream tab switching & search
    if request.headers.get("HX-Request") and not request.GET.get("full_page"):
        return render(request, "public/partials/feed_stream.html", context)

    return render(request, "public/landing.html", context)

def api_map_markers(request):
    """JSON API for dynamic map markers in Leaflet"""
    locality_id = request.GET.get("locality")
    reports_qs = ProblemReport.objects.filter(has_map_pin=True, latitude__isnull=False)
    challenges_qs = Challenge.objects.filter(has_map_pin=True, latitude__isnull=False, is_public=True)

    if locality_id:
        reports_qs = reports_qs.filter(locality_id=locality_id)
        challenges_qs = challenges_qs.filter(locality_id=locality_id)

    markers = []
    for r in reports_qs[:50]:
        markers.append({
            "id": f"report-{r.public_reference}",
            "type": "report",
            "title": r.title,
            "category": r.category.name,
            "lat": float(r.latitude),
            "lng": float(r.longitude),
            "description": r.description[:110] + "..." if len(r.description) > 110 else r.description,
            "url": f"/reports/track/{r.public_reference}/",
        })

    for c in challenges_qs[:50]:
        markers.append({
            "id": f"challenge-{c.slug}",
            "type": "challenge",
            "title": c.title,
            "category": c.category.name,
            "lat": float(c.latitude),
            "lng": float(c.longitude),
            "description": c.problem_statement[:110] + "..." if len(c.problem_statement) > 110 else c.problem_statement,
            "url": f"/challenges/{c.slug}/",
        })

    return JsonResponse({"markers": markers})

def how_it_works(request):
    return render(request, "public/how_it_works.html")

def guidelines(request):
    return render(request, "public/guidelines.html")
