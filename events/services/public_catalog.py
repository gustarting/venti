"""An explicit public projection; source research and account data stay local."""

from datetime import timedelta

from django.db.models import F, Q
from django.template.loader import render_to_string
from django.utils import timezone

from events.models import Event


def long_duration_filter():
    # Both dates count. A published end date takes precedence over the schedule.
    return Q(
        end_date__isnull=False, end_date__gte=F("start_date") + timedelta(days=7)
    ) | Q(end_date__isnull=True, format="Curso de varias semanas")


def search_text(event, topics):
    return " ".join(
        [
            event.title,
            event.organizer,
            event.community.name,
            event.description,
            event.city,
            event.location,
            event.notes,
            " ".join(topic.name for topic in topics),
        ]
    )


def search_index():
    # The typeahead covers the whole upcoming agenda, without card HTML or images.
    events = (
        Event.objects.upcoming()
        .filter(superseded_by__isnull=True)
        .select_related("community")
        .prefetch_related("topics")
    )
    return [
        {
            "title": event.title,
            "url": event.get_absolute_url(),
            "start": event.start_date.isoformat(),
            "end": (event.end_date or event.start_date).isoformat(),
            "search": search_text(event, event.topics.all()),
        }
        for event in events
    ]


def catalog():
    events = (
        Event.objects.filter(is_published=True, superseded_by__isnull=True)
        .annotate(long_duration=long_duration_filter())
        .select_related("community")
        .prefetch_related("topics")
    )
    rows = []
    for event in events:
        topics = list(event.topics.all())
        rows.append(
            {
                "id": str(event.pk),
                "title": event.title,
                "start": event.start_date.isoformat(),
                "end": (event.end_date or event.start_date).isoformat(),
                "long_duration": event.long_duration,
                "city": event.city,
                "mode": event.mode,
                "price": event.price,
                "currency": event.price_currency,
                "kind": event.kind,
                "status": event.status,
                "topics": [str(topic.pk) for topic in topics],
                "search": search_text(event, topics),
                "registration_url": event.registration_url,
                "registration_deadline": event.registration_deadline.isoformat()
                if event.registration_deadline
                else "",
                "card": render_to_string(
                    "events/card.html", {"event": event, "static_site": True}
                ),
            }
        )
    return {
        "version": 1,
        "generated_at": timezone.now().isoformat(),
        "events": rows,
        "aliases": {
            str(pk): str(parent)
            for pk, parent in Event.objects.filter(
                superseded_by__isnull=False
            ).values_list("pk", "superseded_by_id")
        },
    }
