import json
import os
import re
import urllib.request
from django.conf import settings
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, redirect
from django.db.models import Q
from apps.challenges.models import Challenge, ChallengeNeed
from apps.reports.models import ProblemReport
from apps.taxonomy.models import Category
from apps.geography.models import Locality
from apps.collaboration.models import Team
from apps.social.models import Post, Community
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required

User = get_user_model()

def landing_view(request):
    """
    Public Landing Page for unauthenticated visitors.
    If already signed in, automatically forwards to the interactive community hub.
    """
    if request.user.is_authenticated:
        return redirect("public:feed")

    # Platform statistics
    stats = {
        "total_reports": ProblemReport.objects.exclude(status=ProblemReport.Status.DRAFT).count(),
        "total_challenges": Challenge.objects.filter(is_public=True).count(),
        "total_teams": Team.objects.filter(status__in=[Team.Status.FORMING, Team.Status.ACTIVE]).count(),
        "total_localities": Locality.objects.filter(is_active=True).count(),
    }

    # Featured challenges
    featured_challenges = Challenge.objects.filter(is_public=True).exclude(
        stage=Challenge.Stage.DRAFT
    ).select_related("category", "locality", "steward").prefetch_related("teams")[:3]

    # Map markers for radar preview (Delhi NCR baseline)
    radar_markers = []
    marker_reports = ProblemReport.objects.filter(
        status__in=[ProblemReport.Status.ACCEPTED, ProblemReport.Status.LINKED],
        has_map_pin=True, latitude__isnull=False
    )
    marker_challenges = Challenge.objects.filter(
        has_map_pin=True, latitude__isnull=False, is_public=True
    ).exclude(stage=Challenge.Stage.DRAFT)

    for r in marker_reports[:25]:
        radar_markers.append({
            "id": f"report-{r.public_reference}",
            "type": "report",
            "title": r.title,
            "category": r.category.name,
            "lat": float(r.latitude),
            "lng": float(r.longitude),
            "description": r.description[:110] + "..." if len(r.description) > 110 else r.description,
            "url": f"/feed/?locality={r.locality_id}",
        })

    for c in marker_challenges[:25]:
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

    active_stewards = User.objects.filter(is_active=True).select_related("profile").order_by("id")[:4]

    context = {
        "stats": stats,
        "featured_challenges": featured_challenges,
        "radar_markers_json": json.dumps(radar_markers),
        "active_stewards": active_stewards,
    }
    return render(request, "public/landing.html", context)

@login_required
def hub_view(request):
    """
    3-Column Interactive Community Hub & Feed:
    Left: Civic Navigation, Locality selector, Category filters, Profile quick card
    Center: Quick problem composer with map pin, stream tabs, interactive feed cards
    Right: Live Neighbourhood Radar Map, Open Skills/Needs, Active Teams, Stewards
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
    reports_qs = ProblemReport.objects.exclude(status__in=[
        ProblemReport.Status.DRAFT, ProblemReport.Status.DECLINED
    ]).select_related(
        "category", "locality", "submitted_by"
    ).prefetch_related("endorsements", "evidence", "discussions__comments")
    
    challenges_qs = Challenge.objects.filter(is_public=True).exclude(stage=Challenge.Stage.DRAFT).select_related(
        "category", "locality", "steward"
    ).prefetch_related("endorsements", "contribution_needs__required_skills", "teams", "discussions__comments")

    # Apply Locality filter (including descendant localities so parent regions show child neighborhoods)
    if current_locality:
        loc_ids = [current_locality.id]
        frontier = [current_locality.id]
        while frontier:
            children_ids = list(Locality.objects.filter(parent_id__in=frontier, is_active=True).values_list("id", flat=True))
            if not children_ids:
                break
            loc_ids.extend(children_ids)
            frontier = children_ids
        reports_qs = reports_qs.filter(locality_id__in=loc_ids)
        challenges_qs = challenges_qs.filter(locality_id__in=loc_ids)
    else:
        loc_ids = None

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
    
    if stream_type == "review":
        reports_qs = reports_qs.filter(status__in=[
            ProblemReport.Status.SUBMITTED, ProblemReport.Status.UNDER_REVIEW,
            ProblemReport.Status.NEEDS_INFO,
        ])
        for r in reports_qs[:25]:
            feed_items.append({"type": "report", "id": str(r.public_reference), "obj": r, "timestamp": r.submitted_at})

    if stream_type in ["all", "reports"]:
        reports_qs = reports_qs.filter(status__in=[
            ProblemReport.Status.SUBMITTED,
            ProblemReport.Status.UNDER_REVIEW,
            ProblemReport.Status.ACCEPTED,
            ProblemReport.Status.LINKED,
        ])
        for r in reports_qs[:25]:
            feed_items.append({
                "type": "report",
                "id": str(r.public_reference),
                "obj": r,
                "timestamp": r.submitted_at,
            })

    if stream_type in ["all", "posts"]:
        posts_qs = Post.objects.select_related(
            "author", "category", "locality", "community", "escalated_report"
        ).prefetch_related("likes", "comments__author")
        if loc_ids:
            posts_qs = posts_qs.filter(Q(locality_id__in=loc_ids) | Q(locality__isnull=True))
        if category_slug:
            posts_qs = posts_qs.filter(category__slug=category_slug)
        if pinned_only:
            posts_qs = posts_qs.filter(has_map_pin=True, latitude__isnull=False)
        if query:
            posts_qs = posts_qs.filter(Q(title__icontains=query) | Q(content__icontains=query))

        for p in posts_qs[:25]:
            feed_items.append({
                "type": "post",
                "id": str(p.public_reference),
                "obj": p,
                "timestamp": p.created_at,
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
    marker_reports = ProblemReport.objects.filter(
        status__in=[ProblemReport.Status.ACCEPTED, ProblemReport.Status.LINKED],
        has_map_pin=True, latitude__isnull=False
    )
    marker_challenges = Challenge.objects.filter(
        has_map_pin=True, latitude__isnull=False, is_public=True
    ).exclude(stage=Challenge.Stage.DRAFT)
    if loc_ids:
        marker_reports = marker_reports.filter(locality_id__in=loc_ids)
        marker_challenges = marker_challenges.filter(locality_id__in=loc_ids)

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

    categories = Category.objects.filter(is_active=True, parent__isnull=True)
    open_needs = ChallengeNeed.objects.filter(is_open=True, challenge__is_public=True).select_related("challenge")[:4]
    active_teams = Team.objects.filter(status__in=[Team.Status.FORMING, Team.Status.ACTIVE]).select_related("challenge", "lead")[:3]
    active_stewards = User.objects.filter(is_active=True).select_related("profile").order_by("id")[:4]
    featured_communities = Community.objects.filter(is_active=True).select_related("category", "locality")[:4]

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
        "active_stewards": active_stewards,
        "featured_communities": featured_communities,
        "post_types": Post.PostType.choices,
    }

    # Partial HTMX update ONLY when explicitly targeting the stream container (#feed-stream)
    if (
        request.headers.get("HX-Request")
        and request.headers.get("HX-Target") == "feed-stream"
        and not request.headers.get("HX-Boosted")
        and not request.GET.get("full_page")
    ):
        return render(request, "public/partials/feed_stream.html", context)

    return render(request, "public/hub.html", context)

def api_map_markers(request):
    """JSON API for dynamic map markers in Leaflet"""
    locality_id = request.GET.get("locality")
    reports_qs = ProblemReport.objects.filter(
        status__in=[ProblemReport.Status.ACCEPTED, ProblemReport.Status.LINKED],
        has_map_pin=True, latitude__isnull=False
    )
    challenges_qs = Challenge.objects.filter(
        has_map_pin=True, latitude__isnull=False, is_public=True
    ).exclude(stage=Challenge.Stage.DRAFT)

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


def artic_image_proxy(request, image_id, size):
    """
    Same-origin proxy + disk cache for Art Institute of Chicago IIIF images.
    Avoids browser COEP/CORP and Cloudflare cross-origin hotlink 403 blocks.
    """
    if not re.match(r"^[a-zA-Z0-9\-]{8,64}$", image_id):
        return HttpResponse(status=400)

    safe_size = max(100, min(int(size), 1200))
    cache_dir = os.path.join(settings.MEDIA_ROOT, "artic_cache")
    os.makedirs(cache_dir, exist_ok=True)
    cache_path = os.path.join(cache_dir, f"{image_id}_{safe_size}.jpg")

    if os.path.exists(cache_path) and os.path.getsize(cache_path) > 0:
        with open(cache_path, "rb") as f:
            resp = HttpResponse(f.read(), content_type="image/jpeg")
            resp["Cache-Control"] = "public, max-age=604800"
            return resp

    remote_url = f"https://www.artic.edu/iiif/2/{image_id}/full/{safe_size},/0/default.jpg"
    req = urllib.request.Request(
        remote_url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; CommonGroundsCivicPlatform/1.0)",
            "Accept": "image/jpeg,image/webp,image/*,*/*;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as remote_resp:
            img_bytes = remote_resp.read()
            if img_bytes:
                with open(cache_path, "wb") as f:
                    f.write(img_bytes)
                resp = HttpResponse(img_bytes, content_type=remote_resp.headers.get("Content-Type", "image/jpeg"))
                resp["Cache-Control"] = "public, max-age=604800"
                return resp
    except Exception:
        pass

    # Deterministic warm botanical/editorial SVG fallback if upstream is unreachable
    hue = sum(ord(c) for c in image_id) % 360
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="hsl({hue},45%,32%)"/>'
        f'<stop offset="100%" stop-color="hsl({(hue+38)%360},55%,18%)"/>'
        f'</linearGradient></defs>'
        f'<rect width="200" height="200" fill="url(#g)"/>'
        f'<circle cx="140" cy="60" r="36" fill="rgba(255,255,255,0.12)"/>'
        f'<path d="M0 150 Q60 110 120 140 T200 130 L200 200 L0 200 Z" fill="rgba(255,255,255,0.08)"/>'
        f'</svg>'
    )
    resp = HttpResponse(svg, content_type="image/svg+xml")
    resp["Cache-Control"] = "public, max-age=3600"
    return resp


def avatar_image_proxy(request, gender, idx):
    """
    Same-origin proxy + disk cache for randomuser.me profile portraits.
    """
    if gender not in ("men", "women") or not (0 <= int(idx) <= 99):
        return HttpResponse(status=400)

    cache_dir = os.path.join(settings.MEDIA_ROOT, "avatar_cache")
    os.makedirs(cache_dir, exist_ok=True)
    cache_path = os.path.join(cache_dir, f"{gender}_{idx}.jpg")

    if os.path.exists(cache_path) and os.path.getsize(cache_path) > 0:
        with open(cache_path, "rb") as f:
            resp = HttpResponse(f.read(), content_type="image/jpeg")
            resp["Cache-Control"] = "public, max-age=604800"
            return resp

    remote_url = f"https://randomuser.me/api/portraits/{gender}/{idx}.jpg"
    req = urllib.request.Request(
        remote_url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; CommonGroundsCivicPlatform/1.0)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as remote_resp:
            img_bytes = remote_resp.read()
            if img_bytes:
                with open(cache_path, "wb") as f:
                    f.write(img_bytes)
                resp = HttpResponse(img_bytes, content_type="image/jpeg")
                resp["Cache-Control"] = "public, max-age=604800"
                return resp
    except Exception:
        pass

    # Warm gradient avatar SVG fallback if offline
    hue = (int(idx) * 37 + (15 if gender == "women" else 195)) % 360
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        f'<defs><linearGradient id="ag" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="hsl({hue},72%,62%)"/>'
        f'<stop offset="100%" stop-color="hsl({(hue+40)%360},68%,42%)"/>'
        f'</linearGradient></defs>'
        f'<rect width="100" height="100" fill="url(#ag)"/>'
        f'<circle cx="50" cy="38" r="18" fill="rgba(255,255,255,0.85)"/>'
        f'<path d="M20 92 C20 68, 80 68, 80 92 Z" fill="rgba(255,255,255,0.85)"/>'
        f'</svg>'
    )
    resp = HttpResponse(svg, content_type="image/svg+xml")
    resp["Cache-Control"] = "public, max-age=3600"
    return resp



def how_it_works(request):
    return render(request, "public/how_it_works.html")

def guidelines(request):
    return render(request, "public/guidelines.html")
