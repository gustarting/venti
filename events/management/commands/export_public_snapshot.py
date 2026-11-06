import json

from django.core.management.base import BaseCommand, CommandError

from events.services.public_snapshot import SNAPSHOT_PATH, export_public_snapshot


class Command(BaseCommand):
    help = "Exporta solo los eventos publicados y sus datos públicos para GitHub."

    def add_arguments(self, parser):
        parser.add_argument("--output", default=str(SNAPSHOT_PATH))

    def handle(self, **options):
        try:
            report = export_public_snapshot(options["output"])
        except (ValueError, TypeError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
