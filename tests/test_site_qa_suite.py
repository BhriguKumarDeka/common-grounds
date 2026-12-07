"""Comprehensive site-wide QA suite aligned with docs/TEST_STRATEGY.md & docs/QA_MASTER_CHECKLIST.md."""
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import Client
from django.urls import reverse

from apps.accounts.models import Notification, User, UserFollow
from apps.authorities.models import Authority, AuthorityCase, AuthorityRepresentative, Department
from apps.challenges.models import Challenge, ChallengeFollow
from apps.collaboration.models import Comment, CommentUpvote, DiscussionThread, Team, TeamMembership, TeamTask
from apps.geography.models import Locality
from apps.impact.models import CommunityReview, CompletionSubmission, ImpactReceipt
from apps.moderation.models import AuditEvent, ContentFlag, ModerationCase
from apps.reports.models import ProblemReport, ProblemReportAddendum, ReportFolder
from apps.reports.services import submit_report
from apps.social.models import Community, CommunityMembership, Post, PostBookmark, PostReaction


@pytest.mark.django_db
class TestSiteWideQAAndSecurity:

    def test_auth_session_csrf_and_privacy_isolation(self, client, resident_user, sample_locality):
        # AUTH-003: Reject duplicate email on signup
        dup = client.post(reverse("accounts:signup"), {
            "email": resident_user.email,
            "display_name": "Duplicate Attempt",
            "password": "CivicPassword123!",
            "password_confirm": "CivicPassword123!",
        })
        assert dup.status_code == 200
        assert User.objects.filter(email=resident_user.email).count() == 1

        # AUTH-006: Wrong password rejected cleanly
        bad_login = client.post(reverse("accounts:login"), {
            "email": resident_user.email,
            "password": "WrongPassword999!",
        })
        assert bad_login.status_code == 200
        assert "_auth_user_id" not in client.session

        # AUTH-007: Suspended / inactive user cannot log in
        suspended = User.objects.create_user(
            email="suspended@example.com",
            password="CivicPassword123!",
            display_name="Suspended Member",
            is_active=False,
        )
        susp_login = client.post(reverse("accounts:login"), {
            "email": suspended.email,
            "password": "CivicPassword123!",
        })
        assert susp_login.status_code == 200
        assert "_auth_user_id" not in client.session

        # AUTH-008: Logout revokes protected access
        client.force_login(resident_user)
        assert client.get(reverse("accounts:home")).status_code == 200
        client.post(reverse("accounts:logout"))
        assert client.get(reverse("accounts:home")).status_code == 302

        # AUTH-015: Private profile hides from discover and never leaks private email
        private_user = User.objects.create_user(
            email="secretresident@example.com",
            password="CivicPassword123!",
            display_name="Hidden Citizen",
        )
        private_user.profile.public_profile_visibility = False
        private_user.profile.locality = sample_locality
        private_user.profile.save(update_fields=["public_profile_visibility", "locality"])

        client.force_login(resident_user)
        discover_html = client.get(reverse("accounts:discover_people")).content.decode()
        assert "Hidden Citizen" not in discover_html
        assert "secretresident@example.com" not in discover_html

        # AUTH-020: Prevent self-follow & duplicate follow DB constraint
        self_follow = client.post(reverse("accounts:follow_toggle", kwargs={"user_id": resident_user.id}))
        assert self_follow.status_code in (200, 400, 403, 404)
        assert not UserFollow.objects.filter(follower=resident_user, following=resident_user).exists()

        # SEC-005: CSRF check enforced on browser POST endpoints
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(resident_user)
        csrf_blocked = csrf_client.post(reverse("reports:quick_create"), {"title": "No token"})
        assert csrf_blocked.status_code == 403

    def test_notifications_isolation_and_read_scope(self, client, resident_user):
        other = User.objects.create_user(email="other_notif@example.com", password="CivicPassword123!", display_name="Other")
        Notification.notify(recipient=resident_user, actor=other, verb="sent a ping", category=Notification.Category.SOCIAL)
        Notification.notify(recipient=other, actor=resident_user, verb="private alert", category=Notification.Category.CIVIC)

        client.force_login(resident_user)
        notif_html = client.get(reverse("accounts:notifications")).content.decode()
        assert "sent a ping" in notif_html
        assert "private alert" not in notif_html

        # Mark all read affects ONLY current user's notifications (NOTIF-003/005)
        client.post(reverse("accounts:mark_notifications_read"))
        assert Notification.objects.filter(recipient=resident_user, is_read=False).count() == 0
        assert Notification.objects.filter(recipient=other, is_read=False).count() == 1

    def test_social_visibility_idor_bookmarks_escalation_and_xss(self, client, resident_user, moderator_user, sample_category, sample_locality):
        other = User.objects.create_user(email="outsider@example.com", password="CivicPassword123!", display_name="Outsider")
        comm = Community.objects.create(
            name="Ward 9 Drainage Group",
            description="Private working group discussion.",
            category=sample_category,
            locality=sample_locality,
            created_by=resident_user,
        )
        CommunityMembership.objects.create(community=comm, user=resident_user, role=CommunityMembership.Role.ADMIN)
        removed_member = User.objects.create_user(email="removed@example.com", password="CivicPassword123!", display_name="Removed")
        CommunityMembership.objects.create(
            community=comm,
            user=removed_member,
            status=CommunityMembership.Status.REMOVED,
            removal_reason="Off-topic spam",
        )

        # BUG-003 fix check: Removed members excluded from active count on communities list
        client.force_login(removed_member)
        comm_resp = client.get(reverse("social:communities_list"))
        listed_comm = next(c for c in comm_resp.context["communities"] if c.id == comm.id)
        assert listed_comm.num_members == 1
        assert comm.id not in comm_resp.context["joined_ids"]

        # BUG-001 fix check: COMMUNITY_ONLY post must not leak in /feed/, /search/, or non-member community view
        secret_post = Post.objects.create(
            author=resident_user,
            title="Internal Drain Blueprint",
            content="Sensitive gate access coordination.",
            community=comm,
            category=sample_category,
            locality=sample_locality,
            visibility=Post.Visibility.COMMUNITY_ONLY,
        )
        client.force_login(other)
        assert "Internal Drain Blueprint" not in client.get(reverse("public:feed")).content.decode()
        assert "Internal Drain Blueprint" not in client.get(reverse("public:search") + "?q=Blueprint").content.decode()
        assert "Internal Drain Blueprint" not in client.get(reverse("social:community_detail", kwargs={"slug": comm.slug})).content.decode()
        assert client.post(reverse("social:add_post_comment", kwargs={"ref": secret_post.public_reference}), {"content": "Sneaky reply"}).status_code == 404

        # BUG-002 fix check: Cannot bookmark inaccessible COMMUNITY_ONLY post or pending private report
        assert client.post(reverse("social:toggle_bookmark"), {"post_ref": secret_post.public_reference}).status_code == 404
        private_rep = submit_report(
            ProblemReport(
                title="Confidential Street Hazard",
                description="Private report title",
                affected_group="Locals",
                category=sample_category,
                locality=sample_locality,
            ),
            submitted_by=resident_user,
        )
        assert client.post(reverse("social:toggle_bookmark"), {"report_ref": private_rep.public_reference}).status_code == 404
        assert not PostBookmark.objects.filter(user=other).exists()

        # SOCIAL-005: Non-author cannot delete another user's post
        pub_post = Post.objects.create(
            author=resident_user,
            title="<script>alert('xss')</script> Curb Alert",
            content="Needs repair <img src=x onerror=alert(1)>",
            category=sample_category,
            locality=sample_locality,
        )
        assert client.post(reverse("social:delete_own_post", kwargs={"ref": pub_post.public_reference})).status_code == 404
        assert Post.objects.filter(id=pub_post.id).exists()

        # SEC-006: Stored XSS payload is escaped in feed HTML
        feed_html = client.get(reverse("public:feed")).content.decode()
        assert "<script>alert('xss')</script>" not in feed_html
        assert "&lt;script&gt;alert" in feed_html

        # SOCIAL-010: Repeated reaction toggles cleanly without duplicates
        client.post(reverse("social:toggle_post_like", kwargs={"ref": pub_post.public_reference}), {"reaction_type": "like"})
        assert PostReaction.objects.filter(post=pub_post, user=other).count() == 1
        client.post(reverse("social:toggle_post_like", kwargs={"ref": pub_post.public_reference}), {"reaction_type": "like"})
        assert PostReaction.objects.filter(post=pub_post, user=other).count() == 0

        # SOCIAL-023/025: Escalate post once; repeated escalate returns tracking redirect cleanly
        client.force_login(resident_user)
        esc1 = client.post(reverse("social:escalate_post", kwargs={"ref": pub_post.public_reference}))
        assert esc1.status_code == 302
        pub_post.refresh_from_db()
        first_report_id = pub_post.escalated_report_id
        assert first_report_id is not None
        esc2 = client.post(reverse("social:escalate_post", kwargs={"ref": pub_post.public_reference}))
        assert esc2.status_code == 302
        assert ProblemReport.objects.filter(source_post=pub_post).count() == 1

    def test_reports_idor_spoofed_uploads_rollback_and_map_privacy(self, client, resident_user, moderator_user, sample_category, sample_locality, tmp_path, settings):
        settings.PRIVATE_MEDIA_ROOT = tmp_path / "private_media"
        other = User.objects.create_user(email="peeper@example.com", password="CivicPassword123!", display_name="Peeper")

        # REPORT-013 & DB-006: Spoofed non-image file rejected; atomic rollback leaves zero partial reports/cases
        before_reports = ProblemReport.objects.count()
        before_cases = ModerationCase.objects.count()
        bad_upload = SimpleUploadedFile("malicious.jpg", b"not-actually-an-image-bytes", content_type="image/jpeg")
        with pytest.raises(ValueError):
            submit_report(
                ProblemReport(
                    title="Invalid Evidence Upload",
                    description="Should roll back completely",
                    affected_group="All",
                    category=sample_category,
                    locality=sample_locality,
                ),
                submitted_by=resident_user,
                evidence_file=bad_upload,
            )
        assert ProblemReport.objects.count() == before_reports
        assert ModerationCase.objects.count() == before_cases

        # REPORT-007 & DATA-003: Private report hidden from non-owner & excluded from map markers until public+location_public
        private_rep = submit_report(
            ProblemReport(
                title="Hidden Exact Alley Location",
                description="Waiting for review",
                affected_group="Residents",
                category=sample_category,
                locality=sample_locality,
                latitude=28.555,
                longitude=77.195,
                has_map_pin=True,
                location_public=False,
            ),
            submitted_by=resident_user,
        )
        client.force_login(other)
        assert client.get(reverse("reports:report_tracking", kwargs={"ref": private_rep.public_reference})).status_code == 404
        markers_json = client.get(reverse("public:api_map_markers")).json()["markers"]
        assert not any(m["title"] == "Hidden Exact Alley Location" for m in markers_json)

        # REPORT-009 & REPORT-022: Immutable addendum + duplicate endorsement safety + double-submit idempotency
        dup_rep = submit_report(
            ProblemReport(
                title="Hidden Exact Alley Location",
                description="Waiting for review",
                affected_group="Residents",
                category=sample_category,
                locality=sample_locality,
            ),
            submitted_by=resident_user,
        )
        assert dup_rep.id == private_rep.id
        assert ProblemReport.objects.filter(title="Hidden Exact Alley Location").count() == 1

        client.force_login(resident_user)
        client.post(reverse("reports:report_tracking", kwargs={"ref": private_rep.public_reference}), {
            "addendum_content": "Observed water overflow again at 8 PM.",
        })
        assert ProblemReportAddendum.objects.filter(problem_report=private_rep).count() == 1

        private_rep.status = ProblemReport.Status.ACCEPTED
        private_rep.save(update_fields=["status"])
        client.force_login(other)
        client.post(reverse("reports:endorse", kwargs={"ref": private_rep.public_reference}))
        assert private_rep.endorsements.filter(id=other.id).exists()
        client.post(reverse("reports:endorse", kwargs={"ref": private_rep.public_reference}))
        assert not private_rep.endorsements.filter(id=other.id).exists()

        # REPORT-026: Non-moderator denied access to moderation folders & queues
        assert client.get(reverse("moderation:queue")).status_code == 302
        assert client.get(reverse("moderation:report_folders")).status_code == 302
        assert client.get(reverse("moderation:flags_queue")).status_code == 302
        assert client.get(reverse("moderation:platform_admin")).status_code in (302, 403)

    def test_moderation_flags_validation_collaboration_and_authority_jurisdiction(self, client, resident_user, moderator_user, sample_category, sample_locality):
        other_loc = Locality.objects.create(name="Rohini Sector 8", locality_type=Locality.LocalityType.NEIGHBOURHOOD)
        outside_user = User.objects.create_user(email="outside@example.com", password="CivicPassword123!", display_name="Outside")

        # MOD-012 & BUG-004: Reject nonexistent flag targets and external referer redirects
        client.force_login(resident_user)
        bad_flag = client.post(
            reverse("moderation:flag_content"),
            {"target_type": "post", "target_id": "9999999", "reason": "spam"},
            HTTP_REFERER="https://evil.example/bounce",
        )
        assert bad_flag.status_code == 302
        assert bad_flag.url == reverse("public:feed")
        assert ContentFlag.objects.count() == 0

        # Non-moderator cannot resolve flags (MOD-016) & MOD-014: repeat flag by same user deduplicated
        post = Post.objects.create(author=resident_user, title="Valid Post", content="Body", category=sample_category, locality=sample_locality)
        client.post(
            reverse("moderation:flag_content"),
            {"target_type": "post", "target_id": str(post.id), "reason": "abuse"},
            HTTP_REFERER="https://evil.example/bounce",
        )
        # Repeat flag by same reporter must not flood flags_queue
        client.post(
            reverse("moderation:flag_content"),
            {"target_type": "post", "target_id": str(post.id), "reason": "spam"},
        )
        assert ContentFlag.objects.filter(target_type="post", target_id=str(post.id), reporter=resident_user).count() == 1
        # Independent second user CAN flag the same post
        client.force_login(outside_user)
        client.post(
            reverse("moderation:flag_content"),
            {"target_type": "post", "target_id": str(post.id), "reason": "abuse"},
        )
        assert ContentFlag.objects.filter(target_type="post", target_id=str(post.id)).count() == 2

        client.force_login(resident_user)
        flag = ContentFlag.objects.get(target_id=str(post.id), reporter=resident_user)
        resolve_denied = client.post(reverse("moderation:resolve_flag", kwargs={"flag_id": flag.id}), {"decision": "resolved"})
        assert resolve_denied.status_code == 302
        flag.refresh_from_db()
        assert flag.status == ContentFlag.Status.OPEN

        # CHAL-006/007 & COLLAB-005/009/013: Follow/endorse/upvote deduplication + team capacity + task RBAC
        challenge = Challenge.objects.create(
            title="Accessible Curb Ramps",
            category=sample_category,
            locality=sample_locality,
            steward=moderator_user,
            problem_statement="High curbs block wheelchairs.",
            background="Market intersection.",
            desired_outcome="Sloped ramps.",
            scope_in="4 corners",
            scope_out="Flyover",
            stage=Challenge.Stage.OPEN_CONTRIBUTIONS,
            is_public=True,
        )
        client.post(reverse("challenges:follow_toggle", kwargs={"slug": challenge.slug}))
        assert ChallengeFollow.objects.filter(challenge=challenge, user=resident_user).count() == 1
        client.post(reverse("challenges:endorse", kwargs={"slug": challenge.slug}))
        assert challenge.endorsements.filter(id=resident_user.id).count() == 1

        # HTMX challenge grid partial switch
        htmx_grid = client.get(
            reverse("challenges:explore"),
            HTTP_HX_REQUEST="true",
            HTTP_HX_TARGET="challenge-grid-container",
        )
        assert htmx_grid.status_code == 200
        assert "<html" not in htmx_grid.content.decode().lower()

        thread = DiscussionThread.objects.create(challenge=challenge, title="Ramp Slope Standards", created_by=moderator_user)
        comment = Comment.objects.create(thread=thread, author=moderator_user, content="Use 1:12 gradient.")
        client.post(reverse("collaboration:upvote_comment", kwargs={"comment_id": comment.id}))
        assert CommentUpvote.objects.filter(comment=comment, user=resident_user).count() == 1

        team = Team.objects.create(challenge=challenge, name="Ramp Surveyors", description="Survey crew", lead=moderator_user, capacity=1)
        m1 = TeamMembership.objects.create(team=team, user=resident_user, status=TeamMembership.Status.REQUESTED)
        m2 = TeamMembership.objects.create(team=team, user=outside_user, status=TeamMembership.Status.REQUESTED)
        task = TeamTask.objects.create(team=team, title="Measure south curb", created_by=moderator_user)

        # Non-member cannot mutate task status (COLLAB-013)
        client.force_login(outside_user)
        assert client.post(reverse("collaboration:update_task_status", kwargs={"task_id": task.id}), {"status": TeamTask.Status.COMPLETED}).status_code == 403

        # Lead accepts m1 (fills capacity=1) -> accepting m2 blocked
        client.force_login(moderator_user)
        client.post(reverse("collaboration:manage_membership", kwargs={"membership_id": m1.id, "action": "accept"}))
        m2_resp = client.post(reverse("collaboration:manage_membership", kwargs={"membership_id": m2.id, "action": "accept"}))
        m2.refresh_from_db()
        assert m2.status == TeamMembership.Status.REQUESTED
        assert "full capacity" in m2_resp.content.decode().lower()

        # AUTHORITY-003 & AUTHORITY-008: Authority rep outside jurisdiction denied
        auth = Authority.objects.create(
            name="South Zone Works",
            jurisdiction="Hauz Khas",
            locality=sample_locality,
            verification_status=Authority.VerificationStatus.VERIFIED,
            verified_by=moderator_user,
        )
        dept = Department.objects.create(authority=auth, name="Roads")
        rep = AuthorityRepresentative.objects.create(
            authority=auth,
            department=dept,
            user=resident_user,
            title="Ward Officer",
            verification_status=AuthorityRepresentative.VerificationStatus.VERIFIED,
            verified_by=moderator_user,
        )
        rep.jurisdictions.add(sample_locality)

        outside_report = ProblemReport.objects.create(
            submitted_by=outside_user,
            category=sample_category,
            locality=other_loc,
            title="Rohini pothole",
            description="Outside Hauz Khas ward",
            affected_group="Commuters",
            status=ProblemReport.Status.ACCEPTED,
        )
        outside_case = AuthorityCase.objects.create(
            problem_report=outside_report,
            authority=auth,
            department=dept,
            locality=other_loc,
            escalation_reason="Needs repair",
        )
        client.force_login(resident_user)
        denied_case = client.post(
            reverse("authorities:case_action", kwargs={"ref": outside_case.public_reference}),
            {"action": "acknowledge"},
        )
        assert denied_case.status_code == 403

    def test_public_search_proxy_ssrf_and_impact_filters(self, client, resident_user, moderator_user, sample_category, sample_locality):
        # DATA-009: Special characters and empty search handled safely
        assert client.get(reverse("public:search")).status_code == 200
        assert client.get(reverse("public:search") + "?q=' OR 1=1 -- <script>").status_code == 200

        # DATA-012: Path traversal / malformed ID blocked by artic_image_proxy (400 or 404)
        bad_proxy = client.get("/artic-image/..%2F..%2Fetc%2Fpasswd/200/")
        assert bad_proxy.status_code in (400, 404)

        # Editorial landing page renders real stats, photos, journey, and no hardcoded fake testimonials
        landing_resp = client.get(reverse("public:landing"))
        assert landing_resp.status_code == 200
        landing_html = landing_resp.content.decode()
        assert "Every neighbourhood" in landing_html
        assert "You don&rsquo;t have to" in landing_html or "You don’t have to" in landing_html
        assert "Watch a small concern become" in landing_html
        assert "Community needs" in landing_html
        assert "Good work deserves" in landing_html
        assert "volunteer.jpg" in landing_html
        assert "handssupport.jpg" in landing_html
        assert "Meera Nair" not in landing_html

        # IMPACT-006/008/010: Archive filters, duplicate completion claim guard, and no unverified receipt
        assert client.get(reverse("impact:archive") + f"?category={sample_category.slug}&locality={sample_locality.id}&q=test").status_code == 200
        assert ImpactReceipt.objects.count() == 0

        challenge = Challenge.objects.create(
            title="Park Gate Drain Fix",
            category=sample_category,
            locality=sample_locality,
            steward=moderator_user,
            problem_statement="Blocked drain",
            background="Flooding",
            desired_outcome="Clear flow",
            scope_in="Drain",
            scope_out="Sewer",
            stage=Challenge.Stage.PILOT_ACTIVE,
            is_public=True,
        )
        client.force_login(moderator_user)
        file1 = SimpleUploadedFile("proof1.txt", b"After work proof", content_type="text/plain")
        file2 = SimpleUploadedFile("proof2.txt", b"Duplicate proof", content_type="text/plain")
        client.post(reverse("impact:submit_completion"), {
            "challenge_id": challenge.id,
            "completion_description": "Cleared drain grate and flushed storm pipe cleanly.",
            "evidence_files": file1,
        })
        client.post(reverse("impact:submit_completion"), {
            "challenge_id": challenge.id,
            "completion_description": "Resubmitted duplicate completion claim while open.",
            "evidence_files": file2,
        })
        assert CompletionSubmission.objects.filter(challenge=challenge).count() == 1

    def test_query_budgets_across_core_views(self, client, resident_user, moderator_user, django_assert_max_num_queries):
        client.force_login(moderator_user)
        with django_assert_max_num_queries(45):
            assert client.get(reverse("public:feed")).status_code == 200
        with django_assert_max_num_queries(35):
            assert client.get(reverse("challenges:explore")).status_code == 200
        with django_assert_max_num_queries(35):
            assert client.get(reverse("moderation:queue")).status_code == 200
        with django_assert_max_num_queries(35):
            assert client.get(reverse("impact:archive")).status_code == 200
