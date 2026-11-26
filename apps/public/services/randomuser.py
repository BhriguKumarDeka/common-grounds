"""
RandomUser.me API client (https://randomuser.me/api/).
Fetches realistic human profile portraits for community members and caches
them via a same-origin proxy / local media directory to avoid COEP blocks.
"""
import json
import os
import urllib.request
from django.conf import settings

RANDOMUSER_API_URL = "https://randomuser.me/api/?results={count}&inc=name,picture"

FALLBACK_PORTRAITS = [
    ("women", 44),
    ("men", 32),
    ("women", 68),
    ("men", 75),
    ("women", 21),
    ("men", 54),
]


def fetch_randomuser_avatars(count: int = 5) -> list[str]:
    """
    Fetch portrait URLs from randomuser.me API and return same-origin
    `/avatar-image/<gender>/<idx>/` URLs so browsers never hit cross-origin blocks.
    """
    urls = []
    try:
        req = urllib.request.Request(
            RANDOMUSER_API_URL.format(count=count),
            headers={"User-Agent": "CommonGroundsCivicPlatform/1.0"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for item in data.get("results", []):
                pic = item.get("picture", {}).get("large", "")
                # Extract e.g. https://randomuser.me/api/portraits/women/44.jpg
                parts = pic.rstrip("/").split("/")
                if len(parts) >= 2 and parts[-2] in ("men", "women"):
                    idx = parts[-1].split(".")[0]
                    if idx.isdigit():
                        urls.append(f"/avatar-image/{parts[-2]}/{idx}/")
    except Exception:
        pass

    if len(urls) < count:
        for gender, idx in FALLBACK_PORTRAITS:
            candidate = f"/avatar-image/{gender}/{idx}/"
            if candidate not in urls:
                urls.append(candidate)
            if len(urls) >= count:
                break

    return urls[:count]
