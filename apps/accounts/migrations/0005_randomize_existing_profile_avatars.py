import random
import uuid

from django.db import migrations, models


AVATAR_STYLES = (
    "lorelei",
    "notionists",
    "open-peeps",
    "pixel-art",
    "thumbs",
    "marbles",
    "shapes",
    "identicon",
)


def randomize_generated_avatars(apps, schema_editor):
    Profile = apps.get_model("accounts", "Profile")
    chooser = random.SystemRandom()
    for profile in Profile.objects.filter(
        models.Q(profile_image="") | models.Q(profile_image__isnull=True)
    ):
        profile.avatar_style = chooser.choice(AVATAR_STYLES)
        profile.avatar_seed = uuid.uuid4()
        profile.save(update_fields=("avatar_style", "avatar_seed"))


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_remove_profile_avatar_url_profile_avatar_seed_and_more"),
    ]

    operations = [
        migrations.RunPython(randomize_generated_avatars, migrations.RunPython.noop),
    ]
