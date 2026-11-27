from urllib.parse import urlencode
import secrets
import uuid


# Pin the active HTTP API major version for predictable, stable avatar URLs.
DICEBEAR_VERSION = "11.x"

# All selected styles are listed as CC0 in DiceBear's official style catalog.
AVATAR_STYLE_CHOICES = (
    ("lorelei", "Lorelei - illustrated portraits"),
    ("notionists", "Notionists - sketch characters"),
    ("open-peeps", "Open Peeps - expressive people"),
    ("pixel-art", "Pixel Art - retro portraits"),
    ("thumbs", "Thumbs - playful characters"),
    ("marbles", "Marbles - abstract patterns"),
    ("shapes", "Shapes - geometric"),
    ("identicon", "Identicon - simple symbols"),
)

AVATAR_STYLES = frozenset(value for value, _label in AVATAR_STYLE_CHOICES)


def randomized_avatar():
    """Return a diverse style and seed pair for a generated profile avatar."""
    return secrets.choice(tuple(AVATAR_STYLES)), uuid.uuid4()


def dicebear_avatar_url(style, seed):
    safe_style = style if style in AVATAR_STYLES else "lorelei"
    query = urlencode({"seed": str(seed)})
    return f"https://api.dicebear.com/{DICEBEAR_VERSION}/{safe_style}/svg?{query}"
