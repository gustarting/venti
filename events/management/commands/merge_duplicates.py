from django.core.management.base import BaseCommand
from django.db import transaction

from events.models import Event
from events.services.duplicates import choose_winner, find_groups, merge_into


class Command(BaseCommand):
    help = (
        "Detecta próximos eventos repetidos (mismo enlace, o misma ciudad, hora y "
        "título parecido) y conserva solo el anuncio más completo."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Oculta los repetidos tras el conservado; sin esto solo informa.",
        )

    @transaction.atomic
    def handle(self, **options):
        events = (
            Event.objects.upcoming()
            .filter(superseded_by__isnull=True)
            .prefetch_related("topics", "evidence")
        )
        groups = find_groups(events)
        merged = 0
        for group in groups:
            winner = choose_winner(group)
            self.stdout.write(f"{winner.start_date} {winner.city or 'sin ciudad'}")
            self.stdout.write(f"  conserva: [{winner.pk}] {winner.title}")
            self.stdout.write(f"            {winner.registration_url}")
            for event in sorted(group, key=lambda e: e.pk):
                if event.pk != winner.pk:
                    self.stdout.write(f"  oculta:   [{event.pk}] {event.title}")
                    self.stdout.write(f"            {event.registration_url}")
            if options["apply"]:
                merged += merge_into(winner, group)
        verb = "Ocultos" if options["apply"] else "Se ocultarían"
        count = merged if options["apply"] else sum(len(g) - 1 for g in groups)
        self.stdout.write(f"{len(groups)} grupos repetidos. {verb}: {count} eventos.")
        if groups and not options["apply"]:
            self.stdout.write("Revisión sin cambios. Usa --apply para aplicarlo.")
