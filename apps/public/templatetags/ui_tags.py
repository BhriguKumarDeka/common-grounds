from django import template
from django.utils import timezone

register = template.Library()

DOMAIN_ARTWORK = {
    "environment-greenery": "illustrations/cleaning-planet-earth.svg",
    "public-infrastructure-lighting": "illustrations/woman-laying-bricks.svg",
    "education-skill-sharing": "illustrations/collaborating-on-architectural-plans.svg",
    "accessibility-safe-spaces": "illustrations/couple-jogging-in-park.svg",
    "community-health-hygiene": "illustrations/woman-harvesting-vegetables.svg",
}


@register.filter
def domain_hue(value):
    """Return a stable color hue for a category slug."""
    slug = str(value or "")
    palette = (18, 38, 70, 145, 175, 205, 235, 270, 305, 335)
    index = sum((position + 1) * ord(char) for position, char in enumerate(slug)) % len(palette)
    return palette[index]


@register.filter
def domain_artwork(value):
    """Return a local illustration fallback for civic domain artwork."""
    slug = getattr(value, "slug", value)
    return DOMAIN_ARTWORK.get(str(slug or ""), "illustrations/cleaning-planet-earth.svg")


@register.filter
def short_timesince(value):
    """Return ultra-compact relative time like '26m', '3h', '4d', '2w'."""
    if not value:
        return ""
    delta = timezone.now() - value
    seconds = max(0, int(delta.total_seconds()))
    if seconds < 60:
        return "now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h"
    days = hours // 24
    if days < 7:
        return f"{days}d"
    weeks = days // 7
    if weeks < 52:
        return f"{weeks}w"
    return f"{days // 365}y"
