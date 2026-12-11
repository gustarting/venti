from django.core.management.base import BaseCommand
from django.db.models import Q

from events.models import Event
from events.services.http import PublicFetcher
from events.services.modes import apply_luma, describe_luma
from events.services.platforms import fetch_luma_location, is_luma_url


class Command(BaseCommand):
    help = (
        "Comprueba en la página de Luma de cada próximo evento si es presencial o "
        "virtual (y su ciudad) y corrige lo guardado con --apply."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Guarda las correcciones; sin esto solo informa.",
        )
        parser.add_argument(
            "--limit", type=int, help="Revisa solo los primeros N eventos."
        )

    def handle(self, **options):
        candidates = (
            Event.objects.upcoming()
            .filter(superseded_by__isnull=True)
            .filter(
                Q(registration_url__icontains="luma.com")
                | Q(registration_url__icontains="lu.ma/")
            )
            .order_by("start_date", "pk")
        )
        events = [e for e in candidates if is_luma_url(e.registration_url)]
        if options["limit"]:
            events = events[: options["limit"]]
        fetcher = PublicFetcher({"luma.com", "lu.ma"})
        changed_total = unchanged = failed = 0
        unrecognised = set()
        for event in events:
            before = f"{event.mode}/{event.city or '-'}"
            location = fetch_luma_location(fetcher, event.registration_url)
            if location["kind"] == "error":
                failed += 1
                self.stdout.write(
                    f"[{event.pk}] {event.title[:70]} | {describe_luma(location)}"
                )
                continue
            if location["kind"] == "unknown":
                unrecognised.add(location.get("platform") or "ausente")
            changed = apply_luma(event, location)
            if not changed:
                unchanged += 1
                continue
            changed_total += 1
            self.stdout.write(
                f"[{event.pk}] {event.title[:70]}\n"
                f"    guardado: {before} → Luma: {describe_luma(location)}"
                f" → ahora: {event.mode}/{event.city or '-'}"
            )
            if options["apply"]:
                event.save(update_fields=sorted(changed))
        self.stdout.write(
            f"{len(events)} eventos de Luma revisados: {changed_total} cambian, "
            f"{unchanged} sin cambios, {failed} sin respuesta."
        )
        if unrecognised:
            self.stdout.write(
                "Tipos de ubicación sin reconocer (no se tocaron): "
                + ", ".join(sorted(unrecognised))
            )
        if changed_total and not options["apply"]:
            self.stdout.write("Revisión sin cambios. Usa --apply para guardar.")
