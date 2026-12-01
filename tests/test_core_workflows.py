import pytest
from django.urls import reverse
from apps.reports.models import ProblemReport
from apps.challenges.models import Challenge
from apps.collaboration.models import Team, TeamMembership, TeamTask
from apps.moderation.models import ModerationCase, ModerationAction

@pytest.mark.django_db
class TestCommonGroundsLifecycle:

    def test_custom_user_creation_and_privacy(self, resident_user):
        assert resident_user.email == "citizen@example.com"
        assert resident_user.get_public_name() == "Citizen Tester"
        assert resident_user.check_password("testpassword123")
        assert hasattr(resident_user, "profile")

    def test_public_views(self, client, monkeypatch):
        landing_resp = client.get(reverse("public:landing"))
        assert landing_resp.status_code == 200

        # Platform community views require authentication
        feed_resp = client.get(reverse("public:feed"))
        assert feed_resp.status_code == 302
        assert reverse("accounts:login") in feed_resp.url

        explore_resp = client.get(reverse("challenges:explore"))
        assert explore_resp.status_code == 302
        assert reverse("accounts:login") in explore_resp.url

        # Verify map markers API
        markers_resp = client.get(reverse("public:api_map_markers"))
        assert markers_resp.status_code == 200
        assert "markers" in markers_resp.json()

        # Verify same-origin Art Institute image proxy (offline fallback SVG without network)
        def fail_urlopen(*args, **kwargs):
            raise OSError("network disabled in tests")

        monkeypatch.setattr("urllib.request.urlopen", fail_urlopen)
        proxy_resp = client.get(reverse("public:artic_image_proxy", kwargs={"image_id": "2d484387-2509-5e8e-2c43-22f9981972eb", "size": 200}))
        assert proxy_resp.status_code == 200
        assert proxy_resp["Content-Type"].startswith("image/")

    def test_problem_report_intake_and_moderation_queue(self, resident_user, sample_category, sample_locality):
        report = ProblemReport.objects.create(
            submitted_by=resident_user,
            category=sample_category,
            locality=sample_locality,
            title="Dark unlit corner near park entrance",
            description="No lighting for over 100 meters.",
            affected_group="Evening walkers",
            latitude=28.5535,
            longitude=77.1942,
            has_map_pin=True,
        )
        assert report.status == ProblemReport.Status.SUBMITTED
        assert report.public_reference is not None
        assert report.has_map_pin is True
        assert report.latitude == 28.5535

        # Endorse report
        report.endorsements.add(resident_user)
        assert report.endorsements.count() == 1

        # Verify moderation case created
        case = ModerationCase.objects.create(report=report)
        assert case.status == ModerationCase.Status.OPEN

    def test_challenge_and_team_collaboration(self, resident_user, moderator_user, sample_category, sample_locality):
        # Create published challenge
        challenge = Challenge.objects.create(
            title="Solar Walkway Lighting",
            category=sample_category,
            locality=sample_locality,
            steward=moderator_user,
            problem_statement="Unlit pedestrian path",
            background="Survey shows dusk hazards",
            desired_outcome="Reliable illumination",
            scope_in="Audit and fixture install",
            scope_out="Main grid trenching",
            stage=Challenge.Stage.OPEN_CONTRIBUTIONS
        )
        assert challenge.stage == Challenge.Stage.OPEN_CONTRIBUTIONS
        assert challenge.slug is not None

        # Create working team
        team = Team.objects.create(
            challenge=challenge,
            name="Lighting Survey Team",
            description="Conducting dusk surveys",
            lead=moderator_user,
            capacity=5
        )
        assert team.has_capacity() is True

        # Resident applies for membership
        membership = TeamMembership.objects.create(
            team=team,
            user=resident_user,
            role=TeamMembership.Role.MEMBER,
            status=TeamMembership.Status.REQUESTED
        )
        assert membership.status == TeamMembership.Status.REQUESTED

        # Lead accepts membership
        membership.status = TeamMembership.Status.ACCEPTED
        membership.save()
        assert team.active_members_count() == 1

        # Lead assigns task
        task = TeamTask.objects.create(
            team=team,
            title="Map lux levels along 100m bend",
            created_by=moderator_user,
            status=TeamTask.Status.OPEN
        )
        assert task.status == TeamTask.Status.OPEN

        # Update task status
        task.status = TeamTask.Status.IN_PROGRESS
        task.save()
        assert task.status == TeamTask.Status.IN_PROGRESS

    def test_quick_create_report_with_image_and_coordinates(self, client, resident_user, sample_category, sample_locality):
        from django.core.files.uploadedfile import SimpleUploadedFile
        import io
        from PIL import Image

        client.force_login(resident_user)

        # Generate a small in-memory test image
        img_io = io.BytesIO()
        test_img = Image.new("RGB", (100, 100), color=(30, 80, 50))
        test_img.save(img_io, format="JPEG")
        img_file = SimpleUploadedFile("test_report.jpg", img_io.getvalue(), content_type="image/jpeg")

        post_data = {
            "title": "Broken storm water drain cover",
            "description": "Pedestrians can trip during heavy rain hours.",
            "category_id": sample_category.id,
            "locality_id": sample_locality.id,
            "approximate_location": "Corner of Market Gate 3",
            "latitude": "28.5539",
            "longitude": "77.1950",
            "image": img_file,
        }

        response = client.post(reverse("reports:quick_create"), post_data, follow=True)
        assert response.status_code == 200

        created_report = ProblemReport.objects.filter(title="Broken storm water drain cover").first()
        assert created_report is not None
        assert created_report.has_map_pin is True
        assert float(created_report.latitude) == 28.5539
        assert float(created_report.longitude) == 77.1950
        assert bool(created_report.image) is True

        # Pending reports stay private until accepted by a moderator
        feed_resp_pending = client.get(reverse("public:feed") + f"?locality={sample_locality.id}")
        assert feed_resp_pending.status_code == 200
        assert "Broken storm water drain cover" not in feed_resp_pending.content.decode("utf-8")

        created_report.status = ProblemReport.Status.ACCEPTED
        created_report.save(update_fields=["status"])

        # After acceptance, the community feed displays this report card
        feed_resp = client.get(reverse("public:feed") + f"?locality={sample_locality.id}")
        assert feed_resp.status_code == 200
        assert "Broken storm water drain cover" in feed_resp.content.decode("utf-8")

    def test_challenges_explore_htmx_boost_safety(self, client, resident_user):
        client.force_login(resident_user)
        explore_url = reverse("challenges:explore")

        # 1. Standard request must return full page layout with rail navigation
        normal_resp = client.get(explore_url)
        assert normal_resp.status_code == 200
        assert "class=\"app-rail\"" in normal_resp.content.decode("utf-8")

        # 2. Boosted navbar request (HX-Request: true + HX-Boosted: true) must return FULL page
        boosted_resp = client.get(explore_url, HTTP_HX_REQUEST="true", HTTP_HX_BOOSTED="true")
        assert boosted_resp.status_code == 200
        assert "class=\"app-rail\"" in boosted_resp.content.decode("utf-8")

        # 3. Targeted partial request (HX-Request: true + HX-Target: challenge-grid-container)
        partial_resp = client.get(
            explore_url,
            HTTP_HX_REQUEST="true",
            HTTP_HX_TARGET="challenge-grid-container"
        )
        assert partial_resp.status_code == 200
        # Partial must NOT contain the full rail navigation
        assert "class=\"app-rail\"" not in partial_resp.content.decode("utf-8")

    def test_forum_discussion_and_threaded_comments(self, client, resident_user, moderator_user, sample_category, sample_locality):
        from apps.collaboration.models import DiscussionThread, Comment

        client.force_login(resident_user)

        # 1. Start a discussion thread
        thread_resp = client.post(reverse("collaboration:create_thread"), {
            "title": "Community solar battery sizing discussion",
            "description": "How many kWh should we size for 4 pathway bollards?",
            "comment": "Initial estimation suggests 1.2 kWh total storage."
        }, follow=True)
        assert thread_resp.status_code == 200

        thread = DiscussionThread.objects.filter(title="Community solar battery sizing discussion").first()
        assert thread is not None
        assert thread.created_by == resident_user
        assert thread.comments.count() == 1

        initial_comment = thread.comments.first()
        assert initial_comment.author == resident_user
        assert initial_comment.is_root() is True

        # 2. Moderator replies via HTMX
        client.force_login(moderator_user)
        reply_resp = client.post(
            reverse("collaboration:post_comment", kwargs={"thread_id": thread.id}),
            {"content": "1.2 kWh provides 3 days of autonomy with 20W LED fixtures.", "parent_id": initial_comment.id},
            HTTP_HX_REQUEST="true"
        )
        assert reply_resp.status_code == 200
        assert "1.2 kWh provides 3 days of autonomy" in reply_resp.content.decode("utf-8")

        assert thread.comments.count() == 2
        reply = Comment.objects.filter(parent=initial_comment).first()
        assert reply is not None
        assert reply.author == moderator_user

        # 3. Upvote comment via HTMX
        upvote_resp = client.post(
            reverse("collaboration:upvote_comment", kwargs={"comment_id": reply.id}),
            HTTP_HX_REQUEST="true"
        )
        assert upvote_resp.status_code == 200
        assert reply.upvotes_count() == 1

    def test_social_post_community_follow_and_escalation(self, client, resident_user, moderator_user, sample_category, sample_locality):
        from apps.social.models import Community, CommunityMembership, Post
        from apps.accounts.models import UserFollow, Notification

        client.force_login(resident_user)

        # 1. Create a Community and verify membership
        comm_resp = client.post(reverse("social:create_community"), {
            "name": "Clean Stream Collective",
            "description": "Residents and researchers monitoring urban stream quality.",
            "category_id": sample_category.id,
            "locality_id": sample_locality.id,
        }, follow=True)
        assert comm_resp.status_code == 200
        comm = Community.objects.filter(name="Clean Stream Collective").first()
        assert comm is not None
        assert CommunityMembership.objects.filter(community=comm, user=resident_user).exists()

        # 2. Create a general Observation Post
        post_resp = client.post(reverse("social:create_post"), {
            "post_type": Post.PostType.OBSERVATION,
            "title": "Blocked culvert near east gate",
            "content": "Silt and plastic debris blocking stormwater flow after rain.",
            "category_id": sample_category.id,
            "locality_id": sample_locality.id,
            "community_id": comm.id,
        }, follow=True)
        assert post_resp.status_code == 200
        post = Post.objects.filter(title="Blocked culvert near east gate").first()
        assert post is not None

        # 3. Moderator follows resident, likes post, comments, and escalates post to ProblemReport
        client.force_login(moderator_user)
        follow_resp = client.post(reverse("accounts:follow_toggle", kwargs={"user_id": resident_user.id}))
        assert follow_resp.status_code == 200
        assert UserFollow.objects.filter(follower=moderator_user, following=resident_user).exists()

        like_resp = client.post(reverse("social:toggle_post_like", kwargs={"ref": post.public_reference}))
        assert like_resp.status_code == 200
        assert post.likes.count() == 1

        comment_resp = client.post(
            reverse("social:add_post_comment", kwargs={"ref": post.public_reference}),
            {"content": "Let us escalate this for formal drainage triage."}
        )
        assert comment_resp.status_code == 200
        assert post.comments.count() == 1

        escalate_resp = client.post(
            reverse("social:escalate_post", kwargs={"ref": post.public_reference}),
            follow=True
        )
        assert escalate_resp.status_code == 200
        post.refresh_from_db()
        assert post.escalated_report is not None
        assert post.escalated_report.title == "Blocked culvert near east gate"
        assert Notification.objects.filter(recipient=resident_user).count() >= 3

        # 4. Verify discover people and notifications pages return 200
        assert client.get(reverse("accounts:discover_people")).status_code == 200
        assert client.get(reverse("accounts:notifications")).status_code == 200

    def test_signup_and_signin_validation(self, client, resident_user):
        from apps.accounts.models import User

        signup_url = reverse("accounts:signup")
        login_url = reverse("accounts:login")

        # 1. Signup rejects weak/short password, blank display name, and duplicate email (case-insensitive)
        weak_resp = client.post(signup_url, {
            "email": "CITIZEN@EXAMPLE.COM",
            "display_name": " ",
            "password": "123",
            "password_confirm": "456",
        })
        assert weak_resp.status_code == 200
        assert not User.objects.filter(email="citizen@example.com").exclude(id=resident_user.id).exists()
        body = weak_resp.content.decode("utf-8")
        assert "An account with this email already exists." in body
        assert "Display name must be at least 2 characters." in body

        # 1b. Signup rejects mismatched passwords when password passes strength checks
        mismatch_resp = client.post(signup_url, {
            "email": "newneighbor@example.com",
            "display_name": "New Neighbor",
            "password": "StrongCivicPass!99",
            "password_confirm": "DifferentPass!99",
        })
        assert mismatch_resp.status_code == 200
        assert "Passwords do not match." in mismatch_resp.content.decode("utf-8")

        # 2. Signup rejects common/numeric 8+ char password via AUTH_PASSWORD_VALIDATORS
        numeric_resp = client.post(signup_url, {
            "email": "newneighbor@example.com",
            "display_name": "New Neighbor",
            "password": "12345678",
            "password_confirm": "12345678",
        })
        assert numeric_resp.status_code == 200
        assert not User.objects.filter(email="newneighbor@example.com").exists()

        # 3. Valid signup normalizes email and logs user in
        ok_resp = client.post(signup_url, {
            "email": "  NewNeighbor@Example.com ",
            "display_name": "New Neighbor",
            "password": "StrongCivicPass!99",
            "password_confirm": "StrongCivicPass!99",
        })
        assert ok_resp.status_code == 302
        assert User.objects.filter(email="newneighbor@example.com").exists()
        client.logout()

        # 4. Sign in normalizes email and rejects wrong password
        bad_login = client.post(login_url, {
            "email": "NEWNEIGHBOR@EXAMPLE.COM",
            "password": "wrongpassword",
        })
        assert bad_login.status_code == 200
        assert "Invalid email or password." in bad_login.content.decode("utf-8")

        good_login = client.post(login_url, {
            "email": " NEWNEIGHBOR@EXAMPLE.COM ",
            "password": "StrongCivicPass!99",
        })
        assert good_login.status_code == 302
