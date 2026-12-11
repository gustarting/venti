import hashlib
import re
import unicodedata
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from events.kinds import classify_kind
from events.locations import normalize_city
from events.models import Event, EventRevision, Evidence, Reminder, Sponsor, Topic
from events.services.images import image_url
from events.services.modes import mark_online, multi_country_schedule
from events.topics import classify


def normalize(text):
    return re.sub(
        r"[^a-z0-9]+",
        " ",
        unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode(),
    ).strip()


EXCLUDED_TITLE_WORDS = (
    "study abroad",
    "expedition",
    "picnic",
    "asamblea general",
    "entrega nueva jd",
)


def is_excluded_title(title):
    """Announcements the project never publishes, whatever their source."""
    return any(word in normalize(title) for word in EXCLUDED_TITLE_WORDS)


def fingerprint(item):
    return hashlib.sha256(
        f"{normalize(item.title)}|{item.start_date.isoformat()}|{normalize(normalize_city(item.city, item.location))}".encode()
    ).hexdigest()


@transaction.atomic
def ingest(
    item,
    source,
    live=False,
    checked_at=None,
    preserve_existing=False,
    evidence_url=None,
    existing_event=None,
):
    checked_at = checked_at or timezone.now()
    if multi_country_schedule(item.description):
        # Hours published for several countries: the event is held remotely.
        mark_online(item)
    # Link identity is only reused for dated event pages, never a shared calendar URL.
    from urllib.parse import urlsplit

    link = urlsplit(item.url)
    if (
        link.scheme not in ("http", "https")
        or not link.hostname
        or link.username
        or link.password
    ):
        raise ValueError("Registration URLs must be public HTTP(S) links")
    key = fingerprint(item)
    # An explicitly reviewed correction may change the date while retaining IDs,
    # bookmarks, URLs and reminder relationships of the matched announcement.
    event = existing_event or Event.objects.filter(fingerprint=key).first()
    item_city = normalize_city(item.city, item.location)
    if not event:
        # Existing calendars used title/date identity. Keep their IDs and saved
        # reminders while separating independently announced regional editions.
        options = Event.objects.filter(
            start_date=item.start_date, title__iexact=item.title
        )
        event = next(
            (
                e
                for e in options
                if not item_city or not e.city or normalize_city(e.city) == item_city
            ),
            None,
        )
    from django.db.models import Q

    from events.services.discovery import (
        canonical_url,
        is_event_detail,
        record_relationship,
    )

    identity = canonical_url(item.url)
    variants = {item.url, identity, identity.rstrip("/"), identity.rstrip("/") + "/"}
    if "luma.com" in identity:
        variants.add(identity.replace("luma.com", "lu.ma"))
    if not event and (is_event_detail(identity) or item.url != source.url):
        options = Event.objects.filter(
            Q(registration_url__in=variants) | Q(evidence__url__in=variants)
        ).distinct()
        event = next(
            (
                e
                for e in options
                if (
                    normalize(e.title) == normalize(item.title)
                    or (e.start_date == item.start_date and is_event_detail(identity))
                )
                and (not item_city or not e.city or normalize_city(e.city) == item_city)
                and abs((e.start_date - item.start_date).days) <= 120
            ),
            None,
        )
    resolved_alias = False
    if event and event.superseded_by_id:
        event = event.superseded_by
        resolved_alias = True
    previous_start = event.starts_at if event else None
    tracked = [
        "title",
        "start_date",
        "end_date",
        "starts_at",
        "ends_at",
        "status",
        "registration",
        "registration_deadline",
        "location",
        "city",
        "mode",
        "price",
        "price_amount",
        "price_currency",
        "registration_url",
        "audience",
    ]
    before = {f: str(getattr(event, f)) for f in tracked} if event else {}
    topics = set(classify(item.title + " " + item.description)) | set(item.topics)
    if not topics:
        topics = list(source.community.topics.values_list("name", flat=True))[:3]
    try:
        amount = Decimal(str(item.price_amount)) if item.price_amount != "" else None
        if amount is not None and (
            not amount.is_finite() or amount < 0 or amount >= Decimal("10000000000")
        ):
            amount = None
    except (InvalidOperation, TypeError):
        amount = None
    currency = item.price_currency.upper()
    if not re.fullmatch(r"[A-Z]{3}", currency):
        currency = ""
    for city in (
        "Lima",
        "Callao",
        "Arequipa",
        "Trujillo",
        "Chiclayo",
        "Piura",
        "Cusco",
        "Huancayo",
        "Tacna",
        "Ica",
        "Pucallpa",
        "Juliaca",
        "Iquitos",
        "Chimbote",
    ):
        if re.match(
            r"^(devfest|day of data) " + normalize(city) + r"(?: |$)",
            normalize(item.title),
        ):
            item_city = normalize_city(city)
            break
    notes = item.notes
    if normalize(item.city) == "callao" and "callao" not in normalize(notes):
        notes = (
            notes + "\n" if notes else ""
        ) + "Ciudad publicada: Callao. Agrupada en Lima para la búsqueda."
    registration_url = item.url
    if (
        event
        and canonical_url(item.url) == canonical_url(evidence_url or source.url)
        and canonical_url(event.registration_url) != canonical_url(item.url)
        and not item.field_evidence.get("registration_url")
    ):
        # A page that only repeats its own announcement URL is not evidence that
        # the previously verified registration link has been replaced.
        registration_url = event.registration_url
    defaults = {
        "community": source.community,
        "organizer": item.organizer,
        "title": event.title if resolved_alias else item.title[:400],
        "start_date": item.start_date,
        "end_date": item.end_date
        if item.end_date and item.end_date >= item.start_date
        else None,
        "starts_at": item.starts_at,
        "ends_at": item.ends_at,
        "registration_url": registration_url,
        "location": item.location[:500],
        "city": item_city,
        "mode": item.mode,
        "price": item.price,
        "price_amount": amount,
        "price_currency": currency,
        "price_note": item.price_note[:200],
        "kind": item.kind or classify_kind(item.title, item.format),
        "requirements": item.requirements,
        "notes": notes,
        "registration": item.registration,
        "status": item.status,
        "format": item.format,
        "registration_deadline": item.registration_deadline,
        "published_date": item.published_date,
        "audience": item.audience,
        "image_url": image_url(item.image_url, item.url),
    }
    created = not event
    if not event:
        event = Event(
            fingerprint=key,
            slug=(slugify(item.title)[:180] or "evento") + "-" + key[:10],
            **defaults,
        )
        event.description = item.description or (
            "Actividad publicada por "
            + source.community.name
            + ". Consulta la convocatoria oficial para la agenda y los requisitos."
        )
    elif (
        live
        and not preserve_existing
        and (not event.verified_at or checked_at >= event.verified_at)
    ):
        date_changed = event.start_date != item.start_date
        # Unknown data does not erase a previously known attribute.
        for field, value in defaults.items():
            if field == "community":
                continue
            if (
                field == "status"
                and value == "announced"
                and event.status in {"cancelled", "postponed"}
                and not item.field_evidence.get("status")
            ):
                continue
            if value not in (None, "", "unknown") and not (
                field == "kind" and value == "other" and event.kind != "other"
            ):
                setattr(event, field, value)
        if date_changed:
            # A new day without a published time must not retain the old instant.
            event.starts_at = item.starts_at
            event.ends_at = item.ends_at
            event.end_date = defaults["end_date"]
            event.registration_deadline = item.registration_deadline
    if (
        live
        and (created or not preserve_existing)
        and (not event.verified_at or checked_at >= event.verified_at)
    ):
        event.verified_at = checked_at
    if (created or not preserve_existing) and is_excluded_title(item.title):
        event.is_published = False
    if (created or not preserve_existing) and any(
        word in normalize(item.title) for word in ["postergacion", "postponed"]
    ):
        event.status = "postponed"
    event.save()
    changes = {
        f: {"before": before[f], "after": str(getattr(event, f))}
        for f in tracked
        if before and before[f] != str(getattr(event, f))
    }
    if changes:
        EventRevision.objects.create(
            event=event,
            source=source,
            evidence_url=evidence_url or item.url,
            changes=changes,
            checked_at=checked_at,
        )
    if live and previous_start != event.starts_at:
        from datetime import timedelta

        for reminder in Reminder.objects.filter(
            event=event, state__in=["pending", "waiting_for_time"]
        ):
            if event.starts_at:
                reminder.due_at = event.starts_at - timedelta(
                    hours=reminder.hours_before
                )
                reminder.state, reminder.error = "pending", ""
            else:
                reminder.state = "waiting_for_time"
                reminder.error = "Reprogramación sin nueva hora publicada."
            reminder.save(update_fields=["due_at", "state", "error"])
    event.topics.add(*Topic.objects.filter(name__in=topics))
    evidence, evidence_created = Evidence.objects.get_or_create(
        event=event,
        source=source,
        url=evidence_url or item.url,
        defaults={
            "checked_at": checked_at,
            "live": live,
            "extracted": item.payload(),
        },
    )
    if (live and checked_at >= evidence.checked_at) or not evidence.live:
        evidence.checked_at = checked_at
        evidence.live = live
        evidence.extracted = item.payload()
        evidence.save(update_fields=["checked_at", "live", "extracted"])
    for sponsor in item.sponsors:
        Sponsor.objects.update_or_create(
            event=event,
            name=sponsor["name"][:240],
            defaults={"url": sponsor.get("url", ""), "evidence_url": item.url},
        )
        record_relationship(
            source,
            "sponsor",
            sponsor["name"],
            sponsor.get("url", ""),
            evidence_url or item.url,
            "Event.sponsor: " + sponsor["name"],
            event=event,
            field_path="Event.sponsor",
            checked_at=checked_at,
        )
    for relation in item.relationships:
        record_relationship(source, event=event, checked_at=checked_at, **relation)
    return event, created
