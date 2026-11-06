import hashlib
import json
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify

from events.models import Community, Event, Source, Topic
from events.services.discovery import canonical_url, record_relationship, remember_link
from events.services.progressive import snapshot


class Command(BaseCommand):
    help = "Carga la ampliación verificada de comunidades, canales, relaciones y eventos sin cambiar la interfaz."

    def add_arguments(self, parser):
        parser.add_argument(
            "--path", default=str(settings.BASE_DIR / "data/discovery_research.json")
        )

    @transaction.atomic
    def handle(self, **options):
        data = json.loads(Path(options["path"]).read_text())
        communities_added = sources_added = 0
        for row in data.get("communities", []):
            community, created = Community.objects.get_or_create(
                name=row["name"],
                defaults={
                    "slug": (slugify(row["name"])[:200] or "comunidad")
                    + "-"
                    + hashlib.sha256(row["name"].encode()).hexdigest()[:8]
                },
            )
            communities_added += int(created)
            for field in ("website", "description", "location", "category"):
                if row.get(field):
                    setattr(community, field, row[field])
            for field in ("social_links", "universities", "research_notes"):
                current = getattr(community, field)
                for entry in row.get(field, []):
                    if not entry.get("evidence_url"):
                        raise CommandError(
                            f"Falta evidencia para {community.name}: {field}"
                        )
                    identity = (
                        entry.get("url") or entry.get("name") or entry["evidence_url"]
                    )
                    current = [
                        x
                        for x in current
                        if (x.get("url") or x.get("name") or x.get("evidence_url"))
                        != identity
                    ]
                    current.append(entry)
                setattr(community, field, current)
            community.save()
            community.topics.add(*Topic.objects.filter(name__in=row.get("topics", [])))
        for row in data.get("sources", []):
            checked = parse_datetime(row["checked_at"])
            if not checked or checked.tzinfo is None or not canonical_url(row["url"]):
                raise CommandError(
                    "Fuente sin URL pública o fecha de consulta con zona horaria"
                )
            community = Community.objects.get(name=row["community"])
            source, created = Source.objects.get_or_create(
                url=row["url"],
                defaults={
                    "community": community,
                    "name": row["name"][:240],
                    "adapter": row.get("adapter", "jsonld"),
                    "enabled": row.get("enabled", True),
                },
            )
            sources_added += int(created)
            # Explicitly reviewed crawl configuration; never repoint historical evidence.
            for field in ("allowed_hosts", "enabled", "adapter"):
                if field in row:
                    setattr(source, field, row[field])
            source.save()
        call_command("import_discovery", path=options["path"], stdout=self.stdout)
        for row in data.get("relations", []):
            source = Source.objects.get(url=row["source_url"])
            event = None
            if row.get("event_title"):
                event = Event.objects.filter(
                    title=row["event_title"], start_date=row["event_date"]
                ).first()
                if not event:
                    raise CommandError(
                        "No se encontró el evento de una relación revisada"
                    )
            record_relationship(
                source,
                row["role"],
                row["name"],
                row.get("url", ""),
                row["evidence_url"],
                row["evidence_text"],
                event=event,
                field_path=row.get("field_path", "revisión de página oficial"),
                checked_at=parse_datetime(row["checked_at"]),
            )
        for row in data.get("links", []):
            remember_link(
                row["url"],
                row.get("title", ""),
                row["evidence"],
                kind=row.get("kind", "page"),
            )
        for row in data.get("events", []):
            original = row["candidate"].get("original_text")
            if original:
                source = Source.objects.get(url=row["source_url"])
                saved = snapshot(
                    source,
                    row.get("evidence_url") or source.url,
                    original,
                    "reviewed",
                    {"checked_at": row["checked_at"]},
                )
                saved.checked_at = parse_datetime(row["checked_at"])
                saved.save(update_fields=["checked_at"])
        self.stdout.write(
            f"{communities_added} comunidades nuevas; {sources_added} fuentes añadidas; {len(data.get('relations', []))} relaciones documentadas."
        )
        from events.services.private_directory import refresh_private_after_commit

        refresh_private_after_commit()
