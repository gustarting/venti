"""Add reviewed public findings without overwriting the user's event records."""

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify

from events.locations import normalize_city
from events.models import Community, Event, Evidence, Source
from events.services.ingestion import ingest, normalize
from events.services.research import candidate_from_dict


def link_identity(url):
    parts = urlsplit(url)
    host = (parts.hostname or "").removeprefix("www.")
    if host.startswith("eventbrite."):
        match = re.search(
            r"(?:tickets|entradas|registration|registro|biglietti)-(\d+)", parts.path
        )
        if match:
            return "eventbrite:" + match[1]
    if host == "lu.ma":
        host = "luma.com"
    return urlunsplit(("https", host, parts.path.rstrip("/"), "", ""))


class Command(BaseCommand):
    help = "Añade la investigación de plataformas; conserva todos los campos de eventos existentes."

    def add_arguments(self, parser):
        parser.add_argument(
            "--path", default=str(settings.BASE_DIR / "data/platform_research.json")
        )
        parser.add_argument(
            "--refresh-existing",
            action="store_true",
            help="Aplica los datos revisados a coincidencias existentes; conserva sus IDs.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        path = Path(options["path"])
        if not path.exists():
            raise CommandError(
                "No se encuentra el registro de investigación de plataformas"
            )
        data = json.loads(path.read_text())
        sources = {}
        for row in data["sources"]:
            source = Source.objects.filter(url=row["url"]).first()
            if not source:
                community, _ = Community.objects.get_or_create(
                    name=row.get("community") or row["name"],
                    defaults={
                        "slug": slugify(row.get("community") or row["name"])[:200]
                        + "-"
                        + hashlib.sha256(row["url"].encode()).hexdigest()[:8],
                        "website": row.get("website") or row["url"],
                        "location": row.get("city", ""),
                        "description": row.get("description", ""),
                    },
                )
                source = Source.objects.create(
                    url=row["url"],
                    community=community,
                    name=row["name"],
                    adapter=row.get("adapter", "jsonld"),
                    enabled=row.get("enabled", False),
                )
            checked = parse_datetime(row["checked_at"])
            if not checked or checked.tzinfo is None:
                raise CommandError("Cada consulta necesita fecha y zona horaria")
            if not source.last_attempt or checked >= source.last_attempt:
                source.last_attempt = checked
                source.state = row.get("state", "ok")
                source.note = row.get("note", "Consulta pública documentada.")
                if source.state in ("ok", "empty"):
                    source.last_success = checked
                source.save(
                    update_fields=["last_attempt", "state", "note", "last_success"]
                )
            sources[row["url"]] = source
        existing = list(Event.objects.all())
        shared_links = Counter(
            link_identity(row["candidate"]["url"]) for row in data["events"]
        )
        created_count = preserved = evidence_count = 0
        for row in data["events"]:
            item = candidate_from_dict(row["candidate"])
            source = sources[row["source_url"]]
            checked = parse_datetime(row["checked_at"])
            if not checked or checked.tzinfo is None:
                raise CommandError(
                    "Cada evento necesita fecha de consulta con zona horaria"
                )
            identity = link_identity(item.url)
            city = normalize_city(item.city, item.location)
            compatible = [
                e
                for e in existing
                if not city or not e.city or normalize_city(e.city, e.location) == city
            ]
            matches = [
                e
                for e in compatible
                if normalize(e.title) == normalize(item.title)
                and e.start_date == item.start_date
            ]
            if not matches and shared_links[identity] == 1:
                matches = [
                    e
                    for e in compatible
                    if link_identity(e.registration_url) == identity
                    and e.start_date.year == item.start_date.year
                ]
            if row.get("match") and not matches:
                match = row["match"]
                matches = [
                    e
                    for e in existing
                    if e.title == match["title"]
                    and e.start_date.isoformat() == match["start_date"]
                ]
            event = matches[0] if len(matches) == 1 else None
            if len(matches) > 1:
                canonicals = {e.superseded_by_id or e.pk for e in matches}
                if len(canonicals) == 1:
                    event = Event.objects.get(pk=canonicals.pop())
                else:
                    raise CommandError(
                        f"Coincidencia ambigua: {item.title}; revisar antes de importar"
                    )
            if event:
                event = event.superseded_by or event
                if options["refresh_existing"] and (
                    not event.verified_at or checked > event.verified_at
                ):
                    event, _ = ingest(
                        item,
                        source,
                        live=True,
                        checked_at=checked,
                        existing_event=event,
                        evidence_url=row.get("evidence_url") or row["source_url"],
                    )
                    if row.get("summary"):
                        event.description = row["summary"]
                        event.save(update_fields=["description"])
                preserved += 1
            else:
                event, created = ingest(
                    item, source, live=False, checked_at=checked, preserve_existing=True
                )
                if created:
                    event.description = (
                        row.get("summary")
                        or f"{item.title}. Convocatoria de {item.organizer or source.community.name}; consulta la fuente para la agenda y las condiciones de participación."
                    )
                    event.verified_at = checked
                    event.save(update_fields=["description", "verified_at"])
                    # ingest's default evidence URL is the registration URL. The page
                    # actually consulted can be a separate public directory entry.
                    event.evidence.filter(
                        source=source, url=item.url, live=False
                    ).delete()
                    existing.append(event)
                    created_count += 1
                else:
                    preserved += 1
            evidence_url = row.get("evidence_url") or row["source_url"]
            evidence, made = Evidence.objects.get_or_create(
                event=event,
                source=source,
                url=evidence_url,
                defaults={
                    "checked_at": checked,
                    "live": True,
                    "extracted": item.payload(),
                },
            )
            if not made and checked >= evidence.checked_at:
                evidence.checked_at, evidence.live, evidence.extracted = (
                    checked,
                    True,
                    item.payload(),
                )
                evidence.save(update_fields=["checked_at", "live", "extracted"])
            evidence_count += int(made)
        action = (
            "registros existentes revisados"
            if options["refresh_existing"]
            else "registros conservados"
        )
        self.stdout.write(
            f"{created_count} eventos nuevos; {preserved} {action}; {evidence_count} evidencias añadidas; {len(sources)} fuentes documentadas."
        )
