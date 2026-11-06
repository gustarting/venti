from django.contrib import admin
from events.models import *


class EvidenceInline(admin.TabularInline):
    model = Evidence
    extra = 0
    readonly_fields = ["checked_at", "live"]


class SponsorInline(admin.TabularInline):
    model = Sponsor
    extra = 0


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = [
        "title",
        "community",
        "start_date",
        "status",
        "registration",
        "verified_at",
    ]
    list_filter = [
        "status",
        "mode",
        "price",
        "price_currency",
        "kind",
        "city",
        "topics",
    ]
    search_fields = ["title", "organizer", "community__name"]
    filter_horizontal = ["topics"]
    inlines = [EvidenceInline, SponsorInline]
    readonly_fields = ["fingerprint", "created_at", "updated_at"]


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ["name", "adapter", "enabled", "state", "last_success"]
    list_filter = ["state", "enabled", "adapter"]
    search_fields = ["name", "url"]


@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "location"]
    search_fields = ["name"]
    filter_horizontal = ["topics"]


admin.site.register(
    [Topic, CrawlRun, Reminder, EventReport, SavedEvent, CommunityPartner]
)
admin.site.site_header = "Venti · Investigación y eventos"
admin.site.site_title = "Venti Admin"
