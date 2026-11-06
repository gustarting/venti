import json
from pathlib import Path
from datetime import date
from django.core.management.base import BaseCommand
from django.conf import settings
from django.utils.text import slugify
from events.models import Topic, Community, Source
from events.topics import TOPICS, classify
from events.services.extractors import Candidate, timestamp
from events.services.ingestion import ingest

OVERRIDES = {
    "Crafter Station": ("https://crafter.run/es/events", "crafter", 1),
    "GDG Lima": ("https://gdg.community.dev/gdg-lima/", "bevy", 2),
    "GDG Cloud Lima": ("https://gdg.community.dev/gdg-cloud-lima/", "bevy", 3),
    "GDG Open": ("https://gdg.community.dev/gdg-open/", "bevy", 4),
    "Takernal Community": (
        "https://www.takernalcommunity.org/choco-devs-2026",
        "takernal",
        5,
    ),
    "Python Perú": ("https://www.meetup.com/es-es/pythonperu/", "jsonld", 8),
    "My Agents LATAM (antes My Bots LATAM)": (
        "https://www.meetup.com/es-es/my-bots-latam/",
        "jsonld",
        7,
    ),
    "AWS User Group Perú": ("https://www.meetup.com/es-es/awsperu/", "jsonld", 8),
    "Lima Databricks User Group": (
        "https://usergroups.databricks.com/lima-databricks-user-group/",
        "jsonld",
        10,
    ),
    "Global AI Lima": ("https://globalai.community/chapters/lima/", "jsonld", 10),
    "Cloud Experts Community": ("https://www.meetup.com/cloudexpertsc/", "jsonld", 11),
    "ProductTank Lima": ("https://www.meetup.com/producttank-lima/", "jsonld", 12),
    "Hablemos de Testing": (
        "https://www.meetup.com/hablemos-de-testing/",
        "jsonld",
        13,
    ),
    "Microsoft User Group Perú": ("https://www.meetup.com/msperu/", "jsonld", 14),
    "Red Hat User Group Perú": (
        "https://www.meetup.com/es-es/red-hat-user-group-peru/",
        "jsonld",
        15,
    ),
    "Ethereum Lima": ("https://www.ethlima.org/events", "jsonld", 16),
}


class Command(BaseCommand):
    help = "Importa las fuentes locales sin confundir registros históricos con verificación actual."

    def add_arguments(self, p):
        p.add_argument(
            "--path", default=str(settings.BASE_DIR / "data/legacy_directory.json")
        )

    def handle(self, *a, **o):
        data = json.loads(Path(o["path"]).read_text())
        for i, (name, _) in enumerate(TOPICS):
            Topic.objects.update_or_create(
                name=name, defaults={"slug": slugify(name), "order": i}
            )
        lookup = {}
        for r in data["records"]:
            c, _ = Community.objects.update_or_create(
                name=r["name"],
                defaults={
                    "slug": slugify(r["name"])[:220] + "-" + r["id"].lower(),
                    "website": r["channel"].split(";")[0].strip(),
                    "description": r["topic"],
                    "location": r["place"],
                    "category": r["category"],
                    "legacy_id": r["id"],
                },
            )
            c.topics.set(Topic.objects.filter(name__in=classify(r["topic"])))
            url, adapter, priority = OVERRIDES.get(c.name, (c.website, "jsonld", 40))
            enabled = not any(
                x in url
                for x in [
                    "linkedin.com",
                    "instagram.com",
                    "facebook.com",
                    "discord.",
                    "computerweekly.com",
                ]
            )
            Source.objects.get_or_create(
                url=url,
                defaults={
                    "community": c,
                    "name": c.name,
                    "adapter": adapter,
                    "priority": priority,
                    "enabled": enabled,
                },
            )
            lookup[c.name] = c
        # Larger national discovery calendar and public universities, in addition to original communities.
        c, _ = Community.objects.get_or_create(
            name="Perú Tech Week",
            defaults={
                "slug": "peru-tech-week",
                "website": "https://techweek.pe/",
                "location": "Perú",
                "description": "Agenda nacional de tecnología e innovación",
            },
        )
        Source.objects.update_or_create(
            url=c.website,
            defaults={
                "community": c,
                "name": c.name,
                "priority": 6,
                "adapter": "techweek",
            },
        )
        count = 0
        for row in data["events"]:
            day, at = timestamp(row[2].split("/")[0])
            if not day:
                continue
            end, _ = timestamp(row[2].split("/")[-1])
            c = lookup.get(row[1]) or next(
                (v for k, v in lookup.items() if row[1].split(" / ")[0] in k), None
            )
            if c is None:
                existing = Source.objects.filter(url=row[6]).first()
                c = (
                    existing.community
                    if existing
                    else Community.objects.get_or_create(
                        name=row[1],
                        defaults={
                            "slug": slugify(row[1]) + "-organizador",
                            "website": row[6],
                            "location": row[3],
                        },
                    )[0]
                )
            source, _ = Source.objects.get_or_create(
                url=row[6], defaults={"community": c, "name": row[1], "priority": 60}
            )
            item = Candidate(
                row[0],
                day,
                row[6],
                end_date=end,
                organizer=row[1],
                location=row[3],
                mode="online" if "virtual" in row[4].lower() else "unknown",
                format=row[4],
                status="tentative" if "tentativa" in row[5].lower() else "announced",
            )
            event, _ = ingest(item, source, live=False)
            if not event.verified_at:
                event.community = c
                event.organizer = row[1]
                event.notes = f"Importado del directorio consultado el {data['cutoff']}. Reconfirmar fecha, sede, precio e inscripción."
                event.save(update_fields=["notes", "community", "organizer"])
            count += 1
        self.stdout.write(
            f"{Community.objects.count()} entidades, {Source.objects.count()} fuentes, {Topic.objects.count()} temas. {count} eventos históricos importados con verificación pendiente."
        )
