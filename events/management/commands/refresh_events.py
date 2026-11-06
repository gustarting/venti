import json
from pathlib import Path

from django.core.management.base import BaseCommand

from events.services.refresh import refresh_events


class Command(BaseCommand):
    help = "Actualiza agendas conocidas, busca con pausas y valida los mejores enlaces."

    def add_arguments(self, parser):
        parser.add_argument("--sources", type=int, default=8)
        parser.add_argument("--searches", type=int, default=8)
        parser.add_argument("--leads", type=int, default=16)
        parser.add_argument("--pages", type=int, default=3)
        parser.add_argument(
            "--output", help="Guardar informe JSON además de mostrarlo."
        )

    def handle(self, **options):
        result = refresh_events(
            **{key: options[key] for key in ("sources", "searches", "leads", "pages")},
            progress=self.stdout.write,
        )
        text = json.dumps(result, ensure_ascii=False, indent=2)
        if options["output"]:
            Path(options["output"]).write_text(text + "\n")
        self.stdout.write(text)
        created = result["agendas"]["created"] + result["validation"]["events"]
        self.stdout.write(
            self.style.SUCCESS(
                f"Finalizado: {created} eventos nuevos. Recarga la web con F5."
            )
        )
