"""Prioritize actual announcements, then validate originals before promotion."""

import hashlib
import re
from collections import Counter
from datetime import date, timedelta
from urllib.parse import urljoin, urlsplit

import requests
from django.conf import settings
from django.db import transaction
from django.db.models import Case, Q, When
from django.utils import timezone
from django.utils.text import slugify

from events.locations import CITIES, normalize_city, plain
from events.models import Community, DiscoveredLink, Source
from events.topics import classify

PERU_CITIES = {
    plain(c)
    for c in (
        *CITIES,
        "Callao",
        "Huaraz",
        "Abancay",
        "Huancavelica",
        "Cerro de Pasco",
        "Moyobamba",
        "Moquegua",
        "Puerto Maldonado",
        "Tumbes",
        "Cañete",
        "San Vicente de Cañete",
        "Chachapoyas",
    )
}
IRRELEVANT_HOSTS = {
    "support.google.com",
    "support.microsoft.com",
    "zhihu.com",
    "wikipedia.org",
    "tripadvisor.com",
    "tripadvisor.com.pe",
    "booking.com",
    "viajaraperu.com",
}


def host_of(url):
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def rank_link(url, title="", evidence=None, community=None, kind="page"):
    from events.services.discovery import (
        EVENT_HOSTS,
        EVENT_PATH,
        SOCIAL_HOSTS,
        canonical_url,
        is_event_detail,
        meetup_group,
    )

    if not canonical_url(url):
        return 0, "URL no válida"
    host = host_of(url)
    path = urlsplit(url).path.rstrip("/")
    if host == "andresospina.co" and path.startswith("/eventos-ia"):
        return 0, "Revisión de Perú mediante la ficha oficial del organizador"
    if host == "meetup.com":
        if (
            re.search(r"/(?:attendees|photos|members|past|calendar)$", path)
            or "group_past_events" in url
        ):
            return (
                0,
                "Navegación de Meetup o historial; buscar la ficha de la próxima actividad",
            )
        origins = [
            e.get("url", "")
            for e in (evidence or [])
            if not e.get("query")
            and host_of(e.get("url", "")) == host
            and e.get("url") != url
        ]
        if (
            origins
            and all(meetup_group(u) != meetup_group(url) for u in origins)
            and not any(e.get("query") for e in (evidence or []))
        ):
            return (
                0,
                "Recomendación de otro grupo de Meetup; sin relación local acreditada",
            )
    if any(host == h or host.endswith("." + h) for h in IRRELEVANT_HOSTS):
        return (
            0,
            "Soporte, enciclopedia, turismo o foro general; sin convocatoria prioritaria",
        )
    if host in SOCIAL_HOSTS:
        return (
            0,
            "Red social: conservar como pista; buscar convocatoria oficial accesible",
        )
    text = plain(
        title
        + " "
        + urlsplit(url).path
        + " "
        + " ".join(str(e.get("text", ""))[:2000] for e in (evidence or [])[-8:])
    )
    score = 0
    if host in EVENT_HOSTS:
        score += 45
    if host.endswith(".edu.pe"):
        score += 30
    elif host.endswith(".pe"):
        score += 10
    if is_event_detail(url):
        score += 25
    if EVENT_PATH.search(text):
        score += 20
    if classify(text):
        score += 20
    local_hint = re.search(
        r"\b(?:peru|" + "|".join(re.escape(c) for c in sorted(PERU_CITIES)) + r")\b",
        text,
    )
    if local_hint:
        score += 50
    if community:
        score += 15
    if host in EVENT_HOSTS and not local_hint:
        return (
            min(score, 25),
            "Plataforma internacional sin señal peruana en la convocatoria; conservar para revisión",
        )
    months = {
        m: i
        for i, m in enumerate(
            "ene feb mar abr may jun jul ago sep oct nov dic".split(), 1
        )
    }
    dated = re.search(
        r"\b(\d{1,2})\s+(ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)\w*\s+(20\d{2})\b",
        plain(title),
    )
    if dated:
        try:
            if (
                date(int(dated[3]), months[dated[2]], int(dated[1]))
                < timezone.localdate()
            ):
                return max(
                    0, score - 100
                ), "Fecha pasada explícita en el enlace; prioridad reducida"
        except ValueError:
            pass
    years = {int(y) for y in re.findall(r"\b(20\d{2})\b", text)}
    if years and max(years) < timezone.localdate().year:
        score = max(0, score - 70)
        return score, "Anuncio de un año anterior; prioridad reducida"
    if score < 30:
        return (
            score,
            "Faltan señales de convocatoria tecnológica; conservar para revisión",
        )
    return min(score, 200), ""


def rank_backlog():
    from events.models import Event
    from events.services.discovery import canonical_url, meetup_group

    # Events already in the catalogue are maintained by crawl_sources, not probed again.
    published = {
        canonical_url(u).rstrip("/")
        for u in Event.objects.values_list("registration_url", flat=True)
    }
    recent_sources = Source.objects.filter(
        last_attempt__gte=timezone.now() - timedelta(hours=48)
    )
    maintained = {
        canonical_url(u).rstrip("/")
        for u in recent_sources.values_list("url", flat=True)
    }
    meetup_groups = {meetup_group(u) for u in maintained if meetup_group(u)}
    counts = Counter()
    changes = []
    for lead in (
        DiscoveredLink.objects.exclude(state__in=["accepted", "rejected"])
        .select_related("community")
        .iterator()
    ):
        score, reason = rank_link(
            lead.url, lead.title, lead.evidence, lead.community, lead.kind
        )
        if canonical_url(lead.url).rstrip("/") in published:
            score, reason = (
                0,
                "Evento ya guardado; las fuentes registradas se encargan de actualizarlo",
            )
        elif canonical_url(lead.url).rstrip("/") in maintained or (
            meetup_group(lead.url) in meetup_groups
            and not re.search(r"/events/\d+", urlsplit(lead.url).path)
        ):
            score, reason = (
                0,
                "Agenda registrada y consultada recientemente; esperar al rastreo de fuentes",
            )
        if score < 30:
            counts["low_priority"] += 1
        if lead.priority != score or (reason and lead.review_reason != reason):
            lead.priority = score
            if reason:
                lead.review_reason = reason
            changes.append(lead)
    DiscoveredLink.objects.bulk_update(
        changes, ["priority", "review_reason"], batch_size=200
    )
    return counts


def rejection_reason(item, url, source=None):
    if host_of(url) == "andresospina.co" and urlsplit(url).path.startswith("/eventos-ia"):
        return "El directorio requiere verificación en la convocatoria oficial"
    country = plain(item.country).strip()
    if country and country not in {"pe", "per", "peru"}:
        return "Fuera de Perú"
    city = plain(normalize_city(item.city, item.location))
    context = plain(
        f"{item.organizer} {item.description} {item.field_evidence.get('hosts', '')}"
    )
    local = city in PERU_CITIES or (
        country in {"pe", "per", "peru"} and bool(item.city)
    )
    if item.mode == "online":
        local = (
            local
            or host_of(url).endswith(".edu.pe")
            or bool(re.search(r"\bperu\b", context))
        )
        if source and source.community.location:
            local = (
                local or plain(normalize_city(source.community.location)) in PERU_CITIES
            )
    if not local:
        return "Sin evidencia suficiente de ubicación o comunidad peruana"
    if (item.end_date or item.start_date) < timezone.localdate():
        return "Fecha pasada"
    if not item.organizer:
        return "Organizador no publicado"
    if not classify(item.title + " " + item.description):
        return "Tema fuera del catálogo tecnológico"
    if item.status in {"cancelled", "postponed"}:
        return "Evento cancelado o aplazado"
    return ""


def error_category(exc):
    status = getattr(exc, "status", None)
    response = getattr(exc, "response", None)
    if response is not None:
        status = response.status_code
    text = str(exc).lower()
    if isinstance(exc, requests.exceptions.SSLError):
        return "tls"
    if "robots.txt excludes" in text:
        return "robots"
    if "dns" in text:
        return "dns"
    if status:
        return f"http_{status}"
    if isinstance(exc, requests.exceptions.Timeout):
        return "timeout"
    return "extraction_or_network"


def document_links(soup, url, title):
    from events.services.discovery import EVENT_PATH, canonical_url

    assets = [
        urljoin(url, a["href"])
        for a in soup.select("a[href]")
        if urlsplit(urljoin(url, a["href"])).path.lower().endswith(".pdf")
    ]
    if settings.DISCOVERY_OCR_ENABLED and EVENT_PATH.search(
        title + " " + urlsplit(url).path
    ):
        for img in soup.select(
            "main img[src], article img[src], meta[property='og:image']"
        ):
            asset = urljoin(url, img.get("src") or img.get("content", ""))
            if "logo" not in asset.lower():
                assets.append(asset)
    return list(dict.fromkeys(canonical_url(u) for u in assets if canonical_url(u)))[:2]


def claim_lead(urls=None, preferred_urls=None):
    now = timezone.now()
    with transaction.atomic():
        candidates = (
            DiscoveredLink.objects.select_for_update(skip_locked=True)
            .exclude(state__in=["accepted", "rejected"])
            .filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now))
            .filter(Q(lease_until__isnull=True) | Q(lease_until__lte=now))
        )
        candidates = (
            candidates.filter(url__in=urls)
            if urls
            else candidates.filter(priority__gte=30)
        )
        order = []
        if preferred_urls:
            order.append(Case(When(url__in=preferred_urls, then=0), default=1))
        lead = candidates.order_by(*order, "-priority", "-last_seen", "pk").first()
        if lead:
            lead.lease_until = now + timedelta(minutes=15)
            lead.last_checked = now
            # Reserve now; even an interrupted job must not immediately retry.
            lead.next_attempt_at = now + timedelta(hours=48)
            lead.save(update_fields=["lease_until", "last_checked", "next_attempt_at"])
    return lead


def probe_links(limit=16, pages=3, progress=None, urls=None, preferred_urls=None):
    from events.services.crawler import retry_delay
    from events.services.discovery import (
        EVENT_HOSTS,
        can_follow_event,
        canonical_url,
        links_from_html,
        record_relationship,
        remember_link,
    )
    from events.services.http import PublicFetcher, validate_public_url
    from events.services.ingestion import ingest
    from events.services.progressive import extract_page, labelled_relationships

    result = dict(
        checked=0,
        pages=0,
        events=0,
        updated=0,
        sources=0,
        links=0,
        errors=0,
        blocked_leads=0,
        error_categories={},
        review_reasons={},
        low_priority=rank_backlog()["low_priority"],
    )
    reasons, errors = Counter(), Counter()
    for _ in range(max(0, min(limit, 100))):
        lead = claim_lead(urls=urls, preferred_urls=preferred_urls)
        if not lead:
            break
        result["checked"] += 1
        if progress:
            progress(
                f"Revisión {result['checked']}/{limit} · prioridad {lead.priority}: {lead.url}"
            )
        fetcher = PublicFetcher({urlsplit(lead.url).hostname})
        queue, seen, accepted = [(lead.url, 0)], set(), False
        lead_reasons, notes = Counter(), []
        try:
            while queue and len(seen) < max(1, min(pages, 6)):
                url, depth = queue.pop(0)
                identity = canonical_url(url)
                if identity in seen:
                    continue
                seen.add(identity)
                result["pages"] += 1
                try:
                    response = fetcher.get(url)
                    items, soup, note = extract_page(response, None, fetcher, lead=lead)
                    if note:
                        notes.append(note)
                except Exception as exc:
                    if len(seen) == 1:
                        raise
                    errors[error_category(exc)] += 1
                    result["errors"] += 1
                    notes.append(f"{url}: {str(exc)[:250]}")
                    continue
                existing_source = (
                    Source.objects.filter(url=response.url)
                    .select_related("community")
                    .first()
                )
                for item in items:
                    reason = rejection_reason(item, response.url, existing_source)
                    if reason:
                        lead_reasons[reason] += 1
                        continue
                    community = (
                        Community.objects.filter(name__iexact=item.organizer[:240])
                        .order_by("pk")
                        .first()
                    )
                    community, _ = (
                        (community, False)
                        if community
                        else Community.objects.get_or_create(
                            name=item.organizer[:240],
                            defaults={
                                "slug": (slugify(item.organizer)[:200] or "comunidad")
                                + "-"
                                + hashlib.sha256(item.organizer.encode()).hexdigest()[
                                    :8
                                ],
                                "category": "Organizador identificado en convocatoria",
                                "location": item.city,
                            },
                        )
                    )
                    source, new_source = Source.objects.get_or_create(
                        url=response.url,
                        defaults={"community": community, "name": item.title[:240]},
                    )
                    event, created = ingest(
                        item, source, live=True, evidence_url=response.url
                    )
                    # Keep lead snapshots, including OCR errors, without inventing a source.
                    for relation in labelled_relationships(soup, response.url):
                        record_relationship(source, **relation, event=event)
                    result["events"] += int(created)
                    result["updated"] += int(not created)
                    result["sources"] += int(new_source)
                    lead.source, accepted = source, True
                if items and all(
                    rejection_reason(i, response.url, existing_source)
                    == "Fuera de Perú"
                    for i in items
                ):
                    # Do not expand recommendations from a foreign event/calendar.
                    continue
                following = []
                links = list(links_from_html(str(soup), response.url))[:100]
                # Structured calendars may advertise event URLs without HTML anchors.
                links.extend(
                    (i.url, i.title, "event")
                    for i in items
                    if i.url != response.url and (i.end_date or i.start_date) >= timezone.localdate()
                )
                for target, title, kind in links:
                    link = remember_link(
                        target,
                        title,
                        {
                            "url": response.url,
                            "text": title,
                            "checked_at": timezone.now().isoformat(),
                        },
                        kind=kind,
                    )
                    result["links"] += int(bool(link and link.was_created))
                    if (
                        link
                        and depth < 2
                        and kind == "event"
                        and link.priority >= 30
                        and can_follow_event(lead.url, target)
                        and (
                            host_of(target) == host_of(lead.url)
                            or host_of(target) in EVENT_HOSTS
                        )
                    ):
                        following.append((link.priority, target))
                # PDFs can contain text without OCR; poster OCR is a fallback only.
                if not items and depth < 2:
                    following += [
                        (100, a) for a in document_links(soup, response.url, lead.title)
                    ]
                for _, target in sorted(following, reverse=True):
                    if canonical_url(target) in seen or target in {u for u, _ in queue}:
                        continue
                    host = urlsplit(target).hostname
                    try:
                        validate_public_url(target, {host})
                    except ValueError:
                        continue
                    fetcher.allowed_hosts.add(host)
                    queue.append((target, depth + 1))
            lead.state = "accepted" if accepted else "review"
            lead.failure_count = 0
            if not accepted and not lead_reasons:
                lead_reasons[
                    "Sin convocatoria con fecha completa y organizador; evidencia guardada"
                ] += 1
            lead.review_reason = (
                "; ".join(lead_reasons) if not accepted else "Convocatoria verificada"
            )[:500]
            if (
                not accepted
                and lead_reasons
                and set(lead_reasons) <= {"Fuera de Perú", "Fecha pasada"}
            ):
                lead.next_attempt_at = timezone.now() + timedelta(days=30)
            reasons.update(lead_reasons)
        except Exception as exc:
            result["errors"] += 1
            result["blocked_leads"] += 1
            category = error_category(exc)
            errors[category] += 1
            lead.failure_count += 1
            _, delay = retry_delay(exc, lead.failure_count)
            if category == "robots":
                delay = timedelta(days=30)
            lead.next_attempt_at = timezone.now() + delay
            lead.state, lead.review_reason = "blocked", f"{category}: {str(exc)[:450]}"
            notes.append(lead.review_reason)
        finally:
            fetcher.session.close()
            lead.evidence = (
                lead.evidence
                + [
                    {
                        "url": lead.url,
                        "checked_at": timezone.now().isoformat(),
                        "review": lead.review_reason,
                        "notes": notes[:8],
                    }
                ]
            )[-40:]
            lead.lease_until = None
            lead.save(
                update_fields=[
                    "source",
                    "state",
                    "review_reason",
                    "failure_count",
                    "next_attempt_at",
                    "lease_until",
                    "evidence",
                ]
            )
    result["error_categories"], result["review_reasons"] = dict(errors), dict(reasons)
    return result
