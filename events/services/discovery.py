"""Small bilingual searches, durable leads and evidence-backed relationships."""

import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from django.db import transaction
from django.utils import timezone
from scrapling import Selector

from events.models import Community, DiscoveredLink, SearchQuery, SourceRelationship

FAMILIES = {
    "software": [
        "ingeniería de software",
        "software engineering",
        "arquitectura de software",
        "software architecture",
        "diseño de sistemas",
        "system design",
    ],
    "ai_data": [
        "inteligencia artificial",
        "AI",
        "machine learning",
        "aprendizaje automático",
        "deep learning",
        "aprendizaje profundo",
        "computer vision",
        "visión por computadora",
        "ciencia de datos",
        "ingeniería de datos",
        "data science",
        "data engineering",
    ],
    "security_governance": [
        "ciberseguridad",
        "cybersecurity",
        "seguridad informática",
        "AI governance",
        "gobernanza de IA",
        "IA responsable",
        "ética de IA",
    ],
    "infrastructure": [
        "AI infrastructure",
        "infraestructura de IA",
        "cloud",
        "nube",
        "cloud scaling",
        "escalabilidad",
        "DevOps",
        "SRE",
        "ingeniería de confiabilidad",
        "MLOps",
        "LLMOps",
    ],
    "automation": [
        "agentic automation",
        "agentes de IA",
        "automatización",
        "workflow integration",
        "integración de flujos",
        "n8n",
        "low-code",
        "no-code",
    ],
    "ai_tools": [
        "AI tooling",
        "herramientas de IA",
        "Claude Code",
        "Codex",
        "DeepSeek",
        "asistentes de programación",
    ],
    "product_design": [
        "UX/UI",
        "experiencia de usuario",
        "interfaces",
        "producto digital",
        "product management",
        "diseño digital",
        "design systems",
    ],
    "marketing_media": [
        "marketing digital",
        "digital marketing",
        "growth",
        "AI video editing",
        "edición de video con IA",
        "video generativo",
    ],
}
CITIES = [
    "Lima",
    "Arequipa",
    "Trujillo",
    "Chiclayo",
    "Piura",
    "Cusco",
    "Huancayo",
    "Tacna",
    "Ica",
    "Pucallpa",
    "Juliaca",
    "Iquitos",
    "Chimbote",
    "Callao",
]
SIGNALS = [
    "evento",
    "charla",
    "taller",
    "workshop",
    "meetup",
    "conferencia",
    "congreso",
    "hackathon",
    "webinar",
    "bootcamp",
    "inscripción",
]
SITES = [
    "",
    "facebook.com/groups",
    "linkedin.com/posts",
    "instagram.com",
    "edu.pe",
    "lu.ma",
    "luma.com",
    "meetup.com",
]
EVENT_HOSTS = {
    "lu.ma",
    "luma.com",
    "meetup.com",
    "www.meetup.com",
    "gdg.community.dev",
    "eventbrite.com",
    "www.eventbrite.com",
    "eventbrite.com.pe",
    "www.eventbrite.com.pe",
}
SOCIAL_HOSTS = {
    "facebook.com",
    "instagram.com",
    "linkedin.com",
    "youtube.com",
    "youtu.be",
    "twitter.com",
    "x.com",
    "tiktok.com",
    "chat.whatsapp.com",
    "t.me",
    "discord.gg",
}
EVENT_PATH = re.compile(
    r"(?:event[os]?s?|meetup|charla|taller|workshop|conferencia|congreso|hackathon|webinar|bootcamp|inscrip|agenda|calendario|curso|diplomado|seminario|jornada|devfest|pyday|/e/)",
    re.I,
)


def canonical_url(url):
    try:
        p = urlsplit(url)
        if (
            p.scheme not in {"https", "http"}
            or not p.hostname
            or p.username
            or p.password
            or p.port not in (None, 80, 443)
        ):
            return ""
        host = p.hostname.lower().rstrip(".")
        if host in {"lu.ma", "www.lu.ma", "www.luma.com"}:
            host = "luma.com"
        query = [
            (k, v)
            for k, v in parse_qsl(p.query, keep_blank_values=True)
            if not k.lower().startswith("utm_")
            and k.lower() not in {"fbclid", "gclid", "mc_cid", "mc_eid"}
            and not (
                host.removeprefix("www.") == "meetup.com"
                and k.lower() in {"eventorigin", "recid", "recsource", "searchid"}
            )
            and not (host == "luma.com" and k.lower() == "locale")
        ]
        path = p.path or "/"
        if host == "gdg.community.dev":
            path = re.sub(r"/cohost-[^/]+/?$", "/", path)
        result = urlunsplit(
            (p.scheme.lower(), host, path, urlencode(sorted(query)), "")
        )
        return result if len(result) <= 1200 else ""
    except (ValueError, TypeError, AttributeError):
        return ""


def is_event_detail(url):
    p = urlsplit(url)
    path = p.path.rstrip("/")
    if (p.hostname or "").removeprefix("www.") == "meetup.com":
        return bool(re.search(r"/events/\d+$", path))
    if p.hostname in {"lu.ma", "luma.com"}:
        return bool(
            path
            and path
            not in {
                "/lima",
                "/peru",
                "/discover",
                "/tech",
                "/calendar",
                "/pricing",
                "/app",
                "/signin",
                "/signup",
                "/login",
                "/about",
                "/terms",
                "/privacy",
                "/ai",
                "/crypto",
                "/food",
                "/family",
                "/games",
                "/arts",
                "/fitness",
                "/climate",
                "/wellness",
                "/running",
                "/books",
            }
            and not path.startswith(("/user/", "/calendar/", "/discover/"))
        )
    return bool(
        re.search(
            r"/(?:events/details|events|eventos|event|evento|e|cursos|talleres|webinar)/.+",
            path,
        )
    )


def meetup_group(url):
    parts = urlsplit(url)
    if (parts.hostname or "").removeprefix("www.") != "meetup.com":
        return ""
    path = parts.path.strip("/").split("/")
    if path and re.fullmatch(r"[a-z]{2}(?:-[a-zA-Z]{2})?", path[0]):
        path = path[1:]
    return (
        path[0]
        if path and path[0] not in {"find", "pro", "topics", "cities", "about", "help"}
        else ""
    )


def can_follow_event(source_url, target):
    parts = urlsplit(target)
    host = (parts.hostname or "").removeprefix("www.")
    if host == "meetup.com":
        group = meetup_group(target)
        origin_group = meetup_group(source_url)
        return bool(
            group
            and is_event_detail(target)
            and (not origin_group or origin_group == group)
        )
    if host == "gdg.community.dev":
        return "/events/details/" in parts.path
    if host in {"luma.com", "lu.ma"}:
        return is_event_detail(target)
    return True


@transaction.atomic
def remember_link(url, title, evidence, community=None, kind="page"):
    url = canonical_url(url)
    if not url:
        return None
    link, created = DiscoveredLink.objects.get_or_create(
        url=url, defaults={"title": title[:400], "community": community, "kind": kind}
    )
    link = DiscoveredLink.objects.select_for_update().get(pk=link.pk)
    # Repeated crawls update the observation instead of growing identical entries.
    key = (evidence.get("url"), evidence.get("query"), evidence.get("role"))
    entries = [
        e for e in link.evidence if (e.get("url"), e.get("query"), e.get("role")) != key
    ]
    link.evidence = (entries + [evidence])[-40:]
    link.last_seen = timezone.now()
    if title and (not link.title or len(title) > len(link.title)):
        link.title = title[:400]
    if community and not link.community_id:
        link.community = community
    if kind == "event":
        link.kind = kind
    from events.services.leads import rank_link

    link.priority, reason = rank_link(
        link.url, link.title, link.evidence, link.community, link.kind
    )
    if reason and link.state not in {"accepted", "blocked"}:
        link.review_reason = reason
    link.save(
        update_fields=[
            "evidence",
            "last_seen",
            "title",
            "community",
            "kind",
            "priority",
            "review_reason",
        ]
    )
    link.was_created = created
    return link


def links_from_html(html, url):
    """Scrapling parses published anchors; no guessed URLs or search snippets as events."""
    page = Selector(html, url=url)
    seen = set()
    for node in page.css("a[href]"):
        target = canonical_url(urljoin(url, node.attrib.get("href", "")))
        if not target or target == canonical_url(url) or target in seen:
            continue
        seen.add(target)
        label = node.get_all_text(separator=" ", strip=True)[:400]
        host = (urlsplit(target).hostname or "").removeprefix("www.")
        path = urlsplit(target).path
        # A WE course page can announce several cohorts; follow it as a lead,
        # but keep is_event_detail false so URL identity never merges cohorts.
        course_page = host == "we-educacion.com" and bool(
            re.fullmatch(r"/slides/[^/]+-\d+/?", path)
        )
        if host in SOCIAL_HOSTS and (
            path in {"", "/"}
            or re.search(r"^/(?:in/|share|sharer|intent/|login|signin)", path)
        ):
            continue
        kind = (
            "social"
            if host in SOCIAL_HOSTS
            else "event"
            if course_page or is_event_detail(target) or EVENT_PATH.search(path + " " + label)
            else "community"
        )
        if (
            host in SOCIAL_HOSTS
            or course_page
            or host in EVENT_HOSTS
            or EVENT_PATH.search(path + " " + label)
            or re.search(
                r"comunidad|cap[ií]tulo|facultad|laboratorio|incubadora|aliad|organiza|auspicia|patrocin",
                label,
                re.I,
            )
        ):
            yield target, label, kind


def record_relationship(
    source,
    role,
    name,
    url,
    evidence_url,
    evidence_text,
    event=None,
    field_path="",
    checked_at=None,
):
    if role not in SourceRelationship.Role.values or not name or not evidence_text:
        return None
    url = canonical_url(url) if url else ""
    identity = f"{source.pk}|{event.pk if event else ''}|{role}|{name}|{evidence_url}"
    key = hashlib.sha256(f"{identity}|{url}".encode()).hexdigest()
    legacy = SourceRelationship.objects.filter(
        key=hashlib.sha256(identity.encode()).hexdigest(), url=url
    ).first()
    if legacy and not SourceRelationship.objects.filter(key=key).exists():
        legacy.key = key
        legacy.save(update_fields=["key"])
    checked_at = checked_at or timezone.now()
    relation, _ = SourceRelationship.objects.update_or_create(
        key=key,
        defaults=dict(
            source=source,
            event=event,
            role=role,
            name=name[:240],
            url=url,
            evidence_url=evidence_url,
            evidence_text=evidence_text[:4000],
            field_path=field_path[:250],
            checked_at=checked_at,
        ),
    )
    if url:
        remember_link(
            url,
            name,
            {
                "url": evidence_url,
                "text": evidence_text[:1000],
                "role": role,
                "checked_at": checked_at.isoformat(),
            },
            kind="community",
        )
    return relation


def seed_queries():
    from events.topics import classify

    rows = []
    year = timezone.localdate().year
    # Focused, dated queries run before the older combinatorial vocabulary.
    for family, terms in FAMILIES.items():
        for site, city in (
            ("", "Perú"),
            ("edu.pe", "Perú"),
            ("luma.com", "Lima"),
            ("gdg.community.dev", "Perú"),
        ):
            rows.append(
                SearchQuery(
                    query=f'{"site:" + site + " " if site else ""}"{terms[0]}" {city} evento {year}',
                    family=family,
                    city=city,
                    priority=85,
                )
            )
    # Vary one term/site/signal per query, retaining every bilingual term.
    for family, terms in FAMILIES.items():
        for ci, city in enumerate(CITIES):
            for ti, term in enumerate(terms):
                site = SITES[(ci + ti) % len(SITES)]
                query = f'{"site:" + site + " " if site else ""}"{city}" "{term}" "{SIGNALS[(ci + ti) % len(SIGNALS)]}"'
                rows.append(SearchQuery(query=query, family=family, city=city))
    for community in (
        Community.objects.exclude(name="")
        .prefetch_related("topics")
        .iterator(chunk_size=200)
    ):
        rows.append(
            SearchQuery(
                query=f'"{community.name}" eventos {year}',
                family="community",
                community=community,
                priority=90
                if classify(community.name + " " + community.description)
                or community.topics.all()
                else 45,
            )
        )
        for signal in ("evento", "taller"):
            rows.append(
                SearchQuery(
                    query=f'"{community.name}" "{signal}"',
                    family="community",
                    community=community,
                )
            )
    for city in CITIES:
        for unit in ("facultad", "capítulo estudiantil", "laboratorio", "incubadora"):
            rows.append(
                SearchQuery(
                    query=f'site:edu.pe "{city}" "{unit}" tecnología',
                    family="academic",
                    city=city,
                )
            )
    # Interleave families and cities before insertion so a small first batch is broad.
    order = {name: i for i, name in enumerate([*FAMILIES, "community", "academic"])}
    rows.sort(
        key=lambda r: (
            sum(ord(c) for c in r.query) % 31,
            order.get(r.family, 99),
            r.city,
            r.query,
        )
    )
    SearchQuery.objects.bulk_create(
        rows, update_conflicts=True, update_fields=["priority"], unique_fields=["query"]
    )
    return SearchQuery.objects.count()


# Public imports retained for management commands and existing integrations.
from events.services.leads import probe_links  # noqa: E402,F401
from events.services.search import SearXNG, discover  # noqa: E402,F401
