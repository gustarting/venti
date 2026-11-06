"""An explicit public projection; source research and account data stay local."""

from django.template.loader import render_to_string
from django.utils import timezone

from events.models import Event


def catalog():
    events = (
        Event.objects.filter(is_published=True, superseded_by__isnull=True)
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
                "city": event.city,
                "mode": event.mode,
                "price": event.price,
                "currency": event.price_currency,
                "kind": event.kind,
                "status": event.status,
                "topics": [str(topic.pk) for topic in topics],
                "search": " ".join(
                    [
                        event.title,
                        event.organizer or event.community.name,
                        event.description,
                        event.city,
                        event.location,
                        event.notes,
                        " ".join(topic.name for topic in topics),
                    ]
                ),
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
