"""Owner-only files outside every web/static publication directory."""

import os
import tempfile
from collections import defaultdict
from html import escape
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from events.models import Community, Source, SourceRelationship


def atomic_private_file(path, text):
    descriptor, filename = tempfile.mkstemp(prefix=".directory-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.chmod(filename, 0o600)
        os.replace(filename, path)
    finally:
        if os.path.exists(filename):
            os.unlink(filename)


def export_private_directory():
    target = Path(settings.PRIVATE_DIRECTORY_PATH).resolve()
    public_roots = [
        settings.BASE_DIR / "static",
        settings.STATIC_ROOT,
        settings.BASE_DIR / "dist",
    ]
    if target == settings.BASE_DIR or any(
        target.is_relative_to(Path(root).resolve()) for root in public_roots
    ):
        raise ValueError(
            "El directorio privado no puede estar dentro de una carpeta pública."
        )
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    target.chmod(0o700)
    sources = defaultdict(list)
    relations = defaultdict(list)
    for source in Source.objects.all().order_by("name"):
        sources[source.community_id].append(source)
    for relation in SourceRelationship.objects.select_related("source").order_by(
        "role", "name"
    ):
        relations[relation.source.community_id].append(relation)
    rows = [
        {
            "community": community,
            "sources": sources[community.pk],
            "relations": relations[community.pk],
        }
        for community in Community.objects.prefetch_related("topics").order_by("name")
    ]
    from events.services.research import research_registry

    pending = [
        {
            "title": row.get("title", row.get("name", "")),
            "city": row.get("city", ""),
            "reason": row.get("reason", row.get("note", "")),
            "url": row.get("url", row.get("source_url", "")),
        }
        for row in research_registry().get("pending", [])
    ]
    generated = timezone.localtime().strftime("%d/%m/%Y %H:%M · America/Lima")
    html = render_to_string(
        "private/communities.html",
        {"rows": rows, "generated": generated, "pending": pending},
    )

    def md(value):
        return escape(str(value or "")).replace("|", "\\|").replace("\n", " ")

    lines = [
        "# Directorio privado de comunidades",
        "",
        f"Actualizado: {generated}",
        "",
        "Este archivo es local. No está incluido en la publicación de la web.",
        "",
    ]
    if pending:
        lines += ["## Convocatorias por confirmar", ""]
        for finding in pending:
            lines.append(
                f"- {md(finding.get('title', finding.get('name', '')))} — {md(finding.get('city', ''))} — {md(finding.get('reason', finding.get('note', '')))} — {md(finding.get('url', finding.get('source_url', '')))}"
            )
        lines.append("")
    for row in rows:
        community = row["community"]
        lines += [
            f"## {md(community.name)}",
            "",
            f"- Ciudad: {md(community.location) or 'No publicada'}",
            f"- Web: {md(community.website) or 'No publicada'}",
            f"- Categoría: {md(community.category)}",
            f"- Temas: {', '.join(md(topic.name) for topic in community.topics.all())}",
            "",
            md(community.description),
            "",
        ]
        for label, entries in [
            ("Redes", community.social_links),
            ("Universidades vinculadas", community.universities),
            ("Notas y evidencia", community.research_notes),
        ]:
            if entries:
                lines += [f"### {label}", ""]
                for entry in entries:
                    lines.append(
                        f"- {md(entry.get('name', ''))} {md(entry.get('url', ''))} — {md(entry.get('text', ''))} Evidencia: {md(entry.get('evidence_url', ''))}"
                    )
                lines.append("")
        if row["sources"]:
            lines += ["### Fuentes de actualización", ""]
            for source in row["sources"]:
                lines += [
                    f"- {md(source.name)}: {md(source.url)}",
                    f"  - Estado: {md(source.get_state_display())}; última consulta: {md(source.last_attempt)}",
                    f"  - Nota: {md(source.note)}",
                ]
            lines.append("")
        if row["relations"]:
            lines += ["### Relaciones documentadas", ""]
            for relation in row["relations"]:
                lines += [
                    f"- {md(relation.get_role_display())}: {md(relation.name)} — {md(relation.url)}",
                    f"  - Evidencia: {md(relation.evidence_url)} — {md(relation.evidence_text)}",
                ]
            lines.append("")
    atomic_private_file(target / "comunidades.html", html)
    atomic_private_file(target / "comunidades.md", "\n".join(lines) + "\n")
    return {
        "communities": len(rows),
        "html": str(target / "comunidades.html"),
        "markdown": str(target / "comunidades.md"),
    }


def refresh_private_after_commit():
    transaction.on_commit(export_private_directory)
