from django.contrib import admin
from .models import (
    SolutionProposal,
    Team,
    TeamMembership,
    TeamTask,
    TaskAssignment,
    DiscussionThread,
    Comment,
)

class TeamMembershipInline(admin.TabularInline):
    model = TeamMembership
    extra = 0

class TaskAssignmentInline(admin.TabularInline):
    model = TaskAssignment
    extra = 0

@admin.register(SolutionProposal)
class SolutionProposalAdmin(admin.ModelAdmin):
    list_display = ("title", "challenge", "author", "status", "submitted_at")
    list_filter = ("status", "challenge")
    search_fields = ("title", "approach")

@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "challenge", "lead", "status", "capacity")
    list_filter = ("status", "challenge")
    inlines = (TeamMembershipInline,)

@admin.register(TeamTask)
class TeamTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "team", "status", "priority", "due_date")
    list_filter = ("status", "priority", "team")
    inlines = (TaskAssignmentInline,)

@admin.register(DiscussionThread)
class DiscussionThreadAdmin(admin.ModelAdmin):
    list_display = ("title", "challenge", "team", "created_by", "created_at")

@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("author", "thread", "created_at")
