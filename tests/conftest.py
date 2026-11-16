import pytest
from apps.accounts.models import User
from apps.geography.models import Locality
from apps.taxonomy.models import Category

@pytest.fixture
def sample_locality(db):
    return Locality.objects.create(
        name="Hauz Khas",
        locality_type=Locality.LocalityType.NEIGHBOURHOOD
    )

@pytest.fixture
def sample_category(db):
    return Category.objects.create(
        name="Environment",
        slug="environment"
    )

@pytest.fixture
def resident_user(db):
    user = User.objects.create_user(
        email="citizen@example.com",
        password="testpassword123",
        display_name="Citizen Tester"
    )
    return user

@pytest.fixture
def moderator_user(db):
    user = User.objects.create_user(
        email="mod@example.com",
        password="testpassword123",
        display_name="Mod Tester",
        is_moderator=True,
        is_staff=True
    )
    return user
