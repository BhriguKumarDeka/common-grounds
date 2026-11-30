import os
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from apps.accounts.models import User, Skill, Language
from apps.accounts.avatars import randomized_avatar
from apps.geography.models import Locality
from apps.taxonomy.models import Category, Tag
from apps.reports.models import ProblemReport
from apps.challenges.models import Challenge, ChallengeSource, ChallengeNeed, Milestone, ChallengeUpdate, OutcomeReport
from apps.collaboration.models import SolutionProposal, Team, TeamMembership, TeamTask, DiscussionThread, Comment
from apps.moderation.models import ModerationCase
from apps.social.models import Community, CommunityMembership, Post, PostComment
from apps.accounts.models import UserFollow, Notification
from apps.moderation.models import ModerationAction, ModerationCase, ReportAppeal
from apps.initiatives.models import Initiative, InitiativeUpdate

class Command(BaseCommand):
    help = "Seeds comprehensive demo data for Common Grounds matching the PRD demonstration scenario."

    def handle(self, *args, **options):
        self.stdout.write("Seeding Common Grounds database...")

        # 1. Localities
        country, _ = Locality.objects.get_or_create(
            name="India",
            locality_type=Locality.LocalityType.COUNTRY,
            defaults={"description": "National jurisdiction"}
        )
        state, _ = Locality.objects.get_or_create(
            name="Delhi NCR",
            locality_type=Locality.LocalityType.STATE,
            parent=country
        )
        city, _ = Locality.objects.get_or_create(
            name="New Delhi",
            locality_type=Locality.LocalityType.CITY,
            parent=state
        )
        ward, _ = Locality.objects.get_or_create(
            name="South Delhi Ward 14",
            locality_type=Locality.LocalityType.WARD,
            parent=city
        )
        locality, _ = Locality.objects.get_or_create(
            name="Hauz Khas & Deer Park Area",
            locality_type=Locality.LocalityType.NEIGHBOURHOOD,
            parent=ward,
            defaults={"description": "Residential neighbourhood and public park perimeter"}
        )

        # 2. Categories
        env_cat, _ = Category.objects.get_or_create(name="Environment & Greenery", defaults={"order": 1})
        infra_cat, _ = Category.objects.get_or_create(name="Public Infrastructure & Lighting", defaults={"order": 2})
        edu_cat, _ = Category.objects.get_or_create(name="Education & Skill Sharing", defaults={"order": 3})
        access_cat, _ = Category.objects.get_or_create(name="Accessibility & Safe Spaces", defaults={"order": 4})
        health_cat, _ = Category.objects.get_or_create(name="Community Health & Hygiene", defaults={"order": 5})

        # 3. Skills
        skill_res, _ = Skill.objects.get_or_create(name="Field Research & Surveys")
        skill_eng, _ = Skill.objects.get_or_create(name="Electrical / Renewable Engineering")
        skill_out, _ = Skill.objects.get_or_create(name="Community Outreach & Organizing")
        skill_data, _ = Skill.objects.get_or_create(name="Data Analysis & Documentation")

        # 4. Demo Users
        moderator, _ = User.objects.get_or_create(
            email="moderator@commongrounds.local",
            defaults={
                "display_name": "Amina Khan",
                "is_moderator": True,
                "is_staff": True,
            }
        )
        if moderator.display_name != "Amina Khan":
            moderator.display_name = "Amina Khan"
            moderator.save(update_fields=["display_name"])
        moderator.set_password("pass1234")
        moderator.save()

        steward, _ = User.objects.get_or_create(
            email="steward@commongrounds.local",
            defaults={
                "display_name": "Dr. Rajesh Verma",
                "is_moderator": False,
            }
        )
        steward.set_password("pass1234")
        steward.save()

        resident, _ = User.objects.get_or_create(
            email="resident@commongrounds.local",
            defaults={
                "display_name": "Priya S.",
                "is_moderator": False,
            }
        )
        resident.set_password("pass1234")
        resident.save()

        self.stdout.write("Preparing demo avatars and local post visuals...")
        images_dir = os.path.join(settings.BASE_DIR, "static", "images", "marketing")
        local_images = []
        if os.path.isdir(images_dir):
            local_images = [
                f"/static/images/marketing/{fname}"
                for fname in sorted(os.listdir(images_dir))
                if fname.lower().endswith((".webp", ".jpg", ".jpeg", ".png"))
            ]
        scene_urls = local_images or ["/static/images/commongroundslogo.png"]

        student_user, _ = User.objects.get_or_create(
            email="student@commongrounds.local",
            defaults={
                "display_name": "Tanya Sharma",
                "is_moderator": False,
            }
        )
        student_user.set_password("pass1234")
        student_user.save()

        reviewer, _ = User.objects.get_or_create(
            email="reviewer@commongrounds.local",
            defaults={
                "display_name": "Independent Appeal Reviewer",
                "is_moderator": True,
                "is_staff": True,
            }
        )
        reviewer.set_password("pass1234")
        reviewer.save()

        # Refresh generated avatars for seeded demo profiles; uploaded photos win.
        for demo_user in (resident, steward, moderator, student_user, reviewer):
            if not demo_user.profile.profile_image:
                demo_user.profile.avatar_style, demo_user.profile.avatar_seed = randomized_avatar()
                demo_user.profile.save(update_fields=["avatar_style", "avatar_seed"])

        # Update profiles
        resident.profile.locality = locality
        resident.profile.bio = "Neighborhood resident, evening walker, and active community organizer."
        resident.profile.skills.add(skill_res, skill_out)
        resident.profile.save()

        steward.profile.locality = locality
        steward.profile.bio = "Renewable energy engineer helping neighbors design practical local infrastructure."
        steward.profile.skills.add(skill_eng, skill_data)
        steward.profile.save()

        moderator.profile.locality = locality
        moderator.profile.bio = "Civic steward & community mediator connecting residents with local teams."
        moderator.profile.save()

        student_user.profile.locality = locality
        student_user.profile.bio = "Environmental research student conducting urban stream & biodiversity surveys."
        student_user.profile.skills.add(skill_res, skill_data)
        student_user.profile.save()

        reviewer.profile.locality = locality
        reviewer.profile.bio = "Independent moderator reviewing appealed community decisions."
        reviewer.profile.save()

        # 5. Problem Report (matching PRD Section 17.4 demonstration scenario)
        report, _ = ProblemReport.objects.get_or_create(
            title="Inadequate Lighting Along Hauz Khas Deer Park Perimeter Walkway",
            defaults={
                "submitted_by": resident,
                "category": infra_cat,
                "locality": locality,
                "description": "The perimeter path near the western pond gate has three broken streetlights for over two months. After 6:30 PM, the stretch is in complete darkness, creating severe safety concerns for evening commuters, female pedestrians, and elderly morning walkers.",
                "affected_group": "Evening walkers, commuters, and students",
                "recurrence": ProblemReport.Recurrence.CONTINUOUS,
                "approximate_location": "West pathway between gate 2 and the fitness area",
                "latitude": 28.5535,
                "longitude": 77.1942,
                "has_map_pin": True,
                "image_url": scene_urls[1] if len(scene_urls) > 1 else "",
                "status": ProblemReport.Status.ACCEPTED,
                "reviewed_at": timezone.now(),
            }
        )
        if scene_urls:
            report.image_url = scene_urls[1 % len(scene_urls)]
            report.save(update_fields=["image_url"])
        report.endorsements.add(resident, steward, student_user)

        # Additional community reports with map pins for the civic radar
        report2, _ = ProblemReport.objects.get_or_create(
            title="Stagnant Stormwater Accumulation Near Hauz Khas Village Market Entry",
            defaults={
                "submitted_by": resident,
                "category": env_cat,
                "locality": locality,
                "description": "After heavy rains, stormwater pools at the market entry bottleneck for days. Creates mosquito breeding risks and blocks pedestrian access.",
                "affected_group": "Local shoppers and restaurant staff",
                "recurrence": ProblemReport.Recurrence.RECURRING,
                "approximate_location": "Village entryway bend by parking zone",
                "latitude": 28.5528,
                "longitude": 77.1970,
                "has_map_pin": True,
                "status": ProblemReport.Status.UNDER_REVIEW,
                "reviewed_at": timezone.now(),
            }
        )
        report2.endorsements.add(resident)

        # A declined observation with a pending appeal demonstrates independent review.
        appeal_report, _ = ProblemReport.objects.get_or_create(
            title="Demo: Unsafe crossing visibility near the neighbourhood market",
            defaults={
                "submitted_by": student_user,
                "category": infra_cat,
                "locality": locality,
                "description": "This demonstration report asks for a review of limited sightlines at a busy pedestrian crossing. The submitter has added context about peak-hour foot traffic and requests another look at the original decision.",
                "affected_group": "Pedestrians and nearby residents",
                "recurrence": ProblemReport.Recurrence.RECURRING,
                "approximate_location": "Near the neighbourhood market entrance",
                "status": ProblemReport.Status.DECLINED,
                "decline_reason": "The initial submission did not include enough detail to establish the location and timing of the concern.",
                "reviewed_at": timezone.now(),
            }
        )
        appeal_case, _ = ModerationCase.objects.get_or_create(
            report=appeal_report,
            defaults={
                "assigned_moderator": moderator,
                "status": ModerationCase.Status.RESOLVED,
                "priority": ModerationCase.Priority.MEDIUM,
                "closed_at": timezone.now(),
            }
        )
        ModerationAction.objects.get_or_create(
            case=appeal_case,
            action="decline",
            defaults={
                "moderator": moderator,
                "reason": appeal_report.decline_reason,
                "before_state": ProblemReport.Status.UNDER_REVIEW,
                "after_state": ProblemReport.Status.DECLINED,
            }
        )
        ReportAppeal.objects.get_or_create(
            report=appeal_report,
            defaults={
                "appellant": student_user,
                "reason": "I can provide the nearby landmark and the busiest times. Please have another moderator review whether the report can be considered with that added context.",
                "status": ReportAppeal.Status.PENDING,
            }
        )

        # 6. Public Challenge
        challenge, _ = Challenge.objects.get_or_create(
            title="Solar-Powered Safe Pedestrian Walkway in Hauz Khas Park",
            defaults={
                "category": infra_cat,
                "locality": locality,
                "steward": steward,
                "problem_statement": "Pedestrians and park visitors experience unlit paths along the western perimeter, creating safety hazards and reducing accessible public space after sunset.",
                "background": "Based on community observations submitted by residents and documented pedestrian counts, over 300 people traverse this unlit section daily during dusk hours.",
                "desired_outcome": "Install reliable, low-cost solar-assisted path lighting along the 250m pathway, monitored by community stewards.",
                "scope_in": "Path illumination assessment, community sensor audit, solar luminaire proposal, and coordination with park authorities.",
                "scope_out": "Large-scale grid excavation or replacement of main municipal electrical transformers.",
                "latitude": 28.5532,
                "longitude": 77.1938,
                "has_map_pin": True,
                "stage": Challenge.Stage.PILOT_ACTIVE,
                "is_public": True,
                "published_at": timezone.now() - timedelta(days=14),
                "review_date": (timezone.now() + timedelta(days=21)).date(),
            }
        )
        challenge.endorsements.add(resident, steward, moderator)
        challenge.priority_severity = 4
        challenge.priority_impact = 4
        challenge.priority_urgency = 4
        challenge.priority_evidence = 3
        challenge.priority_reason = "Demo assessment: repeated reports and an evening-use audit support timely review; the evidence still needs follow-up during the pilot. Community support is shown separately and does not affect this score."
        challenge.priority_updated_by = moderator
        challenge.priority_updated_at = timezone.now()
        challenge.save(update_fields=(
            "priority_severity", "priority_impact", "priority_urgency", "priority_evidence",
            "priority_reason", "priority_updated_by", "priority_updated_at", "updated_at",
        ))

        challenge2, _ = Challenge.objects.get_or_create(
            title="Decentralized Rainwater Recharge Pits at Green Park Public Squares",
            defaults={
                "category": env_cat,
                "locality": locality,
                "steward": steward,
                "problem_statement": "Urban surface runoff flooding local lanes instead of replenishing the falling water table in South Delhi.",
                "background": "Community measurements indicate ground water depletion of 1.2m annually in this sector.",
                "desired_outcome": "Install 3 modular percolation gravel pits connected to park storm drains.",
                "scope_in": "Site topography survey, local soil absorption testing, and community-built gravel soak pits.",
                "scope_out": "Major city-wide storm conduit redesign.",
                "latitude": 28.5588,
                "longitude": 77.2028,
                "has_map_pin": True,
                "stage": Challenge.Stage.TEAM_FORMATION,
                "is_public": True,
                "published_at": timezone.now() - timedelta(days=7),
                "review_date": (timezone.now() + timedelta(days=30)).date(),
            }
        )
        challenge2.endorsements.add(steward)

        ChallengeSource.objects.get_or_create(
            challenge=challenge,
            problem_report=report,
            defaults={"relationship_note": "Foundational observation report for walkway lighting."}
        )

        # Contribution Needs
        need_tech, _ = ChallengeNeed.objects.get_or_create(
            challenge=challenge,
            title="Solar Luminaire Technical Assessment",
            defaults={
                "contribution_type": ChallengeNeed.ContributionType.TECHNICAL,
                "description": "Help calculate lumen requirements and evaluate off-grid solar LED kits suitable for tree canopy conditions.",
                "commitment": "3 hours total",
                "is_open": True,
            }
        )
        need_tech.required_skills.add(skill_eng)

        need_vol, _ = ChallengeNeed.objects.get_or_create(
            challenge=challenge,
            title="Evening Pedestrian Usage Survey",
            defaults={
                "contribution_type": ChallengeNeed.ContributionType.VOLUNTEER,
                "description": "Spend one evening (6:30-7:30 PM) counting pedestrian traffic and collecting short feedback from park users.",
                "commitment": "1-2 hours",
                "is_open": True,
            }
        )
        need_vol.required_skills.add(skill_res)

        # 7. Proposal & Team
        proposal, _ = SolutionProposal.objects.get_or_create(
            challenge=challenge,
            author=resident,
            title="Autonomous Solar Bollard Pathway Test",
            defaults={
                "approach": "Deploy 4 standalone solar LED bollards on existing concrete foundations along the darkest 100m bend as a pilot proof-of-concept.",
                "expected_benefits": "Immediate illumination for ~150 evening pedestrians daily without digging electrical trenches.",
                "requirements": "4 solar bollard units, mounting brackets, permission letter from local park maintenance.",
                "risks": "Tree shade reducing battery charging; vandalism risk during late night hours.",
                "success_measure": "95% operational uptime over 30 test days with positive pedestrian survey feedback.",
                "status": SolutionProposal.Status.PILOT_SELECTED,
                "feedback_reason": "High feasibility, low disruption, directly measurable community impact.",
            }
        )

        team, _ = Team.objects.get_or_create(
            challenge=challenge,
            name="Path Lighting Working Group",
            defaults={
                "proposal": proposal,
                "lead": steward,
                "description": "Collaborative group coordinating photometric measurement, hardware sourcing, and pilot installation.",
                "status": Team.Status.ACTIVE,
                "capacity": 6,
            }
        )

        TeamMembership.objects.get_or_create(
            team=team,
            user=resident,
            defaults={
                "role": TeamMembership.Role.MEMBER,
                "status": TeamMembership.Status.ACCEPTED,
                "motivation": "Daily commuter and park user with local survey experience.",
                "joined_at": timezone.now(),
            }
        )

        initiative, _ = Initiative.objects.get_or_create(
            challenge=challenge,
            title="Western Pathway Lighting Pilot",
            defaults={
                "purpose": "Coordinate the first 100-metre test section, including community measurement, safe placement, and maintenance planning.",
                "intended_outcome": "A documented pilot proposal with measured lighting levels, resident feedback, and a maintenance owner.",
                "lead": steward,
                "created_by": steward,
                "status": Initiative.Status.ACTIVE,
                "target_date": (timezone.now() + timedelta(days=30)).date(),
            }
        )
        InitiativeUpdate.objects.get_or_create(
            initiative=initiative,
            author=steward,
            title="Baseline audit is complete",
            defaults={
                "content": "Residents and student volunteers recorded low light levels at five checkpoints. The team is comparing pilot locations and checking access requirements before installation.",
                "previous_status": Initiative.Status.PLANNED,
                "new_status": Initiative.Status.ACTIVE,
            }
        )
        if team.initiative_id != initiative.id:
            team.initiative = initiative
            team.save(update_fields=("initiative", "updated_at"))
        TeamMembership.objects.get_or_create(
            team=team,
            user=student_user,
            defaults={
                "role": TeamMembership.Role.MEMBER,
                "status": TeamMembership.Status.ACCEPTED,
                "motivation": "I can help document field readings and summarize resident feedback.",
                "joined_at": timezone.now(),
            }
        )

        # 8. Tasks
        task1, _ = TeamTask.objects.get_or_create(
            team=team,
            title="Measure tree canopy lux levels at dusk",
            defaults={
                "description": "Record lux readings at 5 checkpoints between 6:30 PM and 7:15 PM.",
                "priority": TeamTask.Priority.HIGH,
                "status": TeamTask.Status.COMPLETED,
                "created_by": steward,
            }
        )
        task2, _ = TeamTask.objects.get_or_create(
            team=team,
            title="Draft formal pilot notification for Park Section Officer",
            defaults={
                "description": "Prepare a 1-page letter stating purpose, locations, and non-destructive mounting method.",
                "priority": TeamTask.Priority.HIGH,
                "status": TeamTask.Status.IN_PROGRESS,
                "created_by": steward,
            }
        )
        task3, _ = TeamTask.objects.get_or_create(
            team=team,
            title="Procure 4 sample IP65 solar LED bollards",
            defaults={
                "description": "Compare specifications for battery lifespan and dusk-to-dawn sensor sensitivity.",
                "priority": TeamTask.Priority.MEDIUM,
                "status": TeamTask.Status.OPEN,
                "created_by": steward,
            }
        )

        # 9. Milestones
        Milestone.objects.get_or_create(
            challenge=challenge,
            title="Baseline pedestrian & lux audit completed",
            defaults={
                "status": Milestone.Status.COMPLETED,
                "target_date": (timezone.now() - timedelta(days=3)).date(),
                "completed_at": timezone.now() - timedelta(days=2),
                "order": 1,
            }
        )
        Milestone.objects.get_or_create(
            challenge=challenge,
            title="Pilot bollards deployed along 100m test bend",
            defaults={
                "status": Milestone.Status.IN_PROGRESS,
                "target_date": (timezone.now() + timedelta(days=10)).date(),
                "order": 2,
            }
        )

        # 10. Progress Update
        ChallengeUpdate.objects.get_or_create(
            challenge=challenge,
            title="Baseline Lighting Audit Concluded: 3 Lux Average",
            defaults={
                "author": steward,
                "content": "The student & resident survey team documented average illumination of only 2.8-3.4 lux across the western pathway. Recommendations for 20-lux targeted bollards have been incorporated into the pilot proposal.",
                "update_type": ChallengeUpdate.UpdateType.MILESTONE,
            }
        )

        # 11. Discussion Threads & Comments
        thread1, _ = DiscussionThread.objects.get_or_create(
            challenge=challenge,
            title="Comparing LiFePO4 vs Lead-Acid for solar bollard batteries under Delhi summer heat",
            defaults={
                "description": "With summer temperatures regularly exceeding 44Â°C in South Delhi, sealed lead-acid batteries degrade within 14 months. Should we mandate LiFePO4 for the pilot spec?",
                "created_by": resident,
            }
        )

        c1, _ = Comment.objects.get_or_create(
            thread=thread1,
            author=resident,
            content="LiFePO4 chemistry easily withstands up to 55Â°C operating ambient without thermal runaway. Even though the upfront unit cost is ~25% higher, the cycle life is 2000+ compared to 400 for lead-acid.",
        )
        c1.upvotes.add(steward, moderator)

        c1_reply, _ = Comment.objects.get_or_create(
            thread=thread1,
            parent=c1,
            author=steward,
            content="Agreed. I reached out to a solar hardware supplier in Okhla Phase II who can deliver 12V 12Ah LiFePO4 packs with built-in BMS for our 4 pilot units.",
        )
        c1_reply.upvotes.add(resident)

        Comment.objects.get_or_create(
            thread=thread1,
            parent=c1_reply,
            author=resident,
            content="That is great news! Let's ensure the supplier provides IP67 enclosure seals so monsoonal humidity doesn't short the BMS pins.",
        )

        c2, _ = Comment.objects.get_or_create(
            thread=thread1,
            author=moderator,
            content="Also verify that the bollards use tamper-resistant Torx or penta-head bolts so units cannot be unbolted and pilfered at night.",
        )
        c2.upvotes.add(steward)

        # Thread 2: Water recharge discussion
        DiscussionThread.objects.get_or_create(
            title="Sourcing permeable geotextile membrane for Green Park rainwater pits",
            defaults={
                "description": "To prevent silt clogging the gravel filter layer in recharge pits, what grade of non-woven geotextile membrane is readily available in local Delhi markets?",
                "created_by": steward,
            }
        )

        # 12. Civic Communities, General Posts, Follows & Notifications
        comm_river, _ = Community.objects.get_or_create(
            name="Clean River Initiative",
            defaults={
                "description": "Residents, environmental researchers, and student volunteers collaborating on urban stream and drainage conservation.",
                "category": env_cat,
                "locality": locality,
                "created_by": steward,
            }
        )
        comm_dev, _ = Community.objects.get_or_create(
            name="Neighbourhood Development Group",
            defaults={
                "description": "Discussing public lighting, pedestrian safety, drainage infrastructure, and civic maintenance across Hauz Khas.",
                "category": infra_cat,
                "locality": locality,
                "created_by": moderator,
            }
        )
        comm_student, _ = Community.objects.get_or_create(
            name="Student Volunteer Network",
            defaults={
                "description": "Connecting university students with field surveys, lux audits, and local civic action.",
                "category": env_cat,
                "locality": locality,
                "created_by": resident,
            }
        )
        for comm in (comm_river, comm_dev, comm_student):
            CommunityMembership.objects.get_or_create(community=comm, user=resident)
            CommunityMembership.objects.get_or_create(community=comm, user=steward)

        post1, _ = Post.objects.get_or_create(
            author=student_user,
            title="Untreated runoff observed near southern storm drain",
            defaults={
                "post_type": Post.PostType.OBSERVATION,
                "content": "Noticed cloudy wastewater entering the southern storm drain after 6 PM. Has anyone conducted a basic TDS or pH test in this stretch?",
                "category": env_cat,
                "locality": locality,
                "community": comm_river,
                "latitude": 28.5515,
                "longitude": 77.1965,
                "has_map_pin": True,
                "image_url": scene_urls[0] if len(scene_urls) > 0 else "",
            }
        )
        if scene_urls:
            post1.image_url = scene_urls[0 % len(scene_urls)]
            post1.save(update_fields=["image_url"])
        post1.likes.add(steward, moderator, resident)
        PostComment.objects.get_or_create(
            post=post1,
            author=steward,
            content="I have portable TDS and dissolved-oxygen strips. Let's coordinate a quick sample check tomorrow morning at 8 AM.",
        )

        post2, _ = Post.objects.get_or_create(
            author=steward,
            title="Field Guide: Measuring Pedestrian Lux Levels with Mobile Sensors",
            defaults={
                "post_type": Post.PostType.KNOWLEDGE,
                "content": "For volunteers joining evening safety audits: hold the sensor 1.2m above ground level away from direct glare and log readings every 20 meters.",
                "category": infra_cat,
                "locality": locality,
                "community": comm_dev,
                "image_url": scene_urls[2 % len(scene_urls)] if scene_urls else "",
            }
        )
        if scene_urls:
            post2.image_url = scene_urls[2 % len(scene_urls)]
            post2.save(update_fields=["image_url"])

        post3, _ = Post.objects.get_or_create(
            author=resident,
            title="Weekend park trail & litter clean-up walk this Saturday 7 AM",
            defaults={
                "post_type": Post.PostType.ACTIVITY,
                "content": "Meeting at Deer Park Gate 2 with biodegradable bags and gloves. Neighbors, students, and morning walkers all welcome!",
                "category": env_cat,
                "locality": locality,
                "community": comm_student,
                "image_url": scene_urls[3 % len(scene_urls)] if scene_urls else "",
            }
        )
        if scene_urls:
            post3.image_url = scene_urls[3 % len(scene_urls)]
            post3.save(update_fields=["image_url"])
        post3.likes.add(student_user, steward)

        post4, _ = Post.objects.get_or_create(
            author=moderator,
            title="Ideas for shaded community seating along the southern pathway?",
            defaults={
                "post_type": Post.PostType.DISCUSSION,
                "content": "Several senior citizens asked for shaded benches near the fitness corner. What low-maintenance reclaimed wood or stone options work best?",
                "category": infra_cat,
                "locality": locality,
                "community": comm_dev,
                "image_url": scene_urls[4 % len(scene_urls)] if scene_urls else "",
            }
        )
        if scene_urls:
            post4.image_url = scene_urls[4 % len(scene_urls)]
            post4.save(update_fields=["image_url"])

        if scene_urls:
            challenge.image_url = scene_urls[5 % len(scene_urls)]
            challenge.save(update_fields=["image_url"])
            report2.image_url = scene_urls[6 % len(scene_urls)]
            report2.save(update_fields=["image_url"])

        UserFollow.objects.get_or_create(follower=resident, following=steward)
        Notification.objects.get_or_create(
            recipient=resident,
            actor=steward,
            verb="commented on your observation post",
            defaults={
                "category": Notification.Category.SOCIAL,
                "target_url": "/feed/",
            }
        )

        self.stdout.write(self.style.SUCCESS("Demo database successfully seeded!"))
        self.stdout.write(self.style.SUCCESS("Demo accounts created:"))
        self.stdout.write("  - Moderator: moderator@commongrounds.local / pass1234")
        self.stdout.write("  - Appeal reviewer: reviewer@commongrounds.local / pass1234")
        self.stdout.write("  - Steward:   steward@commongrounds.local   / pass1234")
        self.stdout.write("  - Resident:  resident@commongrounds.local  / pass1234")
        self.stdout.write("  - Student:   student@commongrounds.local   / pass1234")
