from pathlib import Path
import json
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify
from django.db import transaction
from events.models import Community, Source, Topic, Event
from events.topics import TOPICS, classify
from events.locations import normalize_city
from events.kinds import classify_kind
from events.services.ingestion import ingest
from events.services.research import candidate_from_dict


class Command(BaseCommand):
    help = "Importa la investigación nacional, preservando la fecha real y los anuncios pendientes."

    def add_arguments(self, parser):
        parser.add_argument(
            "--path", default=str(settings.BASE_DIR / "data/national_research.json")
        )

    @transaction.atomic
    def handle(self, *args, **options):
        path = Path(options["path"])
        if not path.exists():
            raise CommandError("No se encuentra el registro de investigación")
        data = json.loads(path.read_text())
        for i, (name, _) in enumerate(TOPICS):
            Topic.objects.update_or_create(
                name=name, defaults={"slug": slugify(name), "order": i}
            )
        sources = {}
        for row in data["sources"]:
            name = row.get("community", row["name"])
            community, _ = Community.objects.get_or_create(
                name=name,
                defaults={
                    "slug": slugify(name)[:210] + "-nacional",
                    "website": row["url"],
                    "location": row.get("city", "Perú"),
                    "description": row.get("description", ""),
                },
            )
            community.topics.add(
                *Topic.objects.filter(name__in=classify(row.get("description", "")))
            )
            source, created = Source.objects.get_or_create(
                url=row["url"], defaults={"community": community, "name": row["name"]}
            )
            source.adapter = row.get("adapter", "jsonld")
            source.enabled = row.get("enabled", True)
            source.priority = row.get("priority", 15)
            checked = parse_datetime(row.get("checked_at", ""))
            if checked and (not source.last_attempt or checked >= source.last_attempt):
                source.last_attempt = checked
                source.state = row.get("state", "ok")
                source.note = row.get(
                    "note", "Página pública revisada en la investigación nacional."
                )
                if source.state in ("ok", "empty"):
                    source.last_success = checked
            source.save()
            sources[row["url"]] = source
        count = 0
        for row in data["events"]:
            source = sources.get(row["source_url"]) or Source.objects.get(
                url=row["source_url"]
            )
            item = candidate_from_dict(row["candidate"])
            checked = parse_datetime(row.get("checked_at", data["researched_at"]))
            if not checked or not checked.tzinfo:
                raise CommandError(
                    "La evidencia requiere una fecha de consulta con zona horaria"
                )
            event, _ = ingest(item, source, live=True, checked_at=checked)
            if row.get("summary") and event.verified_at <= checked:
                event.description = row["summary"]
                event.save(update_fields=["description"])
            count += 1
        # Normalize historical records without relabeling their evidence as live.
        for event in Event.objects.iterator():
            city = normalize_city(event.city, event.location)
            kind = (
                classify_kind(event.title, event.format)
                if event.kind == "other"
                else event.kind
            )
            price = (
                "paid"
                if event.price == "unknown" and "pago" in event.format.lower()
                else event.price
            )
            if (city, kind, price) != (event.city, event.kind, event.price):
                event.city, event.kind, event.price = city, kind, price
                event.save(update_fields=["city", "kind", "price"])
        self.stdout.write(
            f"{len(sources)} fuentes nacionales registradas; {count} convocatorias con evidencia y {len(data.get('pending', []))} hallazgos pendientes conservados."
        )
