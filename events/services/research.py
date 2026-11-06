"""Reproducible public research; timestamps describe the actual consultation."""

import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.utils.dateparse import parse_datetime

from events.services.extractors import Candidate, timestamp


@lru_cache(maxsize=1)
def research_registry():
    path = Path(settings.BASE_DIR) / "data/national_research.json"
    registry = (
        json.loads(path.read_text())
        if path.exists()
        else {"sources": [], "events": [], "pending": [], "coverage": []}
    )
    for filename in ("platform_research.json", "luma_map_review.json", "discovery_research.json"):
        extra_path = Path(settings.BASE_DIR) / "data" / filename
        if extra_path.exists():
            extra = json.loads(extra_path.read_text())
            for key in ("sources", "events", "pending"):
                registry.setdefault(key, []).extend(extra.get(key, []))
            resolved = set(extra.get("resolved_pending_urls", []))
            registry["pending"] = [row for row in registry["pending"] if row.get("url") not in resolved]
            registry["researched_at"] = max(registry.get("researched_at", ""), extra.get("researched_at", ""))
    return registry


def candidate_from_dict(raw):
    data = raw.copy()
    data["start_date"], _ = timestamp(data.get("start_date"))
    if not data["start_date"]:
        raise ValueError("La convocatoria necesita una fecha ISO con año explícito")
    if data.get("end_date"):
        data["end_date"], _ = timestamp(data["end_date"])
    if data.get("published_date"):
        data["published_date"], _ = timestamp(data["published_date"])
    for field in ("starts_at", "ends_at", "registration_deadline"):
        data[field] = parse_datetime(data[field]) if data.get(field) else None
        if data[field] is not None and data[field].tzinfo is None:
            raise ValueError("Las horas necesitan su zona horaria explícita")
    return Candidate(**data)


def matching_curated_candidates(soup, url):
    # A curated announcement is reverified only while its title and exact date
    # markers are still visible. A changed cohort requires a new dated finding.
    import re
    from urllib.parse import urldefrag

    from events.locations import plain

    text = " ".join(plain(soup.get_text(" ", strip=True)).split())
    for row in research_registry()["events"]:
        if urldefrag(row["source_url"])[0].rstrip("/") != urldefrag(url)[0].rstrip("/"):
            continue
        markers = row.get("date_signals", [])
        title_markers = row.get("title_signals", [])
        if not markers or not title_markers:
            continue
        if all(" ".join(plain(m).split()) in text for m in markers + title_markers):
            candidate = row["candidate"]
            if row.get("structured_start_date"):
                from events.services.extractors import jsonld

                if not any(
                    item.start_date.isoformat() == row["structured_start_date"]
                    and item.title == candidate["title"]
                    for item in jsonld(soup, url)
                ):
                    continue
            if candidate.get("price_currency") == "PEN" and candidate.get(
                "price_amount"
            ):
                amount = float(candidate["price_amount"])
                published = [
                    float(x.replace(",", ""))
                    for x in re.findall(
                        r"s/\.?\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)", text
                    )
                ]
                if amount not in published:
                    continue  # Changed price: preserve evidence, request a new review.
            yield candidate_from_dict(candidate)
