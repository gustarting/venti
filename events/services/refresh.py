"""Refresh known calendars even when search providers are unavailable."""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from events.models import Source
from events.services.crawler import crawl_source
from events.services.discovery import is_event_detail
from events.services.leads import rank_link


def refresh_sources(limit=8, pages=3, progress=None):
    now = timezone.now()
    due = (
        Source.objects.filter(enabled=True)
        .filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now))
        .filter(Q(lease_until__isnull=True) | Q(lease_until__lte=now))
        .filter(
            Q(last_attempt__isnull=True) | Q(last_attempt__lt=now - timedelta(hours=48))
        )
        .select_related("community")
    )
    ranked = []
    for source in due:
        score, _ = rank_link(source.url, source.name, community=source.community)
        if score < 30:
            continue
        # Calendars produce multiple official announcements per fetched page.
        if not is_event_detail(source.url):
            score += 60
        if source.state == "ok":
            score += 10
        ranked.append((score, source))
    ranked.sort(
        key=lambda pair: (
            -pair[0],
            pair[1].last_attempt is not None,
            pair[1].last_attempt or now,
            pair[1].priority,
            pair[1].pk,
        )
    )
    result = dict(checked=0, created=0, updated=0, links=0, errors=0, sources=[])
    for _, source in ranked[: max(0, min(limit, 100))]:
        if progress:
            progress(
                f"Agenda {result['checked'] + 1}/{limit}: {source.name} · {source.url}"
            )
        report = crawl_source(source.pk, max_pages=pages)
        result["checked"] += 1
        result["created"] += report.get("created", 0)
        result["updated"] += report.get("updated", 0)
        result["links"] += report.get("links", 0)
        result["errors"] += int(report.get("state") in {"error", "blocked"})
        result["sources"].append(report)
    if limit > 0:
        # The full Peru directory is independent of the rotating agenda quota.
        from events.services.ospina import scan

        directory = scan(apply=True, progress=progress)
        result["ospina"] = directory
        for key in ("created", "updated", "errors"):
            result[key] += directory[key]
    return result


def refresh_events(sources=8, searches=8, leads=16, pages=3, progress=None):
    from events.services.discovery import discover, probe_links

    result = {"started_at": timezone.now().isoformat()}
    result["agendas"] = refresh_sources(sources, pages, progress)
    found_urls = []
    result["search"] = discover(searches, progress=progress, on_link=found_urls.append)
    result["validation"] = probe_links(
        leads, pages=pages, progress=progress, preferred_urls=found_urls,
    )
    result["finished_at"] = timezone.now().isoformat()
    from events.services.private_directory import refresh_private_after_commit

    refresh_private_after_commit()
    return result
