"""Collapse repeated announcements while preserving IDs and private saved items."""

import json
from collections import defaultdict
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from events.models import Event, Source, Evidence
from events.services.ingestion import normalize


class Command(BaseCommand):
    help = (
        "Relaciona convocatorias duplicadas; conserva sus URLs, evidencias y favoritos."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        calendar_urls = set(Source.objects.values_list("url", flat=True))
        buckets = defaultdict(list)
        for e in Event.objects.filter(superseded_by__isnull=True, is_published=True):
            if e.registration_url and e.registration_url not in calendar_urls:
                buckets[(normalize(e.title), e.start_date, e.registration_url)].append(
                    e
                )
        count = 0

        def join(winner, aliases):
            nonlocal count
            for alias in aliases:
                if alias.pk == winner.pk:
                    continue
                for proof in alias.evidence.all():
                    current, created = Evidence.objects.get_or_create(
                        event=winner,
                        source=proof.source,
                        url=proof.url,
                        defaults={
                            "live": proof.live,
                            "checked_at": proof.checked_at,
                            "extracted": proof.extracted,
                        },
                    )
                    if not created and proof.checked_at > current.checked_at:
                        current.checked_at, current.live, current.extracted = (
                            proof.checked_at,
                            proof.live,
                            proof.extracted,
                        )
                        current.save(update_fields=["checked_at", "live", "extracted"])
                winner.topics.add(*alias.topics.all())
                alias.is_published = False
                alias.superseded_by = winner
                alias.save(update_fields=["is_published", "superseded_by"])
                count += 1

        for rows in buckets.values():
            if len(rows) > 1:
                winner = max(
                    rows,
                    key=lambda e: (
                        e.verified_at.timestamp() if e.verified_at else 0,
                        e.pk,
                    ),
                )
                join(winner, rows)
        path = settings.BASE_DIR / "data/national_research.json"
        registry = json.loads(path.read_text()) if path.exists() else {}
        for row in registry.get("aliases", []):
            winner = Event.objects.filter(
                title=row["canonical_title"],
                start_date=row["start_date"],
                superseded_by__isnull=True,
            ).first()
            if winner:
                join(
                    winner,
                    Event.objects.filter(
                        title__in=row["alternate_titles"],
                        start_date=row["start_date"],
                        superseded_by__isnull=True,
                    ),
                )
        # A canonical title retains the timestamp of the live evidence copied
        # from its alternative announcement; this is not a new consultation.
        for winner in Event.objects.filter(alternate_records__isnull=False).distinct():
            proof = winner.evidence.filter(live=True).order_by("-checked_at").first()
            if proof and (
                not winner.verified_at or proof.checked_at > winner.verified_at
            ):
                winner.verified_at = proof.checked_at
                winner.save(update_fields=["verified_at"])
        self.stdout.write(
            f"{count} anuncios duplicados relacionados; IDs y datos privados conservados."
        )
