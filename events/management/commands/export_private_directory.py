from django.core.management.base import BaseCommand

from events.services.private_directory import export_private_directory


class Command(BaseCommand):
    help = "Actualiza los archivos HTML y Markdown privados del directorio, fuera de la web."

    def handle(self, **options):
        result = export_private_directory()
        self.stdout.write(
            f"{result['communities']} comunidades en {result['html']} y {result['markdown']}"
        )
