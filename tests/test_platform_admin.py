import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.models import User
from apps.geography.models import Locality
from apps.moderation.models import AuditEvent
from apps.taxonomy.models import Category


@pytest.mark.django_db
class TestSuperAdminPlatformGovernance:

    def test_bootstrap_superadmin_command(self, monkeypatch):
        # --if-env safely no-ops when env vars are missing
        monkeypatch.delenv("SUPERADMIN_EMAIL", raising=False)
        monkeypatch.delenv("SUPERADMIN_PASSWORD", raising=False)
        call_command("bootstrap_superadmin", "--if-env")
        assert not User.objects.filter(is_superuser=True).exists()

        # Creates a SuperAdmin idempotently
        call_command(
            "bootstrap_superadmin",
            "--email", "RootAdmin@Example.com",
            "--password", "RootCivicPass!99",
            "--name", "Root Steward",
        )
        admin = User.objects.get(email="rootadmin@example.com")
        assert admin.is_superuser is True
        assert admin.is_staff is True
        assert admin.is_moderator is True
        assert admin.is_platform_moderator is True
        assert admin.check_password("RootCivicPass!99")

        # Re-running updates password cleanly without duplicating user
        call_command(
            "bootstrap_superadmin",
            "--email", "rootadmin@example.com",
            "--password", "UpdatedCivicPass!99",
        )
        assert User.objects.filter(email="rootadmin@example.com").count() == 1
        admin.refresh_from_db()
        assert admin.check_password("UpdatedCivicPass!99")

    def test_platform_admin_access_control(self, client, resident_user, moderator_user):
        url = reverse("moderation:platform_admin")

        # Anonymous redirects to login
        anon_resp = client.get(url)
        assert anon_resp.status_code == 302
        assert reverse("accounts:login") in anon_resp.url

        # Resident gets 403
        client.force_login(resident_user)
        assert client.get(url).status_code == 403
        assert client.post(
            reverse("moderation:platform_admin_user_action", kwargs={"user_id": resident_user.id}),
            {"action": "toggle_moderator"},
        ).status_code == 403

        # Regular moderator (non-superuser) also gets 403
        client.force_login(moderator_user)
        assert client.get(url).status_code == 403

        # SuperAdmin gets 200 and sees Platform Admin console
        superadmin = User.objects.create_superuser(
            email="super@example.com",
            password="SuperCivicPass!99",
            display_name="Platform SuperAdmin",
        )
        client.force_login(superadmin)
        ok_resp = client.get(url)
        assert ok_resp.status_code == 200
        assert "Platform Management Dashboard" in ok_resp.content.decode("utf-8")

        # SuperAdmin can also navigate moderation queue & community hub seamlessly
        assert client.get(reverse("moderation:queue")).status_code == 200
        assert client.get(reverse("public:feed")).status_code == 200

    def test_superadmin_user_and_infrastructure_actions(self, client, resident_user, sample_category, sample_locality):
        superadmin = User.objects.create_superuser(
            email="super2@example.com",
            password="SuperCivicPass!99",
            display_name="Platform Admin",
        )
        client.force_login(superadmin)

        # Grant moderator rights to resident
        resp = client.post(
            reverse("moderation:platform_admin_user_action", kwargs={"user_id": resident_user.id}),
            {"action": "toggle_moderator"},
            follow=True,
        )
        assert resp.status_code == 200
        resident_user.refresh_from_db()
        assert resident_user.is_moderator is True
        assert resident_user.is_staff is True
        assert AuditEvent.objects.filter(action="platform_admin.user.role_updated").exists()

        # Suspend and reactivate resident
        client.post(
            reverse("moderation:platform_admin_user_action", kwargs={"user_id": resident_user.id}),
            {"action": "toggle_active"},
        )
        resident_user.refresh_from_db()
        assert resident_user.is_active is False

        client.post(
            reverse("moderation:platform_admin_user_action", kwargs={"user_id": resident_user.id}),
            {"action": "toggle_active"},
        )
        resident_user.refresh_from_db()
        assert resident_user.is_active is True

        # Create and toggle Category
        infra_url = reverse("moderation:platform_admin_taxonomy_action")
        cat_resp = client.post(
            infra_url,
            {"kind": "create_category", "name": "Urban Mobility", "description": "Cycling and transit paths"},
            follow=True,
        )
        assert cat_resp.status_code == 200
        new_cat = Category.objects.get(name="Urban Mobility")
        assert new_cat.is_active is True

        client.post(infra_url, {"kind": "toggle_category", "category_id": new_cat.id})
        new_cat.refresh_from_db()
        assert new_cat.is_active is False

        # Create and toggle Locality
        loc_resp = client.post(
            infra_url,
            {
                "kind": "create_locality",
                "name": "Green Park Extension",
                "locality_type": Locality.LocalityType.NEIGHBOURHOOD,
                "parent_id": sample_locality.id,
            },
            follow=True,
        )
        assert loc_resp.status_code == 200
        new_loc = Locality.objects.get(name="Green Park Extension")
        assert new_loc.parent == sample_locality
        assert new_loc.is_active is True

        client.post(infra_url, {"kind": "toggle_locality", "locality_id": new_loc.id})
        new_loc.refresh_from_db()
        assert new_loc.is_active is False

        # Delete unused Category & Locality
        client.post(infra_url, {"kind": "delete_category", "category_id": new_cat.id})
        assert not Category.objects.filter(id=new_cat.id).exists()
        client.post(infra_url, {"kind": "delete_locality", "locality_id": new_loc.id})
        assert not Locality.objects.filter(id=new_loc.id).exists()

    def test_superadmin_create_delete_users_and_content_tables(self, client, resident_user, sample_category, sample_locality):
        from apps.challenges.models import Challenge
        from apps.collaboration.models import Team
        from apps.reports.models import ProblemReport
        from apps.social.models import Community, Post

        superadmin = User.objects.create_superuser(
            email="super3@example.com",
            password="SuperCivicPass!99",
            display_name="Root Admin",
        )
        client.force_login(superadmin)

        # 1. Create a new Moderator via dashboard
        create_url = reverse("moderation:platform_admin_create_user")
        create_resp = client.post(
            create_url,
            {
                "email": "createdmod@example.com",
                "display_name": "Created Mod",
                "password": "StrongModPass!99",
                "role": "moderator",
                "locality_id": sample_locality.id,
            },
            follow=True,
        )
        assert create_resp.status_code == 200
        created_mod = User.objects.get(email="createdmod@example.com")
        assert created_mod.is_moderator is True
        assert created_mod.is_staff is True
        assert created_mod.is_superuser is False
        assert created_mod.profile.locality == sample_locality

        # Reject duplicate email & weak password
        client.post(create_url, {
            "email": "createdmod@example.com",
            "display_name": "Dup User",
            "password": "StrongModPass!99",
            "role": "member",
        })
        assert User.objects.filter(email="createdmod@example.com").count() == 1

        # 2. Cannot create or promote another user to SuperAdmin via dashboard
        client.post(create_url, {
            "email": "rogueadmin@example.com",
            "display_name": "Rogue Admin",
            "password": "StrongModPass!99",
            "role": "superadmin",
        })
        assert not User.objects.filter(email="rogueadmin@example.com").exists()

        client.post(
            reverse("moderation:platform_admin_user_action", kwargs={"user_id": created_mod.id}),
            {"action": "toggle_superadmin"},
        )
        created_mod.refresh_from_db()
        assert created_mod.is_superuser is False

        # Cannot delete or modify another SuperAdmin via dashboard
        other_superadmin = User.objects.create_superuser(
            email="otherroot@example.com",
            password="SuperCivicPass!99",
            display_name="Other Root",
        )
        client.post(
            reverse("moderation:platform_admin_user_action", kwargs={"user_id": other_superadmin.id}),
            {"action": "delete_user"},
        )
        assert User.objects.filter(id=other_superadmin.id).exists()

        # Cannot delete self
        client.post(
            reverse("moderation:platform_admin_user_action", kwargs={"user_id": superadmin.id}),
            {"action": "delete_user"},
        )
        assert User.objects.filter(id=superadmin.id).exists()

        # Delete another user
        temp_user = User.objects.create_user(email="deleteme@example.com", password="StrongPass!99", display_name="Delete Me")
        client.post(
            reverse("moderation:platform_admin_user_action", kwargs={"user_id": temp_user.id}),
            {"action": "delete_user"},
        )
        assert not User.objects.filter(email="deleteme@example.com").exists()
        assert AuditEvent.objects.filter(action="platform_admin.user.deleted").exists()

        # 3. Manage site content tables (reports, challenges, communities, posts, teams)
        report = ProblemReport.objects.create(
            submitted_by=resident_user,
            category=sample_category,
            locality=sample_locality,
            title="Test Admin Report",
            description="Report description for table deletion.",
            affected_group="Residents",
        )
        challenge = Challenge.objects.create(
            title="Test Admin Challenge",
            category=sample_category,
            locality=sample_locality,
            steward=superadmin,
            problem_statement="Problem",
            background="Bg",
            desired_outcome="Outcome",
            scope_in="In",
            scope_out="Out",
        )
        team = Team.objects.create(challenge=challenge, name="Admin Managed Team", description="Team", lead=superadmin)
        comm = Community.objects.create(name="Admin Managed Group", category=sample_category, locality=sample_locality, created_by=superadmin)
        post = Post.objects.create(author=resident_user, content="Admin table post", category=sample_category, locality=sample_locality, community=comm)

        content_url = reverse("moderation:platform_admin_content_action")
        client.post(content_url, {"kind": "toggle_community_active", "community_id": comm.id})
        comm.refresh_from_db()
        assert comm.is_active is False

        client.post(content_url, {"kind": "delete_post", "post_id": post.id})
        assert not Post.objects.filter(id=post.id).exists()

        client.post(content_url, {"kind": "delete_team", "team_id": team.id})
        assert not Team.objects.filter(id=team.id).exists()

        client.post(content_url, {"kind": "toggle_challenge_public", "challenge_id": challenge.id})
        challenge.refresh_from_db()
        assert challenge.is_public is False

        client.post(content_url, {"kind": "delete_challenge", "challenge_id": challenge.id})
        assert not Challenge.objects.filter(id=challenge.id).exists()

        client.post(content_url, {"kind": "delete_report", "report_id": report.id})
        assert not ProblemReport.objects.filter(id=report.id).exists()
