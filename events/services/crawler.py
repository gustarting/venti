import logging
from datetime import timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlsplit

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from events.models import CommunityPartner, CrawlRun, Event, Source
from events.services.discovery import (
    EVENT_HOSTS,
    EVENT_PATH,
    can_follow_event,
    canonical_url,
    links_from_html,
    meetup_group,
    remember_link,
)
from events.services.extractors import published_partners
from events.services.http import FetchBlocked, PublicFetcher, validate_public_url
from events.services.ingestion import fingerprint, ingest
from events.services.progressive import extract_page

logger = logging.getLogger(__name__)


def retry_delay(exc, failures):
    response = getattr(exc, "response", None)
    status = getattr(exc, "status", None) or (
        response.status_code if response is not None else None
    )
    delay = min(48, 2 ** min(failures, 6)) * 3600
    if status in (404, 410):
        delay = 30 * 86400
    elif isinstance(exc, requests.exceptions.SSLError):
        delay = 7 * 86400
    value = getattr(exc, "retry_after", None) or (
        response.headers.get("Retry-After") if response is not None else None
    )
    if value:
        try:
            delay = max(delay, float(value))
        except (TypeError, ValueError):
            try:
                delay = max(
                    delay,
                    (parsedate_to_datetime(value) - timezone.now()).total_seconds(),
                )
            except (TypeError, ValueError):
                pass
    return status, timedelta(seconds=min(delay, 30 * 86400))


def crawl_source(source_id, max_pages=6, force=False):
    max_pages = min(max(int(max_pages), 1), 12)
    now = timezone.now()
    with transaction.atomic():
        source = (
            Source.objects.select_for_update()
            .select_related("community")
            .get(pk=source_id)
        )
        if source.lease_until and source.lease_until > now:
            return {"source": source.name, "skipped": "already running"}
        if not force and source.next_attempt_at and source.next_attempt_at > now:
            return {
                "source": source.name,
                "skipped": "retry scheduled",
                "next_attempt_at": source.next_attempt_at.isoformat(),
            }
        source.lease_until = now + timedelta(minutes=15)
        source.last_attempt = now
        source.save(update_fields=["lease_until", "last_attempt"])
    run = CrawlRun.objects.create(source=source)
    fetcher = PublicFetcher({urlsplit(source.url).hostname, *source.allowed_hosts})
    notes, items, seen = [], {}, set()
    links_found = count = 0
    try:
        queue = [(source.url, 0)]
        first = None
        while queue and count < max_pages:
            url, depth = queue.pop(0)
            identity = canonical_url(url)
            if identity in seen:
                continue
            seen.add(identity)
            count += 1
            try:
                response = fetcher.get(url)
                if first is None:
                    first = response
                candidates, soup, extraction_note = extract_page(
                    response, source, fetcher
                )
                if extraction_note:
                    notes.append(extraction_note)
            except Exception as exc:
                if count == 1:
                    raise
                notes.append(f"{url}: {type(exc).__name__}: {str(exc)[:180]}")
                continue
            url = response.url
            seen.add(canonical_url(url))
            for item in candidates:
                group = meetup_group(source.url)
                if group and meetup_group(item.url) != group:
                    continue
                from events.topics import classify

                existing = (
                    Event.objects.filter(fingerprint=fingerprint(item)).exists()
                    or Event.objects.filter(registration_url=item.url).exists()
                )
                if (
                    not existing
                    and not item.topics
                    and not classify(item.title + " " + item.description)
                ):
                    continue
                # Keep updating existing announcements after they leave the agenda.
                if (item.end_date or item.start_date) >= timezone.localdate() or existing:
                    items[(item.url, item.start_date, item.title, item.city)] = item
            if count == 1:
                for partner in published_partners(soup, url):
                    CommunityPartner.objects.update_or_create(
                        source=source,
                        name=partner["name"],
                        defaults={
                            "website": partner["website"],
                            "evidence_url": partner["evidence_url"],
                            "checked_at": timezone.now(),
                        },
                    )
            following = []
            for target, label, kind in list(links_from_html(str(soup), url))[:120]:
                link = remember_link(
                    target,
                    label,
                    {
                        "url": url,
                        "text": label,
                        "checked_at": timezone.now().isoformat(),
                    },
                    community=source.community
                    if urlsplit(target).hostname in fetcher.allowed_hosts
                    else None,
                    kind=kind,
                )
                links_found += int(bool(link and link.was_created))
                if depth >= 2 or kind != "event" or target in seen:
                    continue
                if not can_follow_event(source.url, target):
                    continue
                host = urlsplit(target).hostname
                if host in fetcher.allowed_hosts or host in EVENT_HOSTS:
                    try:
                        validate_public_url(target, {host})
                    except FetchBlocked:
                        continue
                    fetcher.allowed_hosts.add(host)
                    following.append(target)
            if not candidates and settings.DISCOVERY_OCR_ENABLED and depth < 2:
                assets = [
                    urljoin(url, a["href"])
                    for a in soup.select("a[href]")
                    if urlsplit(urljoin(url, a["href"])).path.lower().endswith(".pdf")
                ]
                if EVENT_PATH.search(source.name + " " + urlsplit(url).path):
                    for img in soup.select(
                        "main img[src], article img[src], meta[property='og:image']"
                    ):
                        asset = urljoin(url, img.get("src") or img.get("content", ""))
                        if "logo" not in asset.lower():
                            assets.append(asset)
                for asset in list(dict.fromkeys(assets))[:2]:
                    try:
                        host = urlsplit(asset).hostname
                        validate_public_url(asset, {host})
                        fetcher.allowed_hosts.add(host)
                        following.append(asset)
                    except FetchBlocked:
                        continue
            advertised = [
                x.url
                for x in candidates
                if urlsplit(x.url).hostname in fetcher.allowed_hosts
                and can_follow_event(source.url, x.url)
            ]
            for target in dict.fromkeys(advertised + following):
                if canonical_url(target) not in seen and target not in {
                    q[0] for q in queue
                }:
                    queue.append((target, depth + 1))
        for item in items.values():
            directory = source.adapter in {"peruanos", "eventosenlima"}
            _, created = ingest(
                item,
                source,
                live=True,
                preserve_existing=directory,
                evidence_url=source.url if directory else None,
            )
            run.created += int(created)
            run.updated += int(not created)
        run.discovered = len(items)
        run.status = "ok" if items else "empty"
        source.state, source.last_success, source.failure_count = (
            run.status,
            timezone.now(),
            0,
        )
        source.next_attempt_at = None
        source.last_http_status = getattr(first, "status_code", 200)
        source.note = f"{len(items)} eventos con fecha explícita; {count} páginas; {links_found} enlaces candidatos."
        if notes:
            source.note += "\n" + "\n".join(notes[:8])
        source.etag = first.headers.get("ETag", "")[:250]
        source.modified = first.headers.get("Last-Modified", "")[:250]
    except Exception as exc:
        run.status = "blocked" if isinstance(exc, FetchBlocked) else "error"
        run.error = str(exc)[:1000]
        source.state, source.note = run.status, run.error
        source.failure_count += 1
        source.last_http_status, delay = retry_delay(exc, source.failure_count)
        source.next_attempt_at = timezone.now() + delay
        logger.warning("Source %s: %s", source.pk, run.error)
    finally:
        run.finished_at = timezone.now()
        run.save()
        source.lease_until = None
        source.save()
    return {
        "source": source.name,
        "state": run.status,
        "found": run.discovered,
        "created": run.created,
        "updated": run.updated,
        "links": links_found,
    }
