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

    def test_public_views(self, client):
        landing_resp = client.get(reverse("public:landing"))
        assert landing_resp.status_code == 200

        explore_resp = client.get(reverse("challenges:explore"))
        assert explore_resp.status_code == 200

        # Verify map markers API
        markers_resp = client.get(reverse("public:api_map_markers"))
        assert markers_resp.status_code == 200
        assert "markers" in markers_resp.json()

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
