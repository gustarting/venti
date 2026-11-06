import json
from django.core.management.base import BaseCommand
from django.conf import settings
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from events.models import Source, Evidence, CommunityPartner, Event
from events.services.images import image_url
from events.services.extractors import Candidate, timestamp
from events.services.ingestion import ingest


class Command(BaseCommand):
    help = "Carga la consulta real incluida, conservando su fecha de verificación original."

    def handle(self, *a, **o):
        path = settings.BASE_DIR / "data/research_snapshot.json"
        if not path.exists():
            self.stdout.write("Todavía no hay snapshot de investigación.")
            return
        data = json.loads(path.read_text())
        count = 0
        for entry in data["events"]:
            source = Source.objects.filter(url=entry["source_url"]).first()
            if not source:
                continue
            raw = entry["candidate"].copy()
            raw["start_date"], _ = timestamp(raw["start_date"])
            if raw.get("end_date"):
                raw["end_date"], _ = timestamp(raw["end_date"])
            for k in ["starts_at", "ends_at", "registration_deadline"]:
                raw[k] = parse_datetime(raw[k]) if raw.get(k) else None
            item = Candidate(**raw)
            checked = parse_datetime(entry["checked_at"])
            event, _ = ingest(item, source, live=True, checked_at=checked)
            if not event.verified_at or checked > event.verified_at:
                event.verified_at = checked
                event.save(update_fields=["verified_at"])
                Evidence.objects.filter(
                    event=event, source=source, url=item.url
                ).update(checked_at=checked, live=True)
            count += 1
        for entry in data.get("partners", []):
            source = Source.objects.filter(url=entry["source_url"]).first()
            if source:
                CommunityPartner.objects.get_or_create(
                    source=source,
                    name=entry["name"],
                    defaults={
                        "website": entry["website"],
                        "evidence_url": entry["evidence_url"],
                        "checked_at": parse_datetime(entry["checked_at"]),
                    },
                )
        for entry in data.get("source_observations", []):
            source = Source.objects.filter(url=entry["url"]).first()
            attempted = parse_datetime(entry["last_attempt"])
            if source and (not source.last_attempt or attempted >= source.last_attempt):
                source.last_attempt = attempted
                source.last_success = (
                    parse_datetime(entry["last_success"])
                    if entry.get("last_success")
                    else None
                )
                source.state = entry["state"]
                source.note = entry["note"]
                source.save(
                    update_fields=["last_attempt", "last_success", "state", "note"]
                )
        self.stdout.write(
            f"{count} evidencias de la consulta real del {data['researched_at']} conservadas."
        )
        images_path = settings.BASE_DIR / "data/event_images.json"
        if images_path.exists():
            for row in json.loads(images_path.read_text()).get("images", []):
                url = image_url(row.get("image_url"))
                if url:
                    Event.objects.filter(
                        title=row["title"], start_date=row["start_date"],
                        registration_url=row["page_url"], image_url="",
                    ).update(image_url=url)
