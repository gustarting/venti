"""A small, paced SearXNG workload with durable provider health."""

import hashlib
import time
from collections import Counter, deque
from datetime import timedelta

import requests
from django.conf import settings
from django.db import transaction
from django.db.models import F, Max, Q
from django.utils import timezone

from events.models import RateLimitBucket, SearchEngineState, SearchQuery


class SearXNG:
    def __init__(self, endpoint=None):
        self.endpoint = (endpoint or settings.SEARXNG_URL).rstrip("/")
        if not self.endpoint:
            raise ValueError("Configura SEARXNG_URL o inicia ./scripts/search.sh")
        self.session = requests.Session()
        self.session.trust_env = False
        self.engine_errors = {}

    def search(self, query, limit=10, engine=None):
        self.engine_errors = {}
        response = self.session.get(
            self.endpoint + "/search",
            params={
                "q": query,
                "format": "json",
                "language": "es-PE",
                # SearXNG adds category engines to an explicit engine list.
                # Omitting categories is essential to actually send ONE query.
                "safesearch": 0,
                "engines": engine or settings.SEARXNG_ENGINES[0],
            },
            timeout=(5, 35),
            allow_redirects=False,
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            raise ValueError("SearXNG debe permitir search.formats: [html, json]")
        for failure in data.get("unresponsive_engines", []):
            if isinstance(failure, (list, tuple)) and len(failure) >= 2:
                self.engine_errors[str(failure[0])] = str(failure[1])[:1000]
        return [hit for hit in data["results"] if isinstance(hit, dict)][:limit]

    def close(self):
        self.session.close()


def engine_key(endpoint, name):
    return hashlib.sha256(f"searx:{endpoint}:{name}".encode()).hexdigest()


def reserve_engine(endpoint):
    """Reserve one engine and one shared time slot across CLI/Celery workers."""
    names = settings.SEARXNG_ENGINES
    if not names:
        raise ValueError("SEARXNG_ENGINES debe contener al menos un motor")
    with transaction.atomic():
        gate, _ = RateLimitBucket.objects.get_or_create(
            key=engine_key(endpoint, "__pace__"),
            defaults={"expires_at": timezone.now()},
        )
        gate = RateLimitBucket.objects.select_for_update().get(pk=gate.pk)
        rows = []
        for name in names:
            row, _ = SearchEngineState.objects.get_or_create(
                key=engine_key(endpoint, name),
                defaults={"name": name},
            )
            rows.append(row)
        now = timezone.now()
        # A healthy provider's normal pacing delay is not a provider outage.
        # Reserve a near-future slot instead of ending a batch a few milliseconds
        # before the next provider becomes available. Failed providers keep their
        # full cooldown, and the 90-second in-flight lease stays out of this window.
        ready = [
            r for r in rows
            if not r.next_attempt_at or r.next_attempt_at <= now
            or (not r.error and r.next_attempt_at <= now + timedelta(seconds=45))
        ]
        if not ready or gate.expires_at > now + timedelta(seconds=45):
            return None, 0
        ready.sort(
            key=lambda r: (
                max(now, r.next_attempt_at or now),
                r.last_attempt is not None,
                r.last_attempt or now,
                names.index(r.name),
            )
        )
        chosen = ready[0]
        slot = max(now, gate.expires_at, chosen.next_attempt_at or now)
        gate.expires_at = slot + timedelta(seconds=settings.SEARXNG_INTERVAL)
        gate.save(update_fields=["expires_at"])
        chosen.last_attempt = slot
        # A second process must not reuse an engine while the request is in flight.
        chosen.next_attempt_at = slot + timedelta(seconds=90)
        chosen.save(update_fields=["last_attempt", "next_attempt_at"])
    return chosen, max(0, (slot - timezone.now()).total_seconds())


def finish_engine(engine, error=""):
    engine.error = error[:1000]
    if error:
        engine.failures += 1
        lower = error.lower()
        base = (
            3600
            if "captcha" in lower
            else 900
            if any(
                s in lower
                for s in ("429", "toomany", "too many", "unusual", "access denied")
            )
            else 300
        )
        delay = min(86400, base * 2 ** min(engine.failures - 1, 6))
    else:
        engine.failures = 0
        delay = settings.SEARXNG_INTERVAL
    engine.next_attempt_at = timezone.now() + timedelta(seconds=delay)
    engine.save(update_fields=["error", "failures", "next_attempt_at"])


def query_batch(limit, family=None):
    due = SearchQuery.objects.filter(
        Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=timezone.now())
    )
    if family:
        due = due.filter(family=family)
    # A small batch covers topics AND communities instead of exhausting one family.
    due_families = due.values_list("family", flat=True).distinct()
    families = list(
        SearchQuery.objects.filter(family__in=due_families)
        .values("family")
        .annotate(latest=Max("last_attempt"))
        .order_by(F("latest").asc(nulls_first=True), "family")
        .values_list("family", flat=True)
    )
    queues = [
        deque(
            due.filter(family=f).order_by(
                "-priority", F("last_attempt").asc(nulls_first=True), "pk"
            )[:limit]
        )
        for f in families
    ]
    result = []
    while len(result) < limit and any(queues):
        for queue in queues:
            if queue and len(result) < limit:
                result.append(queue.popleft())
    return result


def discover(limit=8, family=None, progress=None, on_link=None):
    from events.services.discovery import (
        canonical_url,
        is_event_detail,
        remember_link,
        seed_queries,
    )
    from events.services.leads import rank_link

    result = dict(
        queries=0,
        links=0,
        new_links=0,
        duplicates=0,
        discarded=0,
        errors=0,
        partial_queries=0,
        engine_errors={},
        stopped="",
    )
    limit = max(0, min(limit, 100))
    if not limit:
        return result
    seed_queries()
    client = SearXNG()
    seen = set()
    discarded = Counter()
    try:
        for query in query_batch(limit, family):
            engine, wait = reserve_engine(client.endpoint)
            if engine is None:
                result["stopped"] = (
                    "Motores en espera; se continúa con las fuentes y enlaces guardados."
                )
                break
            if wait:
                time.sleep(wait)
            old_attempt = query.last_attempt
            query.last_attempt = timezone.now()
            query.next_attempt_at = query.last_attempt + timedelta(hours=48)
            if not SearchQuery.objects.filter(
                pk=query.pk, last_attempt=old_attempt
            ).update(
                last_attempt=query.last_attempt,
                next_attempt_at=query.next_attempt_at,
            ):
                finish_engine(engine)
                continue  # Another worker already claimed this query.
            result["queries"] += 1
            if progress:
                progress(
                    f"Búsqueda {result['queries']}/{limit} · {engine.name}: {query.query}"
                )
            try:
                hits = client.search(query.query, engine=engine.name)
                failures = client.engine_errors
                result["engine_errors"].update(failures)
                error = failures.get(engine.name, "")
                finish_engine(engine, error)
                if failures:
                    result["partial_queries"] += 1
                query.state = "partial" if failures else "ok"
                query.error = "; ".join(f"{k}: {v}" for k, v in failures.items())[:1000]
                query.result_count = len(hits)
                if failures and not hits:
                    query.next_attempt_at = engine.next_attempt_at
                for hit in hits:
                    url = canonical_url(hit.get("url", ""))
                    if not url:
                        result["discarded"] += 1
                        discarded["URL no válida"] += 1
                        continue
                    evidence = {
                        "query": query.query,
                        "url": url,
                        "text": str(hit.get("content", ""))[:2000],
                        "engine": engine.name,
                        "checked_at": query.last_attempt.isoformat(),
                        "city": query.city,
                    }
                    kind = "event" if is_event_detail(url) else "page"
                    score, reason = rank_link(
                        url,
                        str(hit.get("title", "")),
                        [evidence],
                        query.community,
                        kind,
                    )
                    if score < 30:
                        result["discarded"] += 1
                        discarded[reason or "Prioridad insuficiente"] += 1
                        continue
                    link = remember_link(
                        url,
                        str(hit.get("title", "")),
                        evidence,
                        community=query.community,
                        kind=kind,
                    )
                    if not link.was_created:
                        result["duplicates"] += 1
                    else:
                        result["new_links"] += 1
                    seen.add(url)
                    if on_link:
                        on_link(url)
            except (requests.RequestException, ValueError) as exc:
                query.state, query.error, query.result_count = (
                    "error",
                    str(exc)[:1000],
                    0,
                )
                finish_engine(engine, query.error)
                query.next_attempt_at = engine.next_attempt_at
                result["errors"] += 1
            query.save(
                update_fields=[
                    "last_attempt",
                    "next_attempt_at",
                    "state",
                    "error",
                    "result_count",
                ]
            )
            if result["errors"] >= 2:
                result["stopped"] = (
                    "La API de búsqueda no responde; se continúa con las fuentes guardadas."
                )
                break
    finally:
        client.close()
    result["links"] = len(seen)
    result["discard_reasons"] = dict(discarded)
    result["cooldowns"] = list(
        SearchEngineState.objects.filter(
            key__in=[
                engine_key(client.endpoint, name) for name in settings.SEARXNG_ENGINES
            ],
            failures__gt=0,
        ).values("name", "error", "next_attempt_at")
    )
    for row in result["cooldowns"]:
        row["next_attempt_at"] = row["next_attempt_at"].isoformat()
    return result
