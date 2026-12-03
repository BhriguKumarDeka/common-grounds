import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.models import ModeratorApplication, User, UserRole, VerificationRequest
from apps.authorities.models import (
    Authority,
    AuthorityCase,
    AuthorityDocument,
    AuthorityProgress,
    AuthorityRepresentative,
    AuthorityResponse,
    Department,
)
from apps.challenges.models import Challenge, ChallengeSource
from apps.geography.models import Locality
from apps.impact.models import (
    CommunityReview,
    CompletionEvidence,
    CompletionSubmission,
    ImpactReceipt,
)
from apps.moderation.models import AuditEvent, ContentFlag, ModerationCase
from apps.reports.models import ProblemReport, ProblemReportAddendum, ReportFolderItem
from apps.reports.services import submit_report
from apps.social.models import Community, CommunityMembership, Post, PostBookmark, PostReaction
from apps.taxonomy.models import Category


@pytest.mark.django_db
class TestIFAv2EndToEnd:

    def test_identity_verification_and_moderator_application(self, client, resident_user, admin_user, sample_category, sample_locality):
        _cat, locality = sample_category, sample_locality

        # Resident submits verification request and moderator application
        client.force_login(resident_user)
        resp = client.post(reverse("accounts:request_verification"), {
            "badge_type": "expert",
            "domain_summary": "Hydrology & Civil Drainage",
            "credential_notes": "10 years working on urban stormwater drainage planning.",
        })
        assert resp.status_code == 302
        vr = VerificationRequest.objects.get(user=resident_user, badge_type="expert")
        assert vr.status == VerificationRequest.Status.PENDING
        assert resident_user.is_verified_expert is False

        resp = client.post(reverse("accounts:apply_moderator"), {
            "locality": locality.id,
            "motivation": "I want to help review drainage reports cleanly for Indiranagar.",
            "experience": "2 years organizing ward volunteers.",
        })
        assert resp.status_code == 302
        app = ModeratorApplication.objects.get(user=resident_user)
        assert app.status == ModeratorApplication.Status.PENDING

        # Non-superadmin cannot approve verifications
        resp = client.post(reverse("moderation:platform_admin_verification_action"), {
            "kind": "approve_verification",
            "request_id": vr.id,
        })
        assert resp.status_code == 403

        # SuperAdmin approves both
        client.force_login(admin_user)
        resp = client.post(reverse("moderation:platform_admin_verification_action"), {
            "kind": "approve_verification",
            "request_id": vr.id,
            "review_notes": "Verified civil degree.",
        })
        assert resp.status_code == 302
        resident_user.refresh_from_db()
        assert resident_user.is_verified_expert is True

        resp = client.post(reverse("moderation:platform_admin_verification_action"), {
            "kind": "approve_moderator_app",
            "application_id": app.id,
            "review_notes": "Trusted steward.",
        })
        assert resp.status_code == 302
        resident_user.refresh_from_db()
        assert resident_user.is_moderator is True
        assert UserRole.objects.filter(user=resident_user, role=UserRole.Role.MODERATOR).exists()
        assert AuditEvent.objects.filter(action="platform_admin.moderator_app.approved").exists()

    def test_report_immutability_addendum_and_challenge_link_vs_transfer(self, client, resident_user, moderator_user, sample_category, sample_locality):
        cat, locality = sample_category, sample_locality
        report = submit_report(
            ProblemReport(
                title="Damaged Footpath Curb",
                description="Broken concrete curb posing hazard for elders.",
                category=cat,
                locality=locality,
                affected_group="Pedestrians",
            ),
            submitted_by=resident_user,
        )
        assert report.is_locked_for_editing is True
        assert report.visibility_status == ProblemReport.VisibilityStatus.PRIVATE
        assert report.resolution_status == ProblemReport.ResolutionStatus.OPEN

        # Submitter can append immutable addendum
        client.force_login(resident_user)
        resp = client.post(reverse("reports:report_tracking", kwargs={"ref": report.public_reference}), {
            "addendum_content": "Observed water logging around the curb after light rain.",
        })
        assert resp.status_code == 302
        assert ProblemReportAddendum.objects.filter(problem_report=report).count() == 1

        # Create challenge and test distinct Link vs Transfer + Folder
        challenge = Challenge.objects.create(
            title="Walkable Footpaths Initiative",
            problem_statement="Fixing broken curbs across Ward 14.",
            category=cat,
            locality=locality,
            steward=moderator_user,
            is_public=True,
        )
        case = report.moderation_cases.first()
        client.force_login(moderator_user)

        # Link to challenge preserves status (or accepts it cleanly) with LINKED source type
        resp = client.post(reverse("moderation:case_route", kwargs={"case_id": case.id}), {
            "route_action": "link_challenge",
            "challenge_id": challenge.id,
            "relationship_note": "Relevant Ward 14 evidence",
        })
        assert resp.status_code == 302
        report.refresh_from_db()
        assert report.status == ProblemReport.Status.ACCEPTED
        assert report.visibility_status == ProblemReport.VisibilityStatus.PUBLIC
        src = ChallengeSource.objects.get(challenge=challenge, problem_report=report)
        assert src.relationship_type == ChallengeSource.RelationshipType.LINKED

        # Add to folder creates ReportFolderItem
        resp = client.post(reverse("moderation:case_route", kwargs={"case_id": case.id}), {
            "route_action": "add_to_folder",
            "new_folder_name": "Ward 14 Footpaths",
        })
        assert resp.status_code == 302
        assert ReportFolderItem.objects.filter(problem_report=report).exists()

        # Transfer moves status to LINKED and resolution_status to IN_PROGRESS
        resp = client.post(reverse("moderation:case_route", kwargs={"case_id": case.id}), {
            "route_action": "transfer_challenge",
            "challenge_id": challenge.id,
        })
        assert resp.status_code == 302
        report.refresh_from_db()
        src.refresh_from_db()
        assert report.status == ProblemReport.Status.LINKED
        assert report.resolution_status == ProblemReport.ResolutionStatus.IN_PROGRESS
        assert src.relationship_type == ChallengeSource.RelationshipType.TRANSFERRED

    def test_municipal_escalation_workspace_completion_republish_and_impact_receipt(
        self, client, resident_user, moderator_user, admin_user, sample_category, sample_locality
    ):
        cat, locality = sample_category, sample_locality
        other_locality = Locality.objects.create(name="Koramangala Ward 15", locality_type="ward")
        rep_user = User.objects.create_user(email="rep@municipality.gov", password="CivicPassword123!", display_name="Ward Engineer")
        citizen_two = User.objects.create_user(email="citizen2@example.com", password="CivicPassword123!", display_name="Local Resident 2")
        citizen_three = User.objects.create_user(email="citizen3@example.com", password="CivicPassword123!", display_name="Local Resident 3")

        # SuperAdmin registers verified Institution, Department, and Representative
        client.force_login(admin_user)
        client.post(reverse("moderation:platform_admin_authority_action"), {
            "kind": "create_authority",
            "name": "Bengaluru Civic Corporation",
            "institution_type": "municipal_corp",
            "jurisdiction": "Indiranagar Zone",
            "locality_id": locality.id,
        })
        authority = Authority.objects.get(name="Bengaluru Civic Corporation")
        client.post(reverse("moderation:platform_admin_authority_action"), {
            "kind": "create_department",
            "authority_id": authority.id,
            "name": "Roads & Stormwater",
            "responsibility": "Road resurfacing and culvert repair.",
        })
        dept = Department.objects.get(authority=authority, name="Roads & Stormwater")
        client.post(reverse("moderation:platform_admin_authority_action"), {
            "kind": "onboard_rep",
            "authority_id": authority.id,
            "user_id": rep_user.id,
            "department_id": dept.id,
            "title": "Assistant Executive Engineer",
            "jurisdiction_ids": [locality.id],
        })
        rep_user.refresh_from_db()
        assert rep_user.is_municipal_representative is True

        # Non-rep cannot access Municipal Workspace
        client.force_login(resident_user)
        assert client.get(reverse("authorities:workspace")).status_code == 403

        # Report submitted & escalated by Moderator to Authority + Department
        report = submit_report(
            ProblemReport(
                title="Clogged Culvert Flooding Road",
                description="Major blockage on 12th Main causing knee-deep water.",
                category=cat,
                locality=locality,
                affected_group="Commuters",
            ),
            submitted_by=resident_user,
        )
        mcase = report.moderation_cases.first()
        client.force_login(moderator_user)
        resp = client.post(reverse("moderation:case_route", kwargs={"case_id": mcase.id}), {
            "route_action": "escalate_authority",
            "authority_id": authority.id,
            "department_id": dept.id,
            "priority": "high",
            "escalation_reason": "Urgent culvert desilting needed before monsoon rains.",
        })
        assert resp.status_code == 302
        acase = AuthorityCase.objects.get(problem_report=report)
        assert acase.department == dept
        assert report.notifications.filter(user=rep_user).exists() if hasattr(report, "notifications") else rep_user.notifications.exists()

        # Rep out of jurisdiction cannot act on out-of-jurisdiction case
        out_case = AuthorityCase.objects.create(
            problem_report=report,
            authority=authority,
            department=dept,
            locality=other_locality,
            created_by=moderator_user,
            escalation_reason="Outside rep ward.",
        )
        client.force_login(rep_user)
        assert client.post(reverse("authorities:case_action", kwargs={"ref": out_case.public_reference}), {
            "action": "acknowledge",
        }).status_code == 403

        # Verified Rep within jurisdiction accesses workspace and updates case
        ws = client.get(reverse("authorities:workspace"))
        assert ws.status_code == 200
        assert "Clogged Culvert Flooding Road" in ws.content.decode()

        client.post(reverse("authorities:case_action", kwargs={"ref": acase.public_reference}), {
            "action": "acknowledge",
            "note": "Inspection crew dispatched.",
        })
        client.post(reverse("authorities:case_action", kwargs={"ref": acase.public_reference}), {
            "action": "update_progress",
            "status": "in_progress",
            "proposed_action_plan": "Jetting machine scheduled for morning shift.",
            "progress_description": "Cleared 60% of silt deposit.",
        })
        client.post(reverse("authorities:case_action", kwargs={"ref": acase.public_reference}), {
            "action": "publish_response",
            "response_type": "commitment",
            "content": "Full desilting will finish within 48 hours.",
        })
        doc_file = SimpleUploadedFile("work_order.txt", b"Work Order #42", content_type="text/plain")
        client.post(reverse("authorities:case_action", kwargs={"ref": acase.public_reference}), {
            "action": "upload_document",
            "document_type": "work_order",
            "description": "Signed municipal work order",
            "file": doc_file,
            "is_public": "on",
        })
        acase.refresh_from_db()
        assert acase.status == AuthorityCase.Status.IN_PROGRESS
        assert AuthorityProgress.objects.filter(authority_case=acase).count() == 2
        assert AuthorityResponse.objects.filter(authority_case=acase).count() == 1
        assert AuthorityDocument.objects.filter(authority_case=acase).count() == 1

        # Completion submission requires >= 1 evidence file
        resp_no_file = client.post(reverse("impact:submit_completion"), {
            "authority_case_id": acase.id,
            "completion_description": "Culvert fully cleared and tested with water flow.",
        })
        assert resp_no_file.status_code == 302
        assert not CompletionSubmission.objects.filter(authority_case=acase).exists()

        # Submit completion with after-photo evidence
        evidence_file = SimpleUploadedFile("after.txt", b"After inspection photo placeholder", content_type="text/plain")
        resp_sub = client.post(reverse("impact:submit_completion"), {
            "authority_case_id": acase.id,
            "completion_description": "Culvert desilted and stormwater grate replaced cleanly.",
            "evidence_type": "after_photo",
            "evidence_files": evidence_file,
        })
        assert resp_sub.status_code == 302
        submission = CompletionSubmission.objects.get(authority_case=acase)
        assert CompletionEvidence.objects.filter(submission=submission).count() == 1

        # Self-verification blocked even if submitter were given moderator flag
        rep_user.is_moderator = True
        rep_user.save(update_fields=["is_moderator"])
        client.force_login(rep_user)
        assert client.post(reverse("impact:verify_completion", kwargs={"ref": submission.public_reference}), {
            "decision": "accepted",
            "remarks": "Attempting self verification.",
        }).status_code == 403

        # Moderator republishes completion to Community Feed
        client.force_login(moderator_user)
        client.post(reverse("impact:republish_completion", kwargs={"ref": submission.public_reference}))
        submission.refresh_from_db()
        assert submission.republished_post is not None
        assert submission.republished_post.is_republication is True

        # Citizen disputes work; 2 disputes mark it disputed
        client.force_login(citizen_two)
        client.post(reverse("impact:community_review", kwargs={"ref": submission.public_reference}), {
            "feedback_type": "dispute",
            "comment": "Grate still rattles loosely.",
        })
        client.force_login(citizen_three)
        client.post(reverse("impact:community_review", kwargs={"ref": submission.public_reference}), {
            "feedback_type": "dispute",
            "comment": "Water still pools near north corner.",
        })
        submission.refresh_from_db()
        report.refresh_from_db()
        assert submission.status == CompletionSubmission.Status.DISPUTED
        assert report.resolution_status == ProblemReport.ResolutionStatus.DISPUTED

        # Independent Moderator verifies after fix -> Impact Receipt created + case closed + report resolved
        client.force_login(moderator_user)
        resp_ver = client.post(reverse("impact:verify_completion", kwargs={"ref": submission.public_reference}), {
            "decision": "accepted",
            "remarks": "Verified follow-up inspection confirms full drainage clearance.",
        })
        assert resp_ver.status_code == 302
        acase.refresh_from_db()
        report.refresh_from_db()
        submission.refresh_from_db()
        assert acase.status == AuthorityCase.Status.CLOSED
        assert report.resolution_status == ProblemReport.ResolutionStatus.RESOLVED
        assert submission.status == CompletionSubmission.Status.ACCEPTED
        receipt = ImpactReceipt.objects.get(completion_submission=submission)

        # Public Impact Archive & Receipt pages render 200
        client.logout()
        assert client.get(reverse("impact:archive")).status_code == 200
        assert client.get(reverse("impact:receipt_detail", kwargs={"ref": receipt.public_reference})).status_code == 200

    def test_community_removal_content_flag_bookmarks_search_and_healthz(self, client, resident_user, moderator_user, sample_category, sample_locality):
        cat, locality = sample_category, sample_locality
        member = User.objects.create_user(email="badmember@example.com", password="CivicPassword123!", display_name="Noisy Member")
        community = Community.objects.create(
            name="Indiranagar Water Watch",
            description="Monitoring neighborhood lakes and drains.",
            category=cat,
            locality=locality,
            created_by=resident_user,
        )
        CommunityMembership.objects.create(community=community, user=resident_user, role=CommunityMembership.Role.ADMIN)
        CommunityMembership.objects.create(community=community, user=member)

        # Creator removes member -> soft status REMOVED + AuditEvent + cannot self-rejoin
        client.force_login(resident_user)
        client.post(reverse("social:manage_community", kwargs={"slug": community.slug}), {
            "action": "remove_member",
            "user_id": member.id,
            "removal_reason": "Repeated spam links",
        })
        membership = CommunityMembership.objects.get(community=community, user=member)
        assert membership.status == CommunityMembership.Status.REMOVED
        assert AuditEvent.objects.filter(action="social.community.member_removed").exists()

        client.force_login(member)
        client.post(reverse("social:toggle_community_membership", kwargs={"slug": community.slug}))
        membership.refresh_from_db()
        assert membership.status == CommunityMembership.Status.REMOVED

        # Post bookmark, reaction, and safety flag -> Moderator resolves flag
        post = Post.objects.create(
            author=resident_user,
            title="Lake Bund Inspection Walk",
            content="Join Saturday morning civic walk around Ulsoor tributary.",
            category=cat,
            locality=locality,
        )
        client.force_login(resident_user)
        client.post(reverse("social:toggle_post_like", kwargs={"ref": post.public_reference}), {"reaction_type": "helpful"})
        assert PostReaction.objects.filter(post=post, user=resident_user, reaction_type="helpful").exists()

        client.post(reverse("social:toggle_bookmark"), {"post_ref": post.public_reference})
        assert PostBookmark.objects.filter(user=resident_user, post=post).exists()
        assert client.get(reverse("social:bookmarks")).status_code == 200

        client.post(reverse("moderation:flag_content"), {
            "target_type": "post",
            "target_id": str(post.id),
            "reason": "misinformation",
            "details": "Testing content safety flag flow.",
        })
        flag = ContentFlag.objects.get(target_type="post", target_id=str(post.id))
        client.force_login(moderator_user)
        assert client.get(reverse("moderation:flags_queue")).status_code == 200
        client.post(reverse("moderation:resolve_flag", kwargs={"flag_id": flag.id}), {
            "decision": "dismissed",
            "resolution_note": "Checked and verified authentic local event.",
        })
        flag.refresh_from_db()
        assert flag.status == ContentFlag.Status.DISMISSED

        # Search and healthz checks
        assert client.get(reverse("public:search") + "?q=Lake").status_code == 200
        health_resp = client.get(reverse("public:healthz"))
        assert health_resp.status_code == 200
        assert health_resp.json()["status"] == "ok"

    def test_superadmin_invisibility_and_seed_demo_reset(self, client):
        from django.core.management import call_command

        call_command("seed_demo_data", "--reset")

        superadmin = User.objects.get(is_superuser=True)
        assert superadmin.email == "superadmin@commongrounds.local"
        assert superadmin.profile.public_profile_visibility is False
        resident = User.objects.get(email="resident@commongrounds.local")
        mod = User.objects.get(email="moderator@commongrounds.local")
        municipal = User.objects.get(email="municipal@commongrounds.local")
        assert municipal.is_municipal_representative is True
        assert User.objects.get(email="steward@commongrounds.local").is_verified_expert is True
        assert User.objects.get(email="student@commongrounds.local").is_verified_volunteer is True
        assert ModeratorApplication.objects.filter(status=ModeratorApplication.Status.PENDING).count() >= 2
        assert ImpactReceipt.objects.exists()

        # SuperAdmin must be unreachable/invisible to citizens and moderators
        for actor in (resident, mod):
            client.force_login(actor)
            assert client.get(reverse("accounts:member_detail", kwargs={"user_id": superadmin.id})).status_code == 404
            discover_html = client.get(reverse("accounts:discover_people")).content.decode()
            assert superadmin.get_public_name() not in discover_html
            search_html = client.get(reverse("public:search") + f"?q={superadmin.display_name}").content.decode()
            assert superadmin.email not in search_html

    def test_badges_prominent_flags_nav_and_onboarding_tour(self, client, resident_user, moderator_user, sample_category, sample_locality):
        # 1. Verified badges render emblem icons without written text pills
        from django.template.loader import render_to_string

        VerificationRequest.objects.create(
            user=resident_user,
            badge_type="expert",
            domain_summary="Urban Hydrology",
            credential_notes="Licensed hydrology specialist.",
            status=VerificationRequest.Status.APPROVED,
        )
        badge_html = render_to_string(
            "accounts/partials/user_badges.html",
            {"target_user": resident_user, "compact": False},
        )
        assert "badges/expert.png" in badge_html
        assert "w-8 h-8" in badge_html
        assert "<span>Verified Expert</span>" not in badge_html

        # 2. Moderators get top-level Safety flags link + live open flags count & filters
        post = Post.objects.create(
            author=resident_user,
            title="Storm Drain Blockage Alert",
            content="Please inspect blocked inlet before rain.",
            category=sample_category,
            locality=sample_locality,
        )
        ContentFlag.objects.create(
            reporter=resident_user,
            target_type=ContentFlag.TargetType.POST,
            target_id=str(post.id),
            reason=ContentFlag.Reason.SPAM,
            details="Flagged during test check.",
        )
        client.force_login(moderator_user)
        home_html = client.get(reverse("accounts:home")).content.decode()
        flags_url = reverse("moderation:flags_queue")
        assert flags_url in home_html
        assert "Safety flags (1)" in home_html
        flags_open_html = client.get(flags_url + "?status=open").content.decode()
        assert "Storm Drain Blockage Alert" in flags_open_html
        assert "View full content" in flags_open_html
        assert client.get(flags_url + "?status=closed").status_code == 200

        # 2b. Unified profile buttons & discover cleanup + feed declutter & steward badges
        discover_html = client.get(reverse("accounts:discover_people")).content.decode()
        assert "Active in community" not in discover_html
        assert "btn-warm" in discover_html
        member_html = client.get(reverse("accounts:member_detail", kwargs={"user_id": resident_user.id})).content.decode()
        assert "cg-btn-quiet" in member_html
        assert "btn-warm" in member_html
        feed_html = client.get(reverse("public:feed")).content.decode()
        assert "hub-search-input" not in feed_html
        assert "Neighbourhood radar" in feed_html
        assert "badges/expert.png" in feed_html

        # 3. New signup launches onboarding tour once then consumes flag
        client.logout()
        signup_resp = client.post(reverse("accounts:signup"), {
            "email": "newneighbor@example.com",
            "display_name": "New Neighbor",
            "password": "CivicPassword123!",
            "password_confirm": "CivicPassword123!",
        })
        assert signup_resp.status_code == 302
        first_home = client.get(reverse("accounts:home")).content.decode()
        assert "cgOnboardingTour(true)" in first_home
        second_home = client.get(reverse("accounts:home")).content.decode()
        assert "cgOnboardingTour(false)" in second_home


