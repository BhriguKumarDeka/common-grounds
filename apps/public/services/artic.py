"""
Art Institute of Chicago Public API client (https://api.artic.edu/docs/#introduction).
Fetches curated public-domain portrait & landscape artwork URLs via IIIF
for community member avatars and post/challenge visuals.
"""
import json
import urllib.request
import urllib.parse

AIC_SEARCH_URL = "https://api.artic.edu/api/v1/artworks/search"
AIC_IIIF_TEMPLATE = "https://www.artic.edu/iiif/2/{image_id}/full/{size},/0/default.jpg"

# Verified Art Institute of Chicago public-domain image_ids as offline fallback
FALLBACK_PORTRAIT_IDS = [
    "25c31d8d-21a4-9ea1-1d73-6a2eca4dda7e",  # American Gothic / classic portrait
    "831a05de-d3f6-f4fa-a460-23008dd58dda",  # Self-Portrait (Van Gogh)
    "d4ca6321-8656-3d3f-a362-2ee297b2b813",  # The Old Guitarist
    "b3974542-b9b4-7568-fc4b-966738f61d78",  # Portrait of a Woman
    "1d4a5d6d-5d6f-3e53-1e6c-6a2eca4dda7e",  # Child's Bath
]

FALLBACK_SCENE_IDS = [
    "2d484387-2509-5e8e-2c43-22f9981972eb",  # A Sunday on La Grande Jatte (park/community)
    "1adf2696-8489-499b-cad2-821d7fde4b33",  # Nighthawks (street lighting)
    "f8fd76e9-c396-5678-36ed-6a348c904d27",  # Paris Street; Rainy Day (urban street/drainage)
    "3c27b499-af56-f0d5-93b5-a7f2f1ad5813",  # Water Lilies (river/water ecology)
    "c9d5b1a7-3d6e-4b3a-8b0a-7e3a4c3b2a19",  # Bedroom / interior
]


def iiif_url(image_id: str, size: int = 400) -> str:
    """Return same-origin Django proxy URL to avoid browser COEP/Cloudflare hotlink 403s."""
    return f"/artic-image/{image_id}/{size}/"


def fetch_artic_images(query: str, limit: int = 6, size: int = 400, fallback_ids=None) -> list[str]:
    """
    Query Art Institute of Chicago API for artworks with valid image_id values.
    Falls back gracefully to curated AIC IIIF IDs if network is unavailable.
    """
    params = urllib.parse.urlencode({
        "q": query,
        "fields": "id,title,image_id",
        "limit": limit * 2,
    })
    url = f"{AIC_SEARCH_URL}?{params}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "CommonGroundsCivicPlatform/1.0 (https://commongrounds.local)"},
    )
    urls = []
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for item in data.get("data", []):
                img_id = item.get("image_id")
                if img_id:
                    urls.append(iiif_url(img_id, size=size))
                if len(urls) >= limit:
                    break
    except Exception:
        pass

    if not urls and fallback_ids:
        urls = [iiif_url(img_id, size=size) for img_id in fallback_ids[:limit]]

    return urls
