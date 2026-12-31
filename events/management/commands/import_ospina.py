import json
from pathlib import Path

from django.core.management.base import BaseCommand

from events.services.ospina import scan


class Command(BaseCommand):
    help = "Revisa todos los eventos de Perú de Andrés Ospina en sus enlaces oficiales."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply", action="store_true", help="Guarda los eventos verificados."
        )
        parser.add_argument(
            "--json", help="Guarda el informe con las fichas y sus enlaces oficiales."
        )

    def handle(self, **options):
        report = scan(apply=options["apply"], progress=self.stdout.write)
        if options["json"]:
            Path(options["json"]).write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n"
            )
        self.stdout.write(
            f"Revisados: {report['checked']}. Nuevos: {report['created']}. "
            f"Existentes: {report['updated']}. Pendientes: {report['pending']}. "
            f"Errores: {report['errors']}."
        )
