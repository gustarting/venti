import json
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from events.models import Topic
from events.services import hack0
from events.services.http import PublicFetcher
from events.services.ingestion import ingest


class Command(BaseCommand):
    help = (
        "Busca convocatorias en hack0 y verifica su título, comunidad y tema "
        "en la ficha oficial de inscripción antes de importarlas."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Guarda los eventos y las evidencias de las convocatorias oficiales.",
        )
        parser.add_argument("--json", help="Guarda la revisión en este archivo.")
        parser.add_argument(
            "--limit", type=int, help="Revisa solo las primeras N fichas."
        )

    def handle(self, **options):
        fetcher = PublicFetcher({hack0.HOST})
        try:
            listing = fetcher.get(hack0.LISTING_URL)
        except hack0.FETCH_ERRORS as error:
            raise CommandError(
                f"No se pudo leer el listado de hack0: {error}"
            ) from error
        links = hack0.listing_links(listing.text)
        if not links:
            raise CommandError("El listado de hack0 no contiene fichas de eventos.")
        rows = hack0.review(
            fetcher, links[: options["limit"]], make_fetcher=PublicFetcher
        )
        for result in rows:
            name = result["titulo"] or result["ficha"]
            reason = result["motivo"] or ", ".join(result["temas"])
            self.stdout.write(
                f"[{result['resultado']}] {result['fecha']} {result['ciudad']} | "
                f"{name} | {result['comunidad']} | {reason}"
            )
            if result["oficial"]:
                self.stdout.write(f"    convocatoria: {result['oficial']}")
        counts = Counter(result["resultado"] for result in rows)
        self.stdout.write(
            ", ".join(f"{kind}={count}" for kind, count in sorted(counts.items()))
        )
        if options["json"]:
            report = {
                "listado": hack0.LISTING_URL,
                "revisado": timezone.now().isoformat(),
                "eventos": [
                    {k: v for k, v in r.items() if k not in {"item", "existing"}}
                    for r in rows
                ],
            }
            Path(options["json"]).write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n"
            )
        if options["apply"]:
            self.apply(rows)

    @transaction.atomic
    def apply(self, rows):
        created_total = reviewed_total = 0
        for result in rows:
            if result["resultado"] not in {"nuevo", "existente"}:
                continue
            item = result["item"]
            community = hack0.organizer_community(item.organizer)
            source = hack0.official_source(result["oficial"], community)
            event, created = ingest(
                item,
                source,
                live=True,
                evidence_url=result["oficial"],
                existing_event=result["existing"],
            )
            changed = []
            if event.community_id != community.pk:
                event.community = community
                changed.append("community")
            if item.mode == "online" and event.city:
                event.city = ""
                changed.append("city")
            if changed:
                event.save(update_fields=changed)
            event.topics.set(Topic.objects.filter(name__in=item.topics))
            created_total += int(created)
            reviewed_total += int(not created)
        self.stdout.write(f"Importados: {created_total}. Revisados: {reviewed_total}.")
