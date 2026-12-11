"""Detect and collapse announcements of the same event, keeping IDs and evidence.

Two published events are the same event when they share a start date and either
share a registration link or have the same city, the same start time and similar
titles. Organizers often publish one event on several platforms to widen its reach:
only the most complete announcement stays visible and the others redirect to it.
"""

from urllib.parse import urlsplit

from events.models import Evidence, Source
from events.services.discovery import canonical_url, is_event_detail
from events.services.ingestion import normalize

STOP_WORDS = frozenset(
    {
        *("de", "la", "el", "los", "las", "y", "en", "con", "para", "por", "del"),
        *("al", "un", "una", "a", "the", "of", "and", "to", "in", "for", "with"),
        *("evento", "2026", "2027"),
    }
)
SIMILARITY = 0.6


def title_tokens(title):
    return {
        word
        for word in normalize(title).split()
        if word not in STOP_WORDS and len(word) > 1
    }


def similar_titles(first, second):
    one, other = title_tokens(first), title_tokens(second)
    if not one or not other:
        return False
    short, long = sorted((one, other), key=len)
    if len(short) >= 2 and short <= long:
        return True
    return len(one & other) / len(one | other) >= SIMILARITY


def same_event(first, second, calendar_urls):
    if first.start_date != second.start_date:
        return False
    same_title = normalize(first.title) == normalize(second.title)
    same_city = normalize(first.city) == normalize(second.city)
    both_timed = first.starts_at and second.starts_at
    time_compatible = not both_timed or first.starts_at == second.starts_at
    link = canonical_url(first.registration_url)
    if link and link == canonical_url(second.registration_url):
        # A calendar or a bare site root is shared by many events, so it proves nothing.
        if link in calendar_urls or not urlsplit(link).path.strip("/"):
            return False
        # One page may serve one edition per city: same link needs the same city,
        # or the very same title (a wrongly labelled city).
        return (same_city or same_title) and time_compatible
    if not same_city:
        return False
    if both_timed:
        return first.starts_at == second.starts_at and similar_titles(
            first.title, second.title
        )
    return same_title and time_compatible


def completeness(event):
    details = (
        bool(event.image_url),
        event.price != "unknown",
        event.starts_at is not None,
        len(event.description) > 200,
        event.registration != "unknown",
        bool(event.location),
    )
    return sum(details) + event.topics.count()


def choose_winner(group):
    """Most complete announcement; then most recently verified; then oldest ID."""
    return max(
        group,
        key=lambda e: (
            completeness(e),
            e.verified_at.timestamp() if e.verified_at else 0,
            -e.pk,
        ),
    )


def find_groups(events):
    """Clusters of events that announce the same occurrence (size >= 2)."""
    # Crawlers also register each event's own page as a Source; those are not calendars.
    calendar_urls = {
        canonical_url(url)
        for url in Source.objects.values_list("url", flat=True)
        if not is_event_detail(url)
    }
    events = list(events)
    parent = {e.pk: e.pk for e in events}

    def root(pk):
        while parent[pk] != pk:
            parent[pk] = parent[parent[pk]]
            pk = parent[pk]
        return pk

    by_day = {}
    for event in events:
        by_day.setdefault(event.start_date, []).append(event)
    for same_day in by_day.values():
        for index, first in enumerate(same_day):
            for second in same_day[index + 1 :]:
                if same_event(first, second, calendar_urls):
                    parent[root(first.pk)] = root(second.pk)
    clusters = {}
    for event in events:
        clusters.setdefault(root(event.pk), []).append(event)
    return [group for group in clusters.values() if len(group) > 1]


def merge_into(winner, aliases):
    """Hide `aliases` behind `winner`, copying evidence and topics. Returns the count."""
    merged = 0
    for alias in aliases:
        if alias.pk == winner.pk:
            continue
        for proof in alias.evidence.all():
            current, created = Evidence.objects.get_or_create(
                event=winner,
                source=proof.source,
                url=proof.url,
                defaults={
                    "live": proof.live,
                    "checked_at": proof.checked_at,
                    "extracted": proof.extracted,
                },
            )
            if not created and proof.checked_at > current.checked_at:
                current.checked_at, current.live, current.extracted = (
                    proof.checked_at,
                    proof.live,
                    proof.extracted,
                )
                current.save(update_fields=["checked_at", "live", "extracted"])
        winner.topics.add(*alias.topics.all())
        # Earlier aliases of this announcement now point at the final winner.
        alias.alternate_records.update(superseded_by=winner)
        alias.is_published = False
        alias.superseded_by = winner
        alias.save(update_fields=["is_published", "superseded_by"])
        merged += 1
    return merged
