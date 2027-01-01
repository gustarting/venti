"""An explicit public projection; source research and account data stay local."""

from datetime import timedelta

from django.db.models import F, Q
from django.template.defaultfilters import truncatechars
from django.utils import timezone
from django.utils.formats import date_format

from events.models import Event
from events.services.public_schema import public_href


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


def card_fields(event, topics):
    """Provide display values only. Markup lives in the trusted card template."""
    date = date_format(event.start_date, "D j M")
    if event.starts_at:
        date += " · " + date_format(timezone.localtime(event.starts_at), "H:i")
    hint = ""
    if event.is_multiday:
        hint = "Del {} al {}".format(
            date_format(event.start_date, r"j \d\e F Y"),
            date_format(event.end_date, r"j \d\e F Y"),
        )
    return {
        "date": date,
        "range": event.date_range_label,
        "range_hint": hint,
        "image": event.image_sources["small"],
        "srcset": event.image_sources["srcset"],
        "kind": event.get_kind_display(),
        "mode": event.get_mode_display(),
        "organizer": truncatechars(event.organizer or event.community.name, 80),
        "location": truncatechars(
            event.city or event.location or "Lugar por confirmar", 60
        ),
        "tags": [topic.name for topic in topics[:2]],
        "price": event.price_label,
        "registration": event.get_registration_display()
        if event.registration in ("closed", "soldout", "waitlist")
        else "",
        "can_register": bool(event.can_register),
        "open": event.registration == "open",
    }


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
                "url": event.get_absolute_url(),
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
                "registration_url": public_href(event.registration_url),
                "registration_deadline": event.registration_deadline.isoformat()
                if event.registration_deadline
                else "",
                "display": card_fields(event, topics),
            }
        )
    return {
        "version": 2,
        "generated_at": timezone.now().isoformat(),
        "events": rows,
        "aliases": {
            str(pk): str(parent)
            for pk, parent in Event.objects.filter(
                superseded_by__is_published=True,
                superseded_by__superseded_by__isnull=True,
            ).values_list("pk", "superseded_by_id")
        },
    }
