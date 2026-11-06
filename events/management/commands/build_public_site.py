import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from events.services.public_snapshot import SNAPSHOT_PATH, restore_public_snapshot
from events.services.static_site import build_static_site


class Command(BaseCommand):
    help = "Genera la web desde los datos públicos, exclusivamente en una base temporal de construcción."

    def add_arguments(self, parser):
        parser.add_argument("--snapshot", default=str(SNAPSHOT_PATH))
        parser.add_argument("--output")
        parser.add_argument("--site-url")
        parser.add_argument("--ga4-id")

    def handle(self, **options):
        try:
            data = json.loads(Path(options["snapshot"]).read_text())
            restore_public_snapshot(data)
            report = build_static_site(
                output=options["output"],
                site_url=options["site_url"],
                ga4_id=options["ga4_id"],
                refresh_private=False,
                persist_config=False,
            )
            if report["events"] != len(data["events"]):
                raise ValueError(
                    "La cantidad de eventos generados no coincide con la exportación."
                )
        except (ValueError, TypeError, OSError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
