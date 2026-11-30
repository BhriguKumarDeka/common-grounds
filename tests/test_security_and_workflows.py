import io
import json
from PIL import Image
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.models import Notification, User
from apps.authorities.models import Authority, AuthorityRepresentative, AuthorityResponse
from apps.challenges.models import Challenge, ChallengeNeed, ChallengeSource, Milestone, OutcomeReport
from apps.collaboration.models import Comment, DiscussionThread, SolutionProposal, Team, TeamMembership, TeamTask
from apps.initiatives.models import Initiative
from apps.moderation.models import AuditEvent, ModerationCase, ModerationWorkUpdate, ReportAppeal
from apps.reports.models import ProblemReport, ReportEvidence, ReportFolder
from apps.social.models import Post


def _make_image_upload(name="photo.jpg", fmt="JPEG"):
    buf = io.BytesIO()
    img = Image.new("RGB", (64, 64), color=(20, 120, 200))
    if fmt == "JPEG":
        exif = img.getexif()
        exif[0x010E] = "Sensitive Camera Metadata"
        img.save(buf, format=fmt, exif=exif)
    else:
        img.save(buf, format=fmt)
    content_type = "image/jpeg" if fmt == "JPEG" else f"image/{fmt.lower()}"
    return SimpleUploadedFile(name, buf.getvalue(), content_type=content_type)


@pytest.mark.django_db
class TestSecurityAndPrivacy:

    def test_open_redirect_blocked_on_login(self, client, resident_user):
        resp = client.post(
            reverse("accounts:login") + "?next=https://evil.example/phish",
            {"email": resident_user.email, "password": "testpassword123"},
        )
        assert resp.status_code == 302
        assert resp.url == reverse("accounts:home")

        client.logout()
        safe_resp = client.post(
            reverse("accounts:login") + "?next=/feed/",
            {"email": resident_user.email, "password": "testpassword123"},
        )
        assert safe_resp.status_code == 302
        assert safe_resp.url == "/feed/"

    def test_post_required_on_mutating_endpoints(self, client, resident_user, moderator_user, sample_category, sample_locality):
        client.force_login(resident_user)
        assert client.get(reverse("accounts:logout")).status_code == 405

        challenge = Challenge.objects.create(
            title="Park Trail Repair",
            category=sample_category,
            locality=sample_locality,
            steward=moderator_user,
            problem_statement="Broken trail",
            background="Rain damage",
            desired_outcome="Safe trail",
            scope_in="Grading",
            scope_out="Roads",
            stage=Challenge.Stage.OPEN_CONTRIBUTIONS,
        )
        assert client.get(reverse("challenges:follow_toggle", kwargs={"slug": challenge.slug})).status_code == 405

        team = Team.objects.create(
            challenge=challenge, name="Trail Crew", description="Fixing path", lead=moderator_user
        )
        membership = TeamMembership.objects.create(team=team, user=resident_user)
        task = TeamTask.objects.create(team=team, title="Survey trail", created_by=moderator_user)
        assert client.get(reverse("collaboration:manage_membership", kwargs={"membership_id": membership.id, "action": "accept"})).status_code == 405
        assert client.get(reverse("collaboration:update_task_status", kwargs={"task_id": task.id})).status_code == 405

    def test_private_report_evidence_access_and_exif_stripping(self, client, resident_user, moderator_user, sample_category, sample_locality, tmp_path, settings):
        settings.PRIVATE_MEDIA_ROOT = tmp_path / "private_media"
        settings.MEDIA_ROOT = tmp_path / "media"
        other_user = User.objects.create_user(email="other@example.com", password="testpassword123", display_name="Other")

        client.force_login(resident_user)
        resp = client.post(
            reverse("reports:report_wizard"),
            {
                "category": sample_category.id,
                "locality": sample_locality.id,
                "title": "Blocked culvert with EXIF",
                "description": "Water backing up onto footpath.",
                "affected_group": "Pedestrians",
                "recurrence": ProblemReport.Recurrence.RECURRING,
                "evidence_file": _make_image_upload("exif_test.jpg"),
                # evidence_public omitted -> defaults to restricted
            },
        )
        assert resp.status_code == 302
        report = ProblemReport.objects.get(title="Blocked culvert with EXIF")
        evidence = report.evidence.first()
        assert evidence is not None
        assert evidence.visibility == ReportEvidence.Visibility.RESTRICTED

        # Verify EXIF metadata was stripped on stored private image
        with Image.open(report.image.path) as saved_img:
            assert not saved_img.getexif()

        # Owner and moderator can access private file; other user gets 404 while pending and even after accepted
        assert client.get(report.image.url).status_code == 200
        client.force_login(other_user)
        assert client.get(report.image.url).status_code == 404

        report.status = ProblemReport.Status.ACCEPTED
        report.save(update_fields=["status"])
        assert client.get(report.image.url).status_code == 404

        client.force_login(moderator_user)
        assert client.get(report.image.url).status_code == 200

    def test_private_thread_and_draft_challenge_guards(self, client, resident_user, moderator_user, sample_category, sample_locality):
        other_user = User.objects.create_user(email="intruder@example.com", password="testpassword123", display_name="Intruder")
        private_report = ProblemReport.objects.create(
            submitted_by=resident_user,
            category=sample_category,
            locality=sample_locality,
            title="Private Pending Observation",
            description="Pending review",
            affected_group="Locals",
            status=ProblemReport.Status.SUBMITTED,
        )
        thread = DiscussionThread.objects.create(
            report=private_report, title="Private report thread", created_by=resident_user
        )
        comment = Comment.objects.create(thread=thread, author=resident_user, content="Initial note")

        client.force_login(other_user)
        assert client.get(reverse("collaboration:thread_detail", kwargs={"thread_id": thread.id})).status_code == 404
        assert client.post(
            reverse("collaboration:post_comment", kwargs={"thread_id": thread.id}),
            {"content": "Unauthorized comment"},
        ).status_code == 404
        assert client.post(
            reverse("collaboration:upvote_comment", kwargs={"comment_id": comment.id}),
        ).status_code == 404

        draft_challenge = Challenge.objects.create(
            title="Secret Draft Challenge",
            category=sample_category,
            locality=sample_locality,
            steward=moderator_user,
            problem_statement="Draft problem",
            background="Draft bg",
            desired_outcome="Draft outcome",
            scope_in="In",
            scope_out="Out",
            stage=Challenge.Stage.DRAFT,
            is_public=False,
        )
        team = Team.objects.create(challenge=draft_challenge, name="Draft Team", description="Internal", lead=moderator_user)
        assert client.get(reverse("collaboration:team_workspace", kwargs={"ref": team.public_reference})).status_code == 404
        assert client.get(reverse("collaboration:submit_proposal", kwargs={"slug": draft_challenge.slug})).status_code == 404

    def test_social_create_post_malformed_input_and_exif(self, client, resident_user, sample_category, sample_locality, tmp_path, settings):
        settings.MEDIA_ROOT = tmp_path / "media"
        client.force_login(resident_user)

        bad_resp = client.post(reverse("social:create_post"), {
            "content": "Valid text",
            "latitude": "not-a-number",
            "longitude": "77.2",
        }, follow=True)
        assert bad_resp.status_code == 200
        assert Post.objects.count() == 0

        ok_resp = client.post(reverse("social:create_post"), {
            "post_type": Post.PostType.OBSERVATION,
            "title": "Sanitized photo post",
            "content": "Checking EXIF stripping on social posts.",
            "category_id": sample_category.id,
            "locality_id": sample_locality.id,
            "image": _make_image_upload("social_exif.jpg"),
        }, follow=True)
        assert ok_resp.status_code == 200
        post = Post.objects.get(title="Sanitized photo post")
        with Image.open(post.image.path) as saved_img:
            assert not saved_img.getexif()

    def test_member_connect_get_and_post(self, client, resident_user, moderator_user):
        client.force_login(resident_user)
        get_resp = client.get(reverse("accounts:member_connect", kwargs={"user_id": moderator_user.id}))
        assert get_resp.status_code == 200

        post_resp = client.post(
            reverse("accounts:member_connect", kwargs={"user_id": moderator_user.id}),
            {"intent": "collaboration", "note": "Happy to help with evening lighting counts."},
            follow=True,
        )
        assert post_resp.status_code == 200
        assert Notification.objects.filter(recipient=moderator_user, actor=resident_user).exists()


@pytest.mark.django_db
class TestModerationChallengesInitiativesAndAuthorities:

    def test_moderation_case_appeals_duplicates_and_work_updates(self, client, resident_user, moderator_user, sample_category, sample_locality, monkeypatch, settings):
        reviewer = User.objects.create_user(
            email="reviewer2@example.com", password="testpassword123", display_name="Reviewer 2", is_moderator=True, is_staff=True
        )
        r1 = ProblemReport.objects.create(
            submitted_by=resident_user,
            category=sample_category,
            locality=sample_locality,
            title="Dark alley near north gate",
            description="Streetlights out for 3 weeks.",
            affected_group="Evening commuters",
        )
        r2 = ProblemReport.objects.create(
            submitted_by=resident_user,
            category=sample_category,
            locality=sample_locality,
            title="Broken lamps at north park gate",
            description="North gate footpath unlit at night.",
            affected_group="Walkers",
        )
        case1 = ModerationCase.objects.create(report=r1)

        # Duplicate review with mocked Groq API
        settings.GROQ_API_KEY = "test-key"

        class FakeGroqResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({
                    "choices": [{
                        "message": {
                            "content": json.dumps({
                                "matches": [{"reference": str(r2.public_reference), "confidence": 0.85, "reason": "Same north gate location"}]
                            })
                        }
                    }]
                }).encode("utf-8")

        monkeypatch.setattr("apps.moderation.services.urlopen", lambda *a, **kw: FakeGroqResponse())
        client.force_login(moderator_user)
        dup_resp = client.post(
            reverse("moderation:duplicate_review", kwargs={"report_ref": r1.public_reference}),
            {"action": "analyze"},
        )
        assert dup_resp.status_code == 200
        assert "85%" in dup_resp.content.decode("utf-8")

        folder_resp = client.post(
            reverse("moderation:duplicate_review", kwargs={"report_ref": r1.public_reference}),
            {"action": "create_folder", "selected_reports": [str(r2.public_reference)], "folder_name": "North Gate Lighting"},
            follow=True,
        )
        assert folder_resp.status_code == 200
        assert ReportFolder.objects.filter(name="North Gate Lighting").exists()

        # Moderator declines r1 -> resident appeals -> original moderator blocked -> second moderator reopens
        client.post(
            reverse("moderation:case_review", kwargs={"case_id": case1.id}),
            {"action_type": "decline", "reason": "Needs clearer location details."},
        )
        r1.refresh_from_db()
        assert r1.status == ProblemReport.Status.DECLINED

        client.force_login(resident_user)
        client.post(
            reverse("reports:submit_appeal", kwargs={"ref": r1.public_reference}),
            {"reason": "Added exact landmark and evening peak pedestrian timings for review."},
        )
        appeal = ReportAppeal.objects.get(report=r1)

        client.force_login(moderator_user)
        blocked = client.post(
            reverse("moderation:appeal_review", kwargs={"appeal_id": appeal.id}),
            {"decision": "reopen", "decision_reason": "Trying to review my own case."},
        )
        assert blocked.status_code == 302
        appeal.refresh_from_db()
        assert appeal.status == ReportAppeal.Status.PENDING

        client.force_login(reviewer)
        client.post(
            reverse("moderation:appeal_review", kwargs={"appeal_id": appeal.id}),
            {"decision": "reopen", "decision_reason": "Landmark context justifies a fresh review."},
        )
        appeal.refresh_from_db()
        r1.refresh_from_db()
        assert appeal.status == ReportAppeal.Status.REOPENED
        assert r1.status == ProblemReport.Status.UNDER_REVIEW

        # Accept report, publish work update, resident responds
        client.post(
            reverse("moderation:case_review", kwargs={"case_id": case1.id}),
            {"action_type": "accept", "reason": "Verified location and safety concern."},
        )
        client.post(
            reverse("moderation:publish_work_update", kwargs={"case_id": case1.id}),
            {"summary": "Site check done", "details": "Inspected 3 lamp poles along the north gate path."},
        )
        update = ModerationWorkUpdate.objects.get(case=case1)
        client.force_login(resident_user)
        client.post(
            reverse("moderation:respond_to_work_update", kwargs={"update_id": update.id}),
            {"response": "confirm", "note": "Saw the survey team on site."},
        )
        assert update.confirmation_count == 1

    def test_challenge_synthesis_proposals_outcomes_initiatives_and_authorities(self, client, resident_user, moderator_user, sample_category, sample_locality):
        reviewer = User.objects.create_user(
            email="verifier@example.com", password="testpassword123", display_name="Independent Mod", is_moderator=True, is_staff=True
        )
        accepted_report = ProblemReport.objects.create(
            submitted_by=resident_user,
            category=sample_category,
            locality=sample_locality,
            title="Unlit walkway near deer park",
            description="Walkway has no lighting after sunset.",
            affected_group="Evening walkers",
            status=ProblemReport.Status.ACCEPTED,
        )

        # Moderator synthesizes Challenge from accepted report
        client.force_login(moderator_user)
        synth_resp = client.post(
            reverse("challenges:create"),
            {
                "report_ref": str(accepted_report.public_reference),
                "title": "Solar Lighting for Deer Park Walkway",
                "category": sample_category.id,
                "locality": sample_locality.id,
                "problem_statement": "Walkway is dark after 6:30 PM.",
                "background": "Resident observations confirm safety risk.",
                "desired_outcome": "Install solar pathway bollards.",
                "scope_in": "Walkway audit and bollards.",
                "scope_out": "Municipal grid trenching.",
                "stage": Challenge.Stage.OPEN_CONTRIBUTIONS,
            },
            follow=True,
        )
        assert synth_resp.status_code == 200
        challenge = Challenge.objects.get(title="Solar Lighting for Deer Park Walkway")
        assert ChallengeSource.objects.filter(challenge=challenge, problem_report=accepted_report).exists()

        # Priority assessment
        client.post(
            reverse("challenges:update_priority", kwargs={"slug": challenge.slug}),
            {
                "priority_severity": 4,
                "priority_impact": 4,
                "priority_urgency": 3,
                "priority_evidence": 4,
                "priority_reason": "Clear safety issue backed by field observations.",
            },
        )
        challenge.refresh_from_db()
        assert challenge.priority_score == 76

        # Resident submits proposal; steward evaluates and creates team
        client.force_login(resident_user)
        client.post(
            reverse("collaboration:submit_proposal", kwargs={"slug": challenge.slug}),
            {
                "title": "4 Solar Bollards Pilot",
                "approach": "Install 4 standalone solar bollards.",
                "expected_benefits": "Safe evening passage.",
                "requirements": "4 bollards and brackets.",
                "risks": "Tree canopy shading.",
                "success_measure": "30 days uptime.",
            },
        )
        proposal = SolutionProposal.objects.get(challenge=challenge)

        client.force_login(moderator_user)
        client.post(
            reverse("collaboration:evaluate_proposal", kwargs={"ref": proposal.public_reference}),
            {"status": SolutionProposal.Status.PILOT_SELECTED, "feedback_reason": "Practical pilot scope.", "create_team": "1"},
        )
        proposal.refresh_from_db()
        assert proposal.status == SolutionProposal.Status.PILOT_SELECTED
        assert Team.objects.filter(challenge=challenge, proposal=proposal).exists()

        # Steward adds milestone, update, and outcome; cannot self-verify; independent mod verifies
        client.post(
            reverse("challenges:add_milestone", kwargs={"slug": challenge.slug}),
            {"title": "Complete lux survey", "description": "Measure light levels", "status": Milestone.Status.COMPLETED},
        )
        client.post(
            reverse("challenges:add_update", kwargs={"slug": challenge.slug}),
            {"title": "Hardware ordered", "update_type": "general", "content": "Ordered 4 pilot solar bollards."},
        )
        client.post(
            reverse("challenges:publish_outcome", kwargs={"slug": challenge.slug}),
            {
                "classification": OutcomeReport.Classification.SUCCESSFUL,
                "approach": "Installed 4 solar bollards.",
                "participants": "Residents and stewards.",
                "activities": "Site audit and mounting.",
                "results": "Pathway illumination restored.",
                "limitations": "Needs monsoon battery follow-up.",
                "next_steps": "Handover maintenance checklist.",
            },
        )
        assert challenge.outcome_report.verification_status == OutcomeReport.VerificationStatus.CLAIMED

        self_verify = client.post(
            reverse("challenges:review_outcome", kwargs={"slug": challenge.slug}),
            {"verification_status": OutcomeReport.VerificationStatus.INDEPENDENTLY_VERIFIED, "verification_notes": "Attempted self-verification."},
        )
        assert self_verify.status_code == 403

        client.force_login(reviewer)
        client.post(
            reverse("challenges:review_outcome", kwargs={"slug": challenge.slug}),
            {"verification_status": OutcomeReport.VerificationStatus.INDEPENDENTLY_VERIFIED, "verification_notes": "Reviewed installation photos and evening lux readings."},
        )
        challenge.outcome_report.refresh_from_db()
        assert challenge.outcome_report.verification_status == OutcomeReport.VerificationStatus.INDEPENDENTLY_VERIFIED

        # Initiative lifecycle & conflict-of-interest verification guard
        client.force_login(moderator_user)
        client.post(
            reverse("initiatives:create", kwargs={"challenge_slug": challenge.slug}),
            {"title": "Canopy Trimming Coordination", "purpose": "Improve solar charging.", "intended_outcome": "Unshaded panels."},
        )
        initiative = Initiative.objects.get(challenge=challenge)
        client.post(
            reverse("initiatives:outcome", kwargs={"initiative_id": initiative.id}),
            {"result_summary": "Trimmed overhanging branches with park crew.", "limitations": "Seasonal regrowth remains.", "next_steps": "Recheck in 6 months."},
        )
        assert client.post(
            reverse("initiatives:outcome_review", kwargs={"initiative_id": initiative.id}),
            {"verification_status": "evidence_review", "verification_notes": "Steward cannot self-verify initiative."},
        ).status_code == 403

        client.force_login(reviewer)
        client.post(
            reverse("initiatives:outcome_review", kwargs={"initiative_id": initiative.id}),
            {"verification_status": "evidence_review", "verification_notes": "Verified before/after photos of canopy clearance."},
        )
        initiative.refresh_from_db()
        assert initiative.verification_status == "evidence_review"

        # Verified authority response vs unverified block
        authority = Authority.objects.create(
            name="Municipal Parks Dept",
            jurisdiction="South Delhi",
            locality=sample_locality,
            verification_status=Authority.VerificationStatus.VERIFIED,
            verified_by=reviewer,
        )
        AuthorityRepresentative.objects.create(
            authority=authority, user=resident_user, title="Junior Engineer", is_active=True, verified_by=reviewer
        )
        client.force_login(resident_user)
        client.post(
            reverse("authorities:respond", kwargs={"challenge_slug": challenge.slug, "authority_id": authority.id}),
            {"response_type": AuthorityResponse.ResponseType.ACKNOWLEDGEMENT, "content": "We have logged this pilot for maintenance review."},
        )
        assert AuthorityResponse.objects.filter(challenge=challenge, authority=authority).exists()

    def test_no_template_mojibake_and_prod_secret_guard(self, monkeypatch):
        from pathlib import Path
        import importlib
        from django.core.exceptions import ImproperlyConfigured

        bad_markers = ("\u00e2\u20ac", "\u00c2\u00b7", "\u00c3")
        for template in Path("templates").rglob("*.html"):
            text = template.read_text(encoding="utf-8")
            assert not any(m in text for m in bad_markers), f"Mojibake found in {template}"

        monkeypatch.setenv("SECRET_KEY", "django-insecure-test")
        monkeypatch.delenv("LOCAL_PROD_DEMO", raising=False)
        with pytest.raises(ImproperlyConfigured):
            import config.settings.production as prod_settings
            importlib.reload(prod_settings)
