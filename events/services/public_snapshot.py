"""Approved publication data, never a dump of the editorial database."""

import hashlib
import json
import re
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.serializers.json import DjangoJSONEncoder
from django.db import connection, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from events.models import Community, CrawlRun, Event, Evidence, Source, Sponsor, Topic
from events.services.private_directory import atomic_private_file

TOPIC_FIELDS = ("id", "name", "slug", "order")
COMMUNITY_FIELDS = ("id", "name", "slug")
SOURCE_FIELDS = ("id", "name", "url", "community_id")
EVENT_FIELDS = (
    "id",
    "slug",
    "community_id",
    "title",
    "organizer",
    "description",
    "start_date",
    "end_date",
    "starts_at",
    "ends_at",
    "timezone_name",
    "image_url",
    "location",
    "city",
    "mode",
    "status",
    "registration",
    "registration_url",
    "registration_deadline",
    "published_date",
    "audience",
    "price",
    "price_amount",
    "price_currency",
    "price_note",
    "kind",
    "level",
    "language",
    "format",
    "requirements",
    "notes",
    "verified_at",
)
EVIDENCE_FIELDS = ("event_id", "source_id", "url", "checked_at", "live")
SPONSOR_FIELDS = ("event_id", "name", "url", "evidence_url")
SECTIONS = {
    "topics": TOPIC_FIELDS,
    "communities": COMMUNITY_FIELDS,
    "sources": SOURCE_FIELDS,
    "events": (*EVENT_FIELDS, "topics"),
    "evidence": EVIDENCE_FIELDS,
    "sponsors": SPONSOR_FIELDS,
    "aliases": ("id", "slug", "target"),
}
SNAPSHOT_PATH = settings.BASE_DIR / "data/public_events.json"


def publication_data():
    events = list(
        Event.objects.filter(is_published=True, superseded_by__isnull=True)
        .order_by("pk")
        .prefetch_related("topics")
    )
    canonical = {event.pk: event for event in events}
    evidence = list(
        Evidence.objects.filter(event_id__in=canonical)
        .order_by("pk")
        .values(*EVIDENCE_FIELDS)
    )
    # A source's public label and URL are enough for the verification block.
    # Its directory profile, research, health, and raw extracted text stay local.
    source_communities = {
        row["source_id"]: canonical[row["event_id"]].community_id for row in evidence
    }
    sources = list(
        Source.objects.filter(pk__in=source_communities)
        .order_by("pk")
        .values("id", "name", "url")
    )
    for row in sources:
        row["community_id"] = source_communities[row["id"]]
    pointers = {
        pk: (slug, target)
        for pk, slug, target in Event.objects.exclude(superseded_by=None).values_list(
            "pk", "slug", "superseded_by_id"
        )
    }
    aliases = []
    for pk, (slug, target) in sorted(pointers.items()):
        seen = {pk}
        while target in pointers and target not in seen:
            seen.add(target)
            target = pointers[target][1]
        if target in canonical:
            aliases.append({"id": pk, "slug": slug, "target": target})
    payload = {
        "kind": "venti-public-snapshot",
        "version": 1,
        "generated_at": timezone.now(),
        "last_scan_at": CrawlRun.objects.filter(status__in=["ok", "empty"])
        .order_by("-finished_at")
        .values_list("finished_at", flat=True)
        .first(),
        "topics": list(Topic.objects.order_by("pk").values(*TOPIC_FIELDS)),
        "communities": list(
            Community.objects.filter(pk__in={e.community_id for e in events})
            .order_by("pk")
            .values(*COMMUNITY_FIELDS)
        ),
        "sources": sources,
        "events": [
            {
                **{field: getattr(event, field) for field in EVENT_FIELDS},
                "topics": sorted(topic.pk for topic in event.topics.all()),
            }
            for event in events
        ],
        "evidence": evidence,
        "sponsors": list(
            Sponsor.objects.filter(event_id__in=canonical)
            .order_by("pk")
            .values(*SPONSOR_FIELDS)
        ),
        "aliases": aliases,
    }
    return json.loads(json.dumps(payload, cls=DjangoJSONEncoder))


def export_public_snapshot(path=SNAPSHOT_PATH):
    data = publication_data()
    validate_snapshot(data)
    path = Path(path)
    atomic_private_file(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return {
        "path": str(path),
        "events": len(data["events"]),
        "aliases": len(data["aliases"]),
    }


def validate_snapshot(data):
    expected = {"kind", "version", "generated_at", "last_scan_at", *SECTIONS}
    if (
        not isinstance(data, dict)
        or set(data) != expected
        or data.get("kind") != "venti-public-snapshot"
        or data.get("version") != 1
    ):
        raise ValueError("El archivo no es una exportación pública de Venti versión 1.")
    ids = {}
    for name, fields in SECTIONS.items():
        rows = data[name]
        if not isinstance(rows, list):
            raise TypeError(f"La sección {name} debe ser una lista.")
        ids[name] = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != set(fields):
                raise ValueError(f"Campos no permitidos o incompletos en {name}.")
            if "id" in fields:
                pk = row["id"]
                if type(pk) is not int or pk <= 0 or pk in ids[name]:
                    raise ValueError(f"Identificador inválido o repetido en {name}.")
                ids[name].add(pk)
    if ids["events"] & ids["aliases"]:
        raise ValueError("Un alias no puede reemplazar el ID de un evento publicado.")
    for name in ("events", "sources"):
        for row in data[name]:
            if row["community_id"] not in ids["communities"]:
                raise ValueError(f"Organizador ausente en {name}.")
    for row in data["events"]:
        if (
            not isinstance(row["topics"], list)
            or any(
                type(pk) is not int or pk not in ids["topics"] for pk in row["topics"]
            )
            or len(row["topics"]) != len(set(row["topics"]))
        ):
            raise ValueError("Tema ausente o repetido en un evento.")
    for name in ("evidence", "sponsors"):
        for row in data[name]:
            if row["event_id"] not in ids["events"]:
                raise ValueError(f"Evento ausente en {name}.")
            if name == "evidence" and row["source_id"] not in ids["sources"]:
                raise ValueError("Fuente ausente en una evidencia.")
    slugs = [row["slug"] for name in ("events", "aliases") for row in data[name]]
    if len(slugs) != len(set(slugs)) or any(
        not re.fullmatch(r"[-a-zA-Z0-9_]+", slug) for slug in slugs
    ):
        raise ValueError("Las rutas de eventos deben ser únicas y válidas.")
    for row in data["aliases"]:
        if row["target"] not in ids["events"]:
            raise ValueError("Un alias debe apuntar a un evento publicado.")
    for name in ("generated_at", "last_scan_at"):
        value = data[name]
        if value is None and name == "last_scan_at":
            continue
        if (
            not isinstance(value, str)
            or not (stamp := parse_datetime(value))
            or timezone.is_naive(stamp)
        ):
            raise ValueError(f"La fecha {name} debe incluir su zona horaria.")


def require_build_database():
    name = str(connection.settings_dict["NAME"])
    if not settings.PUBLIC_BUILD or not re.fullmatch(
        r"venti_public_build(?:_[a-zA-Z0-9]+)?", name
    ):
        raise ValueError(
            "La carga solo está permitida con VENTI_PUBLIC_BUILD=1 y una base temporal "
            "llamada venti_public_build (o venti_public_build_SUFIJO). No uses tu base local."
        )


def model_values(model, row):
    return {
        key: model._meta.get_field(key).to_python(value) for key, value in row.items()
    }


@transaction.atomic
def restore_public_snapshot(data):
    require_build_database()
    validate_snapshot(data)
    if get_user_model().objects.exists() or any(
        model.objects.exists() for model in apps.get_app_config("events").get_models()
    ):
        raise ValueError("La base temporal debe estar vacía. No se borró ningún dato.")
    for model, name in (
        (Topic, "topics"),
        (Community, "communities"),
        (Source, "sources"),
    ):
        model.objects.bulk_create(
            [model(**model_values(model, row)) for row in data[name]]
        )
    Event.objects.bulk_create(
        [
            Event(
                **model_values(Event, {key: row[key] for key in EVENT_FIELDS}),
                fingerprint=hashlib.sha256(
                    f"public-event:{row['id']}".encode()
                ).hexdigest(),
                is_published=True,
            )
            for row in data["events"]
        ]
    )
    Event.topics.through.objects.bulk_create(
        [
            Event.topics.through(event_id=row["id"], topic_id=pk)
            for row in data["events"]
            for pk in row["topics"]
        ]
    )
    for model, name in ((Evidence, "evidence"), (Sponsor, "sponsors")):
        model.objects.bulk_create(
            [model(**model_values(model, row)) for row in data[name]]
        )
    canonical = {row["id"]: row for row in data["events"]}
    Event.objects.bulk_create(
        [
            Event(
                id=row["id"],
                slug=row["slug"],
                title=canonical[row["target"]]["title"],
                community_id=canonical[row["target"]]["community_id"],
                start_date=canonical[row["target"]]["start_date"],
                fingerprint=hashlib.sha256(
                    f"public-alias:{row['id']}".encode()
                ).hexdigest(),
                superseded_by_id=row["target"],
                is_published=False,
            )
            for row in data["aliases"]
        ]
    )
    if data["last_scan_at"] and data["sources"]:
        CrawlRun.objects.create(
            source_id=data["sources"][0]["id"],
            status="ok",
            finished_at=parse_datetime(data["last_scan_at"]),
        )
    return {"events": len(data["events"]), "aliases": len(data["aliases"])}
