from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.departments.api import DepartmentViewSet
from apps.fixtures.api import DrawHistoryViewSet, FixtureBatchViewSet, GroupViewSet
from apps.matches.api import MatchViewSet, ResultSubmissionViewSet
from apps.notifications.api import (
    AnnouncementViewSet,
    AuditLogViewSet,
    BackupRecordViewSet,
    DashboardStatsView,
    ImportJobViewSet,
    NotificationViewSet,
    PdfReportView,
    RealtimeEventsView,
    WhatsAppShareView,
)
from apps.participants.api import ParticipantViewSet
from apps.rankings.api import (
    AwardViewSet,
    DepartmentRankingViewSet,
    LeaderboardView,
    RankingRuleViewSet,
    StandingViewSet,
)
from apps.sports.api import SportCategoryViewSet, SportViewSet, StatDefinitionViewSet
from apps.teams.api import RegistrationViewSet, TeamMemberViewSet, TeamViewSet
from apps.tournaments.api import TournamentViewSet
from apps.venues.api import VenueAvailabilityViewSet, VenueViewSet

router = DefaultRouter()
router.register("tournaments", TournamentViewSet, basename="tournaments")
router.register("sports", SportViewSet, basename="sports")
router.register("stat-definitions", StatDefinitionViewSet, basename="stat-definitions")
router.register("sport-categories", SportCategoryViewSet, basename="sport-categories")
router.register("departments", DepartmentViewSet, basename="departments")
router.register("participants", ParticipantViewSet, basename="participants")
router.register("teams", TeamViewSet, basename="teams")
router.register("team-members", TeamMemberViewSet, basename="team-members")
router.register("registrations", RegistrationViewSet, basename="registrations")
router.register("venues", VenueViewSet, basename="venues")
router.register("venue-availabilities", VenueAvailabilityViewSet, basename="venue-availabilities")
router.register("groups", GroupViewSet, basename="groups")
router.register("draws", DrawHistoryViewSet, basename="draws")
router.register("fixture-batches", FixtureBatchViewSet, basename="fixture-batches")
router.register("matches", MatchViewSet, basename="matches")
router.register("result-submissions", ResultSubmissionViewSet, basename="result-submissions")
router.register("ranking-rules", RankingRuleViewSet, basename="ranking-rules")
router.register("standings", StandingViewSet, basename="standings")
router.register("department-rankings", DepartmentRankingViewSet, basename="department-rankings")
router.register("awards", AwardViewSet, basename="awards")
router.register("notifications", NotificationViewSet, basename="notifications")
router.register("announcements", AnnouncementViewSet, basename="announcements")
router.register("imports", ImportJobViewSet, basename="imports")
router.register("backups", BackupRecordViewSet, basename="backups")
router.register("audit-logs", AuditLogViewSet, basename="audit-logs")

urlpatterns = [
    path("", include("apps.accounts.urls")),
    path("dashboard/stats/", DashboardStatsView.as_view(), name="dashboard-stats"),
    path("leaderboards/", LeaderboardView.as_view(), name="leaderboards"),
    path("events/", RealtimeEventsView.as_view(), name="realtime-events"),
    path("share/whatsapp/", WhatsAppShareView.as_view(), name="whatsapp-share"),
    path("reports/pdf/<str:doc_type>/", PdfReportView.as_view(), name="pdf-report"),
    path("", include(router.urls)),
]
