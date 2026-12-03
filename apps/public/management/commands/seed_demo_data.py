import os
from datetime import timedelta
from io import BytesIO
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image

from apps.accounts.avatars import randomized_avatar
from apps.accounts.models import (
    Language,
    ModeratorApplication,
    Notification,
    Skill,
    User,
    UserFollow,
    UserRole,
    UserSkill,
    VerificationRequest,
)
from apps.authorities.models import (
    Authority,
    AuthorityCase,
    AuthorityDocument,
    AuthorityProgress,
    AuthorityRepresentative,
    AuthorityResponse,
    Department,
    InstitutionJurisdiction,
)
from apps.challenges.models import (
    Challenge,
    ChallengeNeed,
    ChallengeSource,
    ChallengeUpdate,
    Milestone,
    OutcomeReport,
)
from apps.collaboration.models import (
    Comment,
    CommentUpvote,
    DiscussionThread,
    SolutionProposal,
    Team,
    TeamMembership,
    TeamTask,
)
from apps.geography.models import Locality
from apps.impact.models import (
    CommunityReview,
    CompletionEvidence,
    CompletionSubmission,
    CompletionVerification,
    ImpactReceipt,
)
from apps.initiatives.models import Initiative, InitiativeUpdate
from apps.moderation.models import (
    AuditEvent,
    ContentFlag,
    ModerationAction,
    ModerationCase,
    ModerationWorkUpdate,
    ReportAppeal,
)
from apps.reports.models import (
    ProblemReport,
    ProblemReportAddendum,
    ReportFolder,
    ReportFolderItem,
)
from apps.reports.services import submit_report
from apps.social.models import (
    Community,
    CommunityMembership,
    Post,
    PostBookmark,
    PostComment,
    PostReaction,
)
from apps.taxonomy.models import Category, Tag


def _collect_local_scene_urls():
    """Gather all unique local WebP/PNG showcase images added in static/."""
    urls = []
    seen = set()
    for rel_dir in (("static", "images", "marketing"), ("static", "dist", "images")):
        folder = os.path.join(settings.BASE_DIR, *rel_dir)
        url_prefix = "/" + "/".join(rel_dir)
        if not os.path.isdir(folder):
            continue
        for fname in sorted(os.listdir(folder)):
            if fname.lower().endswith((".webp", ".jpg", ".jpeg", ".png")) and fname not in seen:
                seen.add(fname)
                urls.append(f"{url_prefix}/{fname}")
    return urls or ["/static/images/commongroundslogo.png"]


def _make_sample_image_bytes(color_rgb, filename):
    img = Image.new("RGB", (640, 360), color_rgb)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=82)
    return ContentFile(buf.getvalue(), name=filename)


class Command(BaseCommand):
    help = "Clears and populates the Common Grounds database with complete IFA v2.0 showcase data."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing records across all domain apps before seeding.",
        )

    def _clear_database(self):
        self.stdout.write("Clearing existing database records...")
        for model in (
            ImpactReceipt,
            CommunityReview,
            CompletionVerification,
            CompletionEvidence,
            CompletionSubmission,
            AuthorityDocument,
            AuthorityProgress,
            AuthorityResponse,
            AuthorityCase,
            AuthorityRepresentative,
            Department,
            InstitutionJurisdiction,
            Authority,
            ContentFlag,
            ModerationWorkUpdate,
            ReportAppeal,
            ModerationAction,
            ModerationCase,
            AuditEvent,
            PostBookmark,
            PostReaction,
            PostComment,
            Post,
            CommunityMembership,
            Community,
            CommentUpvote,
            Comment,
            DiscussionThread,
            TeamTask,
            TeamMembership,
            Team,
            SolutionProposal,
            InitiativeUpdate,
            Initiative,
            OutcomeReport,
            ChallengeUpdate,
            Milestone,
            ChallengeNeed,
            ChallengeSource,
            Challenge,
            ReportFolderItem,
            ReportFolder,
            ProblemReportAddendum,
            ProblemReport,
            ModeratorApplication,
            VerificationRequest,
            UserSkill,
            UserRole,
            UserFollow,
            Notification,
            Category,
            Tag,
            Locality,
            Skill,
            Language,
            User,
        ):
            model.objects.all().delete()

    @transaction.atomic
    def handle(self, *args, **options):
        if options.get("reset"):
            self._clear_database()

        self.stdout.write("Seeding Common Grounds database...")
        scene_urls = _collect_local_scene_urls()
        now = timezone.now()

        def pick_img(idx):
            return scene_urls[idx % len(scene_urls)]

        # ------------------------------------------------------------------
        # 1. Geography Hierarchy (with coordinates)
        # ------------------------------------------------------------------
        country, _ = Locality.objects.get_or_create(
            name="India",
            locality_type=Locality.LocalityType.COUNTRY,
            defaults={"description": "National jurisdiction", "latitude": 20.593684, "longitude": 78.962880},
        )
        state, _ = Locality.objects.get_or_create(
            name="Delhi NCR",
            locality_type=Locality.LocalityType.STATE,
            parent=country,
            defaults={"latitude": 28.613939, "longitude": 77.209021},
        )
        city, _ = Locality.objects.get_or_create(
            name="New Delhi",
            locality_type=Locality.LocalityType.CITY,
            parent=state,
            defaults={"latitude": 28.613939, "longitude": 77.209021},
        )
        ward, _ = Locality.objects.get_or_create(
            name="South Delhi Ward 14",
            locality_type=Locality.LocalityType.WARD,
            parent=city,
            defaults={"latitude": 28.553500, "longitude": 77.194200},
        )
        locality_hk, _ = Locality.objects.get_or_create(
            name="Hauz Khas & Deer Park Area",
            locality_type=Locality.LocalityType.NEIGHBOURHOOD,
            parent=ward,
            defaults={
                "description": "Residential neighbourhood and public park perimeter",
                "latitude": 28.553500,
                "longitude": 77.194200,
            },
        )
        locality_gp, _ = Locality.objects.get_or_create(
            name="Green Park Extension",
            locality_type=Locality.LocalityType.NEIGHBOURHOOD,
            parent=ward,
            defaults={
                "description": "Market street, stormwater culvert corridor, and residential blocks",
                "latitude": 28.559200,
                "longitude": 77.206500,
            },
        )

        # ------------------------------------------------------------------
        # 2. Categories, Tags, Skills & Languages
        # ------------------------------------------------------------------
        env_cat, _ = Category.objects.get_or_create(name="Environment & Greenery", defaults={"order": 1})
        infra_cat, _ = Category.objects.get_or_create(name="Public Infrastructure & Lighting", defaults={"order": 2})
        edu_cat, _ = Category.objects.get_or_create(name="Education & Skill Sharing", defaults={"order": 3})
        access_cat, _ = Category.objects.get_or_create(name="Accessibility & Safe Spaces", defaults={"order": 4})
        health_cat, _ = Category.objects.get_or_create(name="Community Health & Hygiene", defaults={"order": 5})

        tag_monsoon, _ = Tag.objects.get_or_create(name="Monsoon Readiness")
        tag_walkable, _ = Tag.objects.get_or_create(name="Walkability")
        tag_water, _ = Tag.objects.get_or_create(name="Urban Water")

        skill_res, _ = Skill.objects.get_or_create(name="Field Research & Surveys")
        skill_eng, _ = Skill.objects.get_or_create(name="Electrical / Renewable Engineering")
        skill_hydro, _ = Skill.objects.get_or_create(name="Urban Hydrology & Drainage")
        skill_out, _ = Skill.objects.get_or_create(name="Community Outreach & Organizing")
        skill_data, _ = Skill.objects.get_or_create(name="Data Analysis & Documentation")
        skill_access, _ = Skill.objects.get_or_create(name="Universal Design & Accessibility Audits")

        Language.objects.get_or_create(name="English", code="en")
        Language.objects.get_or_create(name="Hindi", code="hi")

        # ------------------------------------------------------------------
        # 3. Diverse Users & Roles
        # ------------------------------------------------------------------
        def make_user(email, display_name, bio, loc, skills, *, is_mod=False, is_staff=False, is_super=False, public=True):
            user, _ = User.objects.get_or_create(
                email=email,
                defaults={
                    "display_name": display_name,
                    "is_moderator": is_mod,
                    "is_staff": is_staff,
                    "is_superuser": is_super,
                    "is_active": True,
                },
            )
            user.display_name = display_name
            user.is_moderator = is_mod
            user.is_staff = is_staff
            user.is_superuser = is_super
            user.is_active = True
            user.set_password("pass1234")
            user.save()

            profile = user.profile
            profile.locality = loc
            profile.bio = bio
            profile.public_profile_visibility = public
            profile.avatar_style, profile.avatar_seed = randomized_avatar()
            profile.save()
            if skills:
                profile.skills.set(skills)
            return user

        # Invisible SuperAdmin (unreachable/invisible to rest of platform)
        superadmin_email = (os.environ.get("SUPERADMIN_EMAIL") or "superadmin@commongrounds.local").strip().lower()
        superadmin_pw = os.environ.get("SUPERADMIN_PASSWORD") or "pass1234"
        superadmin = make_user(
            superadmin_email,
            "Root Governance Admin",
            "",
            None,
            [],
            is_mod=True,
            is_staff=True,
            is_super=True,
            public=False,
        )
        superadmin.set_password(superadmin_pw)
        superadmin.save()
        UserRole.objects.get_or_create(user=superadmin, role=UserRole.Role.ADMIN)

        # Moderators
        moderator = make_user(
            "moderator@commongrounds.local",
            "Amina Khan",
            "Lead civic moderator verifying neighbourhood observations and coordinating municipal handoffs.",
            locality_hk,
            [skill_out, skill_res],
            is_mod=True,
            is_staff=True,
        )
        reviewer = make_user(
            "reviewer@commongrounds.local",
            "Vikram Mehta",
            "Independent appeals & completion verification moderator safeguarding evidence quality.",
            locality_gp,
            [skill_data, skill_out],
            is_mod=True,
            is_staff=True,
        )
        UserRole.objects.get_or_create(user=moderator, role=UserRole.Role.MODERATOR, defaults={"granted_by": superadmin})
        UserRole.objects.get_or_create(user=reviewer, role=UserRole.Role.MODERATOR, defaults={"granted_by": superadmin})

        # Verified Experts
        steward = make_user(
            "steward@commongrounds.local",
            "Dr. Rajesh Verma",
            "Renewable & electrical engineer helping neighbourhoods pilot solar pathway lighting.",
            locality_hk,
            [skill_eng, skill_data],
        )
        hydrologist = make_user(
            "hydrology@commongrounds.local",
            "Dr. Kavita Rao",
            "Urban hydrologist mapping stormwater drainage bottlenecks and permeable recharge zones.",
            locality_gp,
            [skill_hydro, skill_data],
        )

        # Verified Volunteers
        student_user = make_user(
            "student@commongrounds.local",
            "Tanya Joshi",
            "Environmental science researcher & volunteer lead conducting citizen water testing.",
            locality_hk,
            [skill_res, skill_data],
        )
        volunteer_access = make_user(
            "volunteer@commongrounds.local",
            "Rohan Kulkarni",
            "Civic volunteer documenting step-free footpath audits and tactile paving gaps.",
            locality_gp,
            [skill_access, skill_out],
        )

        # Basic / General Citizens
        resident = make_user(
            "resident@commongrounds.local",
            "Priya Sharma",
            "Evening walker and resident organizer keeping our parks safe and clean.",
            locality_hk,
            [skill_out],
        )
        neighbour = make_user(
            "neighbour@commongrounds.local",
            "Arjun Nair",
            "Daily cyclist & local resident reporting street hazards and helping weekend clean-ups.",
            locality_gp,
            [skill_res],
        )

        # Municipal Representative
        municipal_user = make_user(
            "municipal@commongrounds.local",
            "Er. Suresh Bansal",
            "Assistant Executive Engineer, Municipal Corporation of South Delhi (Ward 14).",
            ward,
            [skill_hydro, skill_eng],
        )

        for u in (resident, neighbour, municipal_user, steward, hydrologist, student_user, volunteer_access):
            UserRole.objects.get_or_create(user=u, role=UserRole.Role.GENERAL)

        # Verified Badges & Verified Skills
        VerificationRequest.objects.create(
            user=steward,
            badge_type=VerificationRequest.BadgeType.EXPERT,
            domain_summary="Solar & Electrical Infrastructure",
            credential_notes="PhD in Electrical Systems; 14 years municipal streetlighting audits.",
            status=VerificationRequest.Status.APPROVED,
            reviewed_by=superadmin,
            review_notes="Credentials verified.",
            reviewed_at=now - timedelta(days=12),
        )
        VerificationRequest.objects.create(
            user=hydrologist,
            badge_type=VerificationRequest.BadgeType.EXPERT,
            domain_summary="Urban Hydrology & Stormwater Engineering",
            credential_notes="Lead consultant on South Delhi stormwater basin rehabilitation.",
            status=VerificationRequest.Status.APPROVED,
            reviewed_by=superadmin,
            review_notes="Academic and field license verified.",
            reviewed_at=now - timedelta(days=10),
        )
        VerificationRequest.objects.create(
            user=student_user,
            badge_type=VerificationRequest.BadgeType.VOLUNTEER,
            domain_summary="Citizen Water Quality & Park Stewardship",
            credential_notes="Coordinated 18 monthly park trail audits and runoff testing drives.",
            status=VerificationRequest.Status.APPROVED,
            reviewed_by=superadmin,
            review_notes="Verified community volunteer track record.",
            reviewed_at=now - timedelta(days=8),
        )
        VerificationRequest.objects.create(
            user=volunteer_access,
            badge_type=VerificationRequest.BadgeType.VOLUNTEER,
            domain_summary="Walkability & Universal Accessibility Audits",
            credential_notes="Completed 25 Ward 14 curb-ramp accessibility checklists.",
            status=VerificationRequest.Status.APPROVED,
            reviewed_by=superadmin,
            review_notes="Approved volunteer badge.",
            reviewed_at=now - timedelta(days=6),
        )
        # Pending Verification Request (for SuperAdmin queue!)
        VerificationRequest.objects.create(
            user=neighbour,
            badge_type=VerificationRequest.BadgeType.VOLUNTEER,
            domain_summary="Cycling Safety & Ward Patrol Volunteer",
            credential_notes="Participated in 6 community walkability surveys across Green Park.",
            status=VerificationRequest.Status.PENDING,
        )

        UserSkill.objects.create(user=steward, skill=skill_eng, is_verified=True, verified_by=superadmin, verified_at=now)
        UserSkill.objects.create(user=hydrologist, skill=skill_hydro, is_verified=True, verified_by=superadmin, verified_at=now)
        UserSkill.objects.create(user=student_user, skill=skill_res, is_verified=True, verified_by=superadmin, verified_at=now)
        UserSkill.objects.create(user=volunteer_access, skill=skill_access, is_verified=True, verified_by=superadmin, verified_at=now)

        # Pending Moderator Applications (for SuperAdmin queue!)
        ModeratorApplication.objects.create(
            user=neighbour,
            locality=locality_gp,
            motivation="Green Park sees frequent drainage & market waste issues that need timely local verification.",
            experience="Hosted 4 resident coordination calls with RWA block leads.",
            status=ModeratorApplication.Status.PENDING,
        )
        ModeratorApplication.objects.create(
            user=student_user,
            locality=locality_hk,
            motivation="Already verify local stream observations and want to help group duplicate park reports.",
            experience="2 years as campus civic club coordinator.",
            status=ModeratorApplication.Status.PENDING,
        )

        # ------------------------------------------------------------------
        # 4. Municipal Corporation, Departments & Verified Representative
        # ------------------------------------------------------------------
        authority = Authority.objects.create(
            name="Municipal Corporation of South Delhi (SDMC)",
            institution_type=Authority.InstitutionType.MUNICIPAL_CORP,
            jurisdiction="South Delhi Ward 14 — Hauz Khas & Green Park",
            address="Civic Centre Annex, Green Park Main Road, New Delhi",
            locality=ward,
            website="https://mcdonline.nic.in/",
            verification_status=Authority.VerificationStatus.VERIFIED,
            verification_notes="Official municipal engineering wing onboarded for civic escalation.",
            verified_by=superadmin,
            verified_at=now - timedelta(days=20),
        )
        InstitutionJurisdiction.objects.create(authority=authority, locality=ward)
        InstitutionJurisdiction.objects.create(authority=authority, locality=locality_hk)
        InstitutionJurisdiction.objects.create(authority=authority, locality=locality_gp)

        dept_drain = Department.objects.create(
            authority=authority,
            name="Stormwater & Drainage Division",
            responsibility="Culvert desilting, rainwater drains, and flood mitigation works.",
        )
        dept_light = Department.objects.create(
            authority=authority,
            name="Street Lighting & Electrical Wing",
            responsibility="Park perimeter luminaires, feeder pillar repair, and pedestrian lighting.",
        )
        Department.objects.create(
            authority=authority,
            name="Sanitation & Civic Upkeep Wing",
            responsibility="Public waste transfer bins, sweeping schedules, and footbridge safety.",
        )

        rep_suresh = AuthorityRepresentative.objects.create(
            authority=authority,
            department=dept_drain,
            user=municipal_user,
            title="Assistant Executive Engineer (Ward 14)",
            is_active=True,
            verification_status=AuthorityRepresentative.VerificationStatus.VERIFIED,
            verified_by=superadmin,
            verified_at=now - timedelta(days=15),
        )
        rep_suresh.jurisdictions.set([ward, locality_hk, locality_gp])
        UserRole.objects.get_or_create(user=municipal_user, role=UserRole.Role.MUNICIPAL_REP, defaults={"granted_by": superadmin})

        # ------------------------------------------------------------------
        # 5. Problem Reports (Public Accepted, Linked, Pending Review, Declined + Appeal)
        # ------------------------------------------------------------------
        report_light = submit_report(
            ProblemReport(
                title="Dark Stretches Along Hauz Khas Deer Park West Perimeter",
                description="Three LED poles near Gate 2 have remained dark for over six weeks, making evening commutes unsafe for walkers and students.",
                category=infra_cat,
                locality=locality_hk,
                affected_group="Evening walkers, elders, and students",
                recurrence=ProblemReport.Recurrence.CONTINUOUS,
                approximate_location="Deer Park Gate 2 to fitness corner",
                latitude=28.5535,
                longitude=77.1942,
                has_map_pin=True,
                image_url=pick_img(0),
            ),
            submitted_by=resident,
        )
        report_light.status = ProblemReport.Status.ACCEPTED
        report_light.resolution_status = ProblemReport.ResolutionStatus.IN_PROGRESS
        report_light.reviewed_at = now - timedelta(days=9)
        report_light.tags.add(tag_walkable)
        report_light.save()
        ProblemReportAddendum.objects.create(
            problem_report=report_light,
            author=resident,
            content="Junction box door near the second pole appears rusted open.",
        )
        mcase_light = report_light.moderation_cases.first()
        mcase_light.status = ModerationCase.Status.RESOLVED
        mcase_light.assigned_moderator = moderator
        mcase_light.closed_at = now - timedelta(days=9)
        mcase_light.save()
        ModerationAction.objects.create(
            case=mcase_light,
            moderator=moderator,
            action="accept",
            reason="Verified evening lux shortfall during joint volunteer check.",
            before_state="submitted",
            after_state="accepted",
        )

        # Escalated Report 1 -> AuthorityCase In Progress
        report_drain = submit_report(
            ProblemReport(
                title="Blocked Stormwater Culvert Near Green Park Gate 3",
                description="Silt and construction gravel completely choked the arterial drain outlet, causing knee-deep waterlogging after light showers.",
                category=env_cat,
                locality=locality_gp,
                affected_group="Daily commuters and ground-floor shopkeepers",
                recurrence=ProblemReport.Recurrence.RECURRING,
                approximate_location="Green Park Market Gate 3 corner",
                latitude=28.5594,
                longitude=77.2061,
                has_map_pin=True,
                image_url=pick_img(1),
            ),
            submitted_by=neighbour,
        )
        report_drain.status = ProblemReport.Status.ACCEPTED
        report_drain.resolution_status = ProblemReport.ResolutionStatus.IN_PROGRESS
        report_drain.reviewed_at = now - timedelta(days=6)
        report_drain.tags.add(tag_monsoon, tag_water)
        report_drain.save()
        mcase_drain = report_drain.moderation_cases.first()
        mcase_drain.status = ModerationCase.Status.ESCALATED
        mcase_drain.assigned_moderator = moderator
        mcase_drain.save()
        ModerationAction.objects.create(
            case=mcase_drain,
            moderator=moderator,
            action="escalate_authority",
            reason="Requires jetting truck clearance by SDMC Stormwater & Drainage Division.",
            before_state="submitted",
            after_state="accepted",
        )

        # Escalated Report 2 -> Completed & Verified Impact Receipt!
        report_bridge = submit_report(
            ProblemReport(
                title="Broken Footbridge Plank & Railing Across Ward 14 Drain",
                description="Loose steel grating and missing handrail segment on the pedestrian crossing used by school children every morning.",
                category=access_cat,
                locality=locality_hk,
                affected_group="School children and senior citizens",
                recurrence=ProblemReport.Recurrence.CONTINUOUS,
                approximate_location="Nallah footbridge behind Block C",
                latitude=28.5548,
                longitude=77.1981,
                has_map_pin=True,
                image_url=pick_img(2),
            ),
            submitted_by=volunteer_access,
        )
        report_bridge.status = ProblemReport.Status.ACCEPTED
        report_bridge.resolution_status = ProblemReport.ResolutionStatus.RESOLVED
        report_bridge.reviewed_at = now - timedelta(days=14)
        report_bridge.tags.add(tag_walkable)
        report_bridge.save()
        mcase_bridge = report_bridge.moderation_cases.first()
        mcase_bridge.status = ModerationCase.Status.RESOLVED
        mcase_bridge.assigned_moderator = moderator
        mcase_bridge.closed_at = now - timedelta(days=4)
        mcase_bridge.save()

        # Escalated Report 3 -> Completion Submitted & Republished for Citizen Re-Verification!
        report_bin = submit_report(
            ProblemReport(
                title="Damaged Composting & Market Waste Transfer Enclosure",
                description="Broken side gate lets stray cattle scatter wet market waste onto the pedestrian footpath.",
                category=health_cat,
                locality=locality_gp,
                affected_group="Market shoppers and sanitation workers",
                recurrence=ProblemReport.Recurrence.CONTINUOUS,
                approximate_location="Block B Market lane",
                latitude=28.5601,
                longitude=77.2073,
                has_map_pin=True,
                image_url=pick_img(3),
            ),
            submitted_by=resident,
        )
        report_bin.status = ProblemReport.Status.ACCEPTED
        report_bin.resolution_status = ProblemReport.ResolutionStatus.COMMUNITY_REVIEW
        report_bin.reviewed_at = now - timedelta(days=5)
        report_bin.save()
        mcase_bin = report_bin.moderation_cases.first()
        mcase_bin.status = ModerationCase.Status.ESCALATED
        mcase_bin.assigned_moderator = moderator
        mcase_bin.save()

        # Report Folder grouping two drainage/water observations
        report_puddle = submit_report(
            ProblemReport(
                title="Standing Rainwater Pool Blocking Bus Stop Shelter",
                description="Clogged kerb inlet leaves stagnant puddle right where elderly commuters board buses.",
                category=env_cat,
                locality=locality_gp,
                affected_group="Bus commuters",
                recurrence=ProblemReport.Recurrence.RECURRING,
                approximate_location="Aurobindo Marg Bus Shelter",
                latitude=28.5582,
                longitude=77.2054,
                has_map_pin=True,
                image_url=pick_img(4),
            ),
            submitted_by=student_user,
        )
        report_puddle.status = ProblemReport.Status.ACCEPTED
        report_puddle.save()
        folder = ReportFolder.objects.create(
            name="Green Park Stormwater & Kerb Inlets",
            summary="Clustered drainage bottlenecks along Green Park Market and Aurobindo Marg.",
            created_by=moderator,
        )
        folder.reports.add(report_drain, report_puddle)
        ReportFolderItem.objects.create(folder=folder, problem_report=report_drain, added_by=moderator)
        ReportFolderItem.objects.create(folder=folder, problem_report=report_puddle, added_by=moderator)

        # Open Pending Report in Moderation Queue (so moderators have live work!)
        submit_report(
            ProblemReport(
                title="Faded Zebra Crossing & Missing Tactile Paving at School Gate",
                description="School zone crosswalk markings have worn off completely and tactile pavers are broken near the eastern corner.",
                category=access_cat,
                locality=locality_hk,
                affected_group="Primary school students and visually impaired pedestrians",
                recurrence=ProblemReport.Recurrence.CONTINUOUS,
                approximate_location="Sarvodaya Vidyalaya East Gate",
                latitude=28.5522,
                longitude=77.1955,
                has_map_pin=True,
                image_url=pick_img(5),
            ),
            submitted_by=neighbour,
        )

        # Declined Report with Pending Appeal (so Appeals Queue has real data!)
        report_declined = submit_report(
            ProblemReport(
                title="Request to Prune Private Courtyard Tree Overhang",
                description="Branches inside private gated apartment courtyard need trimming.",
                category=env_cat,
                locality=locality_hk,
                affected_group="Residents",
                recurrence=ProblemReport.Recurrence.ONE_TIME,
                approximate_location="Block K courtyard",
            ),
            submitted_by=neighbour,
        )
        report_declined.status = ProblemReport.Status.DECLINED
        report_declined.decline_reason = "Private society maintenance falls outside public municipal space."
        report_declined.reviewed_at = now - timedelta(days=2)
        report_declined.save()
        mcase_dec = report_declined.moderation_cases.first()
        mcase_dec.status = ModerationCase.Status.RESOLVED
        mcase_dec.assigned_moderator = moderator
        mcase_dec.save()
        ReportAppeal.objects.create(
            report=report_declined,
            appellant=neighbour,
            reason="Two upper branches hang directly over the public municipal footpath and block the streetlamp beam.",
            status=ReportAppeal.Status.PENDING,
        )

        # ------------------------------------------------------------------
        # 6. Authority Cases, Progress, Official Docs, Completion & Impact Receipt
        # ------------------------------------------------------------------
        acase_drain = AuthorityCase.objects.create(
            problem_report=report_drain,
            authority=authority,
            department=dept_drain,
            locality=locality_gp,
            created_by=moderator,
            assigned_rep=rep_suresh,
            status=AuthorityCase.Status.IN_PROGRESS,
            priority=AuthorityCase.Priority.HIGH,
            escalation_reason="Severe stormwater chokepoint causing road flooding near Market Gate 3.",
            proposed_action_plan="Desilting truck deployment + silt trap grate replacement within 5 days.",
        )
        AuthorityProgress.objects.create(
            authority_case=acase_drain,
            representative=rep_suresh,
            status=AuthorityCase.Status.ACKNOWLEDGED,
            progress_description="Case acknowledged by Ward 14 Engineering Cell; junior engineer inspected inlet.",
        )
        AuthorityProgress.objects.create(
            authority_case=acase_drain,
            representative=rep_suresh,
            status=AuthorityCase.Status.IN_PROGRESS,
            progress_description="Desilting jetting crew cleared primary silt chamber; awaiting replacement cast-iron grating.",
        )
        AuthorityResponse.objects.create(
            authority_case=acase_drain,
            authority=authority,
            representative=rep_suresh,
            response_type=AuthorityResponse.ResponseType.COMMITMENT,
            content="SDMC Stormwater Wing commits to completing the culvert grate installation before this weekend.",
        )
        AuthorityDocument.objects.create(
            authority_case=acase_drain,
            uploaded_by=municipal_user,
            file=ContentFile(b"SDMC Work Order #WD14-2026-089: Culvert Desilting & Grating", name="work_order_wd14_089.txt"),
            document_type=AuthorityDocument.DocumentType.WORK_ORDER,
            description="Signed Ward 14 Work Order #089",
            is_public=True,
        )

        # Case 2 -> Resolved -> CompletionSubmission -> Republished Post -> ImpactReceipt!
        acase_bridge = AuthorityCase.objects.create(
            problem_report=report_bridge,
            authority=authority,
            department=dept_drain,
            locality=locality_hk,
            created_by=moderator,
            assigned_rep=rep_suresh,
            status=AuthorityCase.Status.CLOSED,
            priority=AuthorityCase.Priority.URGENT,
            escalation_reason="Hazardous missing footbridge plank along children's school walk path.",
            proposed_action_plan="Fabricate anti-slip checker plate and weld tubular safety rail.",
        )
        AuthorityProgress.objects.create(
            authority_case=acase_bridge,
            representative=rep_suresh,
            status=AuthorityCase.Status.COMPLETION_SUBMITTED,
            progress_description="Welded galvanized checker-plate deck and painted yellow safety handrail.",
        )
        repub_bridge_post = Post.objects.create(
            author=moderator,
            post_type=Post.PostType.UPDATE,
            title="Completion Evidence: Ward 14 Pedestrian Footbridge Repaired",
            content="SDMC engineering team welded the anti-slip footbridge deck and restored the handrail. Citizens confirmed safe passage during morning walk checks.",
            locality=locality_hk,
            category=access_cat,
            image_url=pick_img(6),
            visibility=Post.Visibility.PUBLIC,
            is_republication=True,
        )
        sub_bridge = CompletionSubmission.objects.create(
            authority_case=acase_bridge,
            problem_report=report_bridge,
            submitted_by=municipal_user,
            completion_description="Replaced broken steel plank with 6mm galvanized anti-slip plate and restored 4m safety railing.",
            status=CompletionSubmission.Status.ACCEPTED,
            republished_post=repub_bridge_post,
        )
        CompletionEvidence.objects.create(
            submission=sub_bridge,
            uploaded_by=municipal_user,
            file=_make_sample_image_bytes((34, 139, 94), "footbridge_after_repair.jpg"),
            evidence_type=CompletionEvidence.EvidenceType.AFTER_PHOTO,
            description="Completed anti-slip deck & painted yellow handrail",
        )
        CompletionVerification.objects.create(
            submission=sub_bridge,
            moderator=reviewer,
            decision=CompletionVerification.Decision.ACCEPTED,
            remarks="Independent site inspection & citizen confirmations verified structural stability.",
        )
        CommunityReview.objects.create(
            submission=sub_bridge,
            user=resident,
            feedback_type=CommunityReview.FeedbackType.CONFIRM,
            comment="Walked across with elders this morning — sturdy deck and smooth handrail weld.",
        )
        CommunityReview.objects.create(
            submission=sub_bridge,
            user=volunteer_access,
            feedback_type=CommunityReview.FeedbackType.CONFIRM,
            comment="Verified step-free edge transition and clear clearance width.",
        )
        ImpactReceipt.objects.create(
            problem_report=report_bridge,
            authority_case=acase_bridge,
            completion_submission=sub_bridge,
            verified_by=reviewer,
            summary="Pedestrian footbridge deck and handrail across Block C drain repaired and independently verified by citizens and moderators.",
            impact_metrics={"evidence_count": 1, "community_confirmations": 2, "community_disputes": 0},
        )

        # Case 3 -> Completion Submitted & Republished (open for live citizen Confirm/Dispute + Mod verification!)
        acase_bin = AuthorityCase.objects.create(
            problem_report=report_bin,
            authority=authority,
            department=dept_drain,
            locality=locality_gp,
            created_by=moderator,
            assigned_rep=rep_suresh,
            status=AuthorityCase.Status.COMPLETION_SUBMITTED,
            priority=AuthorityCase.Priority.MEDIUM,
            escalation_reason="Broken enclosure latch causing wet waste scatter.",
            proposed_action_plan="Install spring-loaded steel latch and concrete kerb apron.",
        )
        repub_bin_post = Post.objects.create(
            author=moderator,
            post_type=Post.PostType.UPDATE,
            title="Completion Check Needed: Block B Market Enclosure Latch Repaired",
            content="Municipal crew submitted photos showing a new steel latch on the market enclosure gate. Residents near Green Park: please confirm or dispute on the verification record!",
            locality=locality_gp,
            category=health_cat,
            image_url=pick_img(7),
            visibility=Post.Visibility.PUBLIC,
            is_republication=True,
        )
        sub_bin = CompletionSubmission.objects.create(
            authority_case=acase_bin,
            problem_report=report_bin,
            submitted_by=municipal_user,
            completion_description="Welded heavy-duty spring gate latch and cleaned surrounding paving.",
            status=CompletionSubmission.Status.UNDER_REVIEW,
            republished_post=repub_bin_post,
        )
        CompletionEvidence.objects.create(
            submission=sub_bin,
            uploaded_by=municipal_user,
            file=_make_sample_image_bytes((56, 130, 180), "market_gate_latch_after.jpg"),
            evidence_type=CompletionEvidence.EvidenceType.AFTER_PHOTO,
            description="New latched enclosure gate",
        )
        CommunityReview.objects.create(
            submission=sub_bin,
            user=neighbour,
            feedback_type=CommunityReview.FeedbackType.CONFIRM,
            comment="Gate stayed shut cleanly during evening market hours.",
        )

        # ------------------------------------------------------------------
        # 7. Challenges, Collaboration Teams, Milestones, Proposals & Initiatives
        # ------------------------------------------------------------------
        ch_light = Challenge.objects.create(
            title="Solar & Low-Glare Pathway Lighting for Deer Park West Trail",
            problem_statement="Restore consistent evening lighting across 650m of Deer Park West Trail while minimizing light spill into bird roosts.",
            category=infra_cat,
            locality=locality_hk,
            steward=steward,
            stage=Challenge.Stage.PILOT_ACTIVE,
            priority_severity=4,
            priority_impact=4,
            priority_urgency=4,
            priority_evidence=5,
            priority_reason="Dark trail affects evening walkers and students daily.",
            image_url=pick_img(8),
            latitude=28.5535,
            longitude=77.1942,
            has_map_pin=True,
            is_public=True,
        )
        ChallengeSource.objects.create(
            challenge=ch_light,
            problem_report=report_light,
            relationship_type=ChallengeSource.RelationshipType.LINKED,
            linked_by=moderator,
            relationship_note="Primary field lighting complaint anchored to this community design challenge.",
        )
        need_eng = ChallengeNeed.objects.create(
            challenge=ch_light,
            contribution_type=ChallengeNeed.ContributionType.TECHNICAL,
            title="Solar Wattage & Pole Spacing Audit",
            description="Verify solar battery backup sizing under winter tree canopy.",
            positions_available=2,
            commitment="2-3 hours/week",
            is_open=True,
        )
        need_eng.required_skills.add(skill_eng, skill_res)
        Milestone.objects.create(
            challenge=ch_light,
            title="Baseline Lux Survey Along 14 Poles",
            status=Milestone.Status.COMPLETED,
            completed_at=now - timedelta(days=5),
        )
        m_pilot = Milestone.objects.create(
            challenge=ch_light,
            title="Deploy 3 Shielded Solar Bollard Prototypes",
            target_date=(now + timedelta(days=14)).date(),
        )
        ChallengeUpdate.objects.create(
            challenge=ch_light,
            author=steward,
            title="Evening Lux Readings Completed",
            content="Completed evening lux readings with volunteers; 3 dark zones confirmed below 2 lux.",
            update_type=ChallengeUpdate.UpdateType.MILESTONE,
        )
        SolutionProposal.objects.create(
            challenge=ch_light,
            author=steward,
            title="Warm-Amber 2700K Shielded Solar Bollards",
            approach="Uses downward-baffled warm LEDs to improve pedestrian safety without disturbing park owls.",
            expected_benefits="Reliable pathway illumination for evening walkers and zero upward glare.",
            requirements="3 weatherproof solar bollards, pole anchors, and SDMC electrical sign-off.",
            risks="Winter canopy shading may reduce solar charge capacity without split panel mounts.",
            success_measure="Post-install walker safety survey score >= 4/5 and min 5 lux at ground level.",
            status=SolutionProposal.Status.PILOT_SELECTED,
        )

        team_light = Team.objects.create(
            challenge=ch_light,
            name="Night Walkability & Solar Field Crew",
            description="Engineers and walkers testing lux readings and community feedback.",
            lead=steward,
            capacity=10,
            status=Team.Status.ACTIVE,
        )
        TeamMembership.objects.create(team=team_light, user=steward, role=TeamMembership.Role.LEAD, status=TeamMembership.Status.ACCEPTED)
        TeamMembership.objects.create(team=team_light, user=resident, role=TeamMembership.Role.MEMBER, status=TeamMembership.Status.ACCEPTED)
        TeamMembership.objects.create(team=team_light, user=student_user, role=TeamMembership.Role.MEMBER, status=TeamMembership.Status.ACCEPTED)
        TeamTask.objects.create(
            team=team_light,
            related_milestone=m_pilot,
            title="Collect 20 evening walker safety ratings post-install",
            description="Survey walkers between 7 PM and 8:30 PM at Gate 2.",
            status=TeamTask.Status.IN_PROGRESS,
            priority=TeamTask.Priority.HIGH,
            created_by=steward,
        )

        # Second Challenge -> Stormwater Permeable Verge Pilot
        ch_water = Challenge.objects.create(
            title="Green Park Permeable Bioswale & Drain Grate Retrofit",
            problem_statement="Slow peak monsoon runoff and trap plastic litter before water enters the main Ward 14 culvert.",
            category=env_cat,
            locality=locality_gp,
            steward=hydrologist,
            stage=Challenge.Stage.OPEN_CONTRIBUTIONS,
            priority_severity=4,
            priority_impact=5,
            priority_urgency=4,
            priority_evidence=4,
            image_url=pick_img(9),
            latitude=28.5594,
            longitude=77.2061,
            has_map_pin=True,
            is_public=True,
        )
        ChallengeSource.objects.create(
            challenge=ch_water,
            problem_report=report_puddle,
            relationship_type=ChallengeSource.RelationshipType.TRANSFERRED,
            linked_by=moderator,
            relationship_note="Transferred standing rainwater report into long-term bioswale challenge.",
        )
        need_hydro = ChallengeNeed.objects.create(
            challenge=ch_water,
            contribution_type=ChallengeNeed.ContributionType.RESEARCH,
            title="Map Catchment Flow Direction & Silt Hotspots",
            description="Record slope and grate inlet blockages during pre-monsoon walk.",
        )
        need_hydro.required_skills.add(skill_hydro, skill_res)
        team_water = Team.objects.create(
            challenge=ch_water,
            name="Ward 14 Hydrology Action Circle",
            description="Mapping permeable paving pockets and silt traps.",
            lead=hydrologist,
            capacity=12,
            status=Team.Status.ACTIVE,
        )
        TeamMembership.objects.create(team=team_water, user=hydrologist, role=TeamMembership.Role.LEAD, status=TeamMembership.Status.ACCEPTED)
        TeamMembership.objects.create(team=team_water, user=neighbour, role=TeamMembership.Role.MEMBER, status=TeamMembership.Status.ACCEPTED)

        # Third Challenge -> Accessibility Curb Ramps
        ch_access = Challenge.objects.create(
            title="Step-Free Footpath Curb Ramps Across Hauz Khas & Green Park",
            problem_statement="Design tactile, wheelchair-friendly kerb transitions at 8 high-footfall school and clinic crossings.",
            category=access_cat,
            locality=locality_hk,
            steward=volunteer_access,
            stage=Challenge.Stage.TEAM_FORMATION,
            priority_severity=3,
            priority_impact=4,
            priority_urgency=3,
            priority_evidence=4,
            image_url=pick_img(10),
            latitude=28.5542,
            longitude=77.1970,
            has_map_pin=True,
            is_public=True,
        )
        AuthorityResponse.objects.create(
            challenge=ch_light,
            authority=authority,
            representative=rep_suresh,
            response_type=AuthorityResponse.ResponseType.ACKNOWLEDGEMENT,
            content="Electrical wing reviewed the 2700K solar bollard proposal and agreed to inspect pole foundations next Tuesday.",
        )

        # Discussion Threads & Comment Upvotes
        thread1 = DiscussionThread.objects.create(
            challenge=ch_light,
            title="Comparing 2700K vs 3000K Solar Luminaires Under Dense Banyan Canopy",
            description="Let's share field measurements on charging recovery after cloudy afternoons.",
            created_by=steward,
        )
        c1 = Comment.objects.create(
            thread=thread1,
            author=student_user,
            content="Our afternoon shade readings show Pole #4 receives only 3.2 hours of direct winter sun — split panel mounting helps.",
        )
        c1.upvotes.add(steward, resident)
        CommentUpvote.objects.create(comment=c1, user=steward)
        CommentUpvote.objects.create(comment=c1, user=resident)

        thread2 = DiscussionThread.objects.create(
            challenge=ch_water,
            title="Open Neighbourhood Thread: Preparing Ward 14 Drains Before Monsoon",
            description="Share photos and locations of choked kerb inlets or missing manhole covers in Green Park.",
            created_by=hydrologist,
        )
        Comment.objects.create(
            thread=thread2,
            author=neighbour,
            content="Uploaded coordinates for Block B market inlet and bus shelter.",
        )

        # Initiative
        init = Initiative.objects.create(
            challenge=ch_light,
            title="Ward 14 Night Walkability & Clean Drainage Observatory",
            purpose="Joint resident-expert program turning neighbourhood audits into verified municipal improvements.",
            intended_outcome="Well-lit park trails and flood-free pedestrian walkways verified by residents.",
            lead=steward,
            created_by=steward,
            status=Initiative.Status.ACTIVE,
            result_summary="Baseline evening lux survey finished and 3 pilot poles queued.",
        )
        InitiativeUpdate.objects.create(
            initiative=init,
            author=steward,
            title="Pilot Lighting Inspection Scheduled",
            content="Submitted joint site inspection findings alongside SDMC electrical wing.",
            new_status=Initiative.Status.ACTIVE,
        )

        # ------------------------------------------------------------------
        # 8. Communities, Diverse Community Feed Posts, Reactions & Bookmarks
        # ------------------------------------------------------------------
        comm_park = Community.objects.create(
            name="Hauz Khas & Deer Park Care",
            description="Morning walkers, ecologists, and neighbours keeping trails safe, lit, and litter-free.",
            category=env_cat,
            locality=locality_hk,
            created_by=resident,
        )
        comm_water = Community.objects.create(
            name="South Delhi Urban Water Watch",
            description="Citizens and hydrologists tracking stormwater drains, rainwater harvesting, and park lakes.",
            category=env_cat,
            locality=locality_gp,
            created_by=hydrologist,
        )
        comm_access = Community.objects.create(
            name="Safe & Accessible Streets Forum",
            description="Audit group mapping curb ramps, zebra crossings, and school-zone safety.",
            category=access_cat,
            locality=ward,
            created_by=volunteer_access,
        )

        for com, creator, members in (
            (comm_park, resident, [steward, student_user, moderator, volunteer_access]),
            (comm_water, hydrologist, [student_user, neighbour, resident]),
            (comm_access, volunteer_access, [resident, neighbour, steward]),
        ):
            CommunityMembership.objects.create(community=com, user=creator, role=CommunityMembership.Role.ADMIN)
            for m in members:
                CommunityMembership.objects.get_or_create(community=com, user=m)

        feed_posts_spec = [
            (student_user, Post.PostType.OBSERVATION, "Cloudy stormwater runoff noticed near southern park drain",
             "Captured samples at 6:15 PM; pH reads slightly alkaline (8.1). Anyone near Gate 2 able to check upstream?",
             env_cat, locality_hk, comm_park, 11, True, 28.5515, 77.1965),
            (steward, Post.PostType.KNOWLEDGE, "Field Guide: Checking Pedestrian Footpath Lux Levels Safely",
             "Hold sensors waist-high (1.2m) every 20 meters away from vehicle headlights to log repeatable baseline maps.",
             infra_cat, locality_hk, comm_park, 12, False, None, None),
            (resident, Post.PostType.ACTIVITY, "Saturday 7 AM Deer Park Trail Clean-up & Sapling Watering",
             "Meeting outside Gate 2 with biodegradable sacks, gloves, and water cans. Families and students welcome!",
             env_cat, locality_hk, comm_park, 0, False, None, None),
            (hydrologist, Post.PostType.PROPOSAL, "Leaf-Screen Retrofit Idea for Green Park Market Grates",
             "Simple hinged mesh baskets catch floating bags without slowing monsoon flow — takes 10 minutes to empty.",
             env_cat, locality_gp, comm_water, 1, True, 28.5594, 77.2061),
            (volunteer_access, Post.PostType.AWARENESS, "Accessible Crossing Checklist: 5 Curb Checks Every Block Needs",
             "Look for flush 1:12 ramp slopes, unbroken tactile warning tiles, and parked-vehicle clearance at intersections.",
             access_cat, locality_gp, comm_access, 2, False, None, None),
            (neighbour, Post.PostType.DISCUSSION, "Best spots for protected cycle racks near Green Park Metro?",
             "Cyclists are locking bikes to tree guards near Gate 2. Where could SDMC place 2 covered U-racks cleanly?",
             infra_cat, locality_gp, comm_access, 3, False, None, None),
        ]

        created_posts = []
        for author, ptype, title, content, cat, loc, com, img_idx, pin, lat, lng in feed_posts_spec:
            p = Post.objects.create(
                author=author,
                post_type=ptype,
                title=title,
                content=content,
                category=cat,
                locality=loc,
                community=com,
                image_url=pick_img(img_idx),
                has_map_pin=pin,
                latitude=lat,
                longitude=lng,
                visibility=Post.Visibility.PUBLIC,
            )
            created_posts.append(p)

        # Comments, Reactions, Bookmarks, Follows & Sample Safety Flag
        created_posts[0].likes.add(steward, hydrologist, resident)
        PostReaction.objects.create(post=created_posts[0], user=steward, reaction_type=PostReaction.ReactionType.HELPFUL)
        PostReaction.objects.create(post=created_posts[0], user=hydrologist, reaction_type=PostReaction.ReactionType.SUPPORT)
        PostReaction.objects.create(post=created_posts[0], user=resident, reaction_type=PostReaction.ReactionType.LIKE)
        PostComment.objects.create(
            post=created_posts[0],
            author=hydrologist,
            content="Bringing field conductivity meter tomorrow at 8:00 AM — let's inspect the upstream manhole too.",
        )

        created_posts[2].likes.add(student_user, volunteer_access, neighbour)
        PostBookmark.objects.create(user=resident, post=created_posts[1])
        PostBookmark.objects.create(user=resident, challenge=ch_light)

        UserFollow.objects.get_or_create(follower=resident, following=steward)
        UserFollow.objects.get_or_create(follower=neighbour, following=hydrologist)
        UserFollow.objects.get_or_create(follower=student_user, following=hydrologist)

        ContentFlag.objects.create(
            reporter=neighbour,
            target_type=ContentFlag.TargetType.POST,
            target_id=str(created_posts[-1].id),
            reason=ContentFlag.Reason.OFF_TOPIC,
            details="Sample moderation safety queue entry for demonstration.",
            status=ContentFlag.Status.OPEN,
        )

        # Notifications
        Notification.notify(
            recipient=municipal_user,
            actor=moderator,
            verb=f"escalated civic case '{report_drain.title}' to SDMC",
            category=Notification.Category.CIVIC,
            target_url=f"/authorities/cases/{acase_drain.public_reference}/",
        )
        Notification.notify(
            recipient=resident,
            actor=hydrologist,
            verb="commented on a local drainage observation",
            category=Notification.Category.SOCIAL,
            target_url="/feed/",
        )

        AuditEvent.objects.create(
            actor=None,
            action="system.demo_seed_completed",
            target_type="Platform",
            target_id="ifa-v2",
            new_data={"images_used": len(scene_urls), "receipts": ImpactReceipt.objects.count()},
        )

        self.stdout.write(self.style.SUCCESS("Database cleared and freshly seeded with IFA v2.0 showcase data!"))
        self.stdout.write("Demo Accounts (password: pass1234):")
        self.stdout.write("  - Basic Citizen 1:    resident@commongrounds.local")
        self.stdout.write("  - Basic Citizen 2:    neighbour@commongrounds.local")
        self.stdout.write("  - Verified Expert 1:  steward@commongrounds.local")
        self.stdout.write("  - Verified Expert 2:  hydrology@commongrounds.local")
        self.stdout.write("  - Verified Volunteer: student@commongrounds.local")
        self.stdout.write("  - Verified Volunteer: volunteer@commongrounds.local")
        self.stdout.write("  - Moderator 1:        moderator@commongrounds.local")
        self.stdout.write("  - Moderator 2:        reviewer@commongrounds.local")
        self.stdout.write("  - Municipal Rep:      municipal@commongrounds.local")
        self.stdout.write(f"  - SuperAdmin (hidden): {superadmin.email}")
