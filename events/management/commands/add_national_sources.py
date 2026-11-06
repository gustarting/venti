from django.core.management.base import BaseCommand
from django.utils.text import slugify
from events.models import Community, Source

SOURCES = [
    ("GDG Piura", "https://gdg.community.dev/gdg-piura/", "Piura", "bevy", 7),
    ("Piura AI", "https://piura-ai.org/", "Piura", "jsonld", 16),
    ("Peruanos.dev", "https://www.peruanos.dev/events", "Perú", "jsonld", 8),
    ("Hackathon Piura Innova", "https://piurainnova.com/", "Piura", "jsonld", 10),
]


class Command(BaseCommand):
    help = "Añade fuentes nacionales encontradas mediante investigación pública."

    def handle(self, *a, **o):
        for name, url, city, adapter, priority in SOURCES:
            c, _ = Community.objects.get_or_create(
                name=name,
                defaults={
                    "slug": slugify(name),
                    "website": url,
                    "location": city,
                    "description": "Comunidad o agenda pública de tecnología del Perú",
                },
            )
            Source.objects.update_or_create(
                url=url,
                defaults={
                    "community": c,
                    "name": name,
                    "adapter": adapter,
                    "priority": priority,
                    "enabled": True,
                },
            )
        self.stdout.write("Fuentes nacionales registradas.")
