import json
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.taxonomy.models import Category


UNSPLASH_SEARCH_URL = "https://api.unsplash.com/search/photos"
QUERY_BY_SLUG = {
    "environment-greenery": "urban community garden green space abstract",
    "public-infrastructure-lighting": "city street public infrastructure abstract",
    "education-skill-sharing": "community learning workshop abstract",
    "accessibility-safe-spaces": "accessible public space urban design abstract",
    "community-health-hygiene": "community wellbeing public space abstract",
}
UTM = {"utm_source": "common_grounds", "utm_medium": "referral"}


def add_unsplash_referral(url):
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.update(UTM)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def api_get(url, access_key):
    request = Request(url, headers={
        "Authorization": f"Client-ID {access_key}",
        "Accept-Version": "v1",
        "User-Agent": "CommonGrounds/1.0 (community domain artwork)",
    })
    with urlopen(request, timeout=12) as response:
        return json.loads(response.read().decode("utf-8"))


class Command(BaseCommand):
    help = "Select and cache one attributed, hotlinked Unsplash background per civic domain."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Refresh backgrounds even if already set.")

    def handle(self, *args, **options):
        access_key = getattr(settings, "UNSPLASH_ACCESS_KEY", "")
        if not access_key:
            raise CommandError("UNSPLASH_ACCESS_KEY is missing. Set the API Access Key in .env; the Secret Key is not used for public photo search.")

        updated = 0
        skipped = 0
        cutoff = timezone.now() - timedelta(days=30)
        for category in Category.objects.filter(is_active=True).order_by("order", "name"):
            if not options["force"] and category.cover_image_url and category.cover_updated_at and category.cover_updated_at > cutoff:
                skipped += 1
                continue

            query = QUERY_BY_SLUG.get(category.slug, f"{category.name} civic community abstract")
            try:
                response = api_get(f"{UNSPLASH_SEARCH_URL}?{urlencode({'query': query, 'per_page': 1, 'orientation': 'landscape', 'content_filter': 'high'})}", access_key)
                photo = response["results"][0]
                image_url = photo["urls"]["regular"]
                photo_url = add_unsplash_referral(photo["links"]["html"])
                photographer_url = add_unsplash_referral(photo["user"]["links"]["html"])

                # Unsplash requires this endpoint when a photo is selected as a page/header background.
                api_get(photo["links"]["download_location"], access_key)

                category.cover_image_url = image_url
                category.cover_photo_url = photo_url
                category.cover_photographer_name = photo["user"]["name"][:120]
                category.cover_photographer_url = photographer_url
                category.cover_updated_at = timezone.now()
                category.save(update_fields=(
                    "cover_image_url", "cover_photo_url", "cover_photographer_name",
                    "cover_photographer_url", "cover_updated_at",
                ))
                updated += 1
                self.stdout.write(self.style.SUCCESS(f"Updated artwork for {category.name}"))
            except (KeyError, IndexError, HTTPError, URLError, TimeoutError, ValueError) as error:
                self.stderr.write(self.style.WARNING(f"Could not update {category.name}: {error}"))

        self.stdout.write(f"Domain artwork complete: {updated} updated, {skipped} already fresh.")
