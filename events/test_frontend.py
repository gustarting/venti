import json
import gzip
from datetime import timedelta
from types import SimpleNamespace
from io import BytesIO
from PIL import Image

from django.test import TestCase, SimpleTestCase, RequestFactory
from django.utils import timezone
from django.core.exceptions import ValidationError

from events.models import Event, Community, Source, Topic
from events.services.extractors import Candidate, extract
from events.services.ingestion import ingest
from events.services.images import image_url, validate_image_url
from events.services.images import image_sources
from events.management.commands.cache_event_images import encode_variants
from events.management.commands.enrich_event_images import find_event_image
from events.templatetags.event_tags import query_remove, query_replace


class DiscoveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.community = Community.objects.create(name="Comunidad Cóndor", slug="condor")
        cls.source = Source.objects.create(community=cls.community, name="Fuente", url="https://example.org/")
        cls.topic = Topic.objects.create(name="Artificial Intelligence", slug="ai")
        cls.event = ingest(Candidate(
            "Introducción a robótica", timezone.localdate() + timedelta(days=2),
            "https://example.org/robotica", city="Huancayo", price="free",
            image_url="https://images.example.org/robotica.webp",
        ), cls.source, live=True)[0]
        cls.event.topics.add(cls.topic)

    def test_search_accents_words_community_city_and_topic(self):
        for query in ["introduccion robotica", "Cóndor", "condor", "Huancayo", "artificial intelligence", "robotica condor"]:
            with self.subTest(query=query):
                response = self.client.get("/", {"city": "", "q": query})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context["total"], 1)
                self.assertContains(response, self.event.title)
        self.assertEqual(self.client.get("/", {"q": "otra ciudad"}).context["total"], 0)

    def test_html_compression_keeps_search_content(self):
        response = self.client.get("/", {"city": ""}, HTTP_ACCEPT_ENCODING="gzip")
        self.assertEqual(response["Content-Encoding"], "gzip")
        self.assertIn("Accept-Encoding", response["Vary"])
        html = gzip.decompress(response.content).decode()
        self.assertIn(self.event.title, html)
        self.assertLess(len(response.content), len(html.encode()))

    def test_images_are_rendered_with_reserved_space_and_no_script_handlers(self):
        response = self.client.get("/", {"city": ""})
        self.assertContains(response, self.event.image_url)
        self.assertContains(response, 'loading="lazy"')
        self.assertContains(response, 'width="800" height="450"')
        self.assertNotContains(response, 'onerror=')
        self.assertIn("img-src 'self' data: https:", response["Content-Security-Policy"])
        detail = self.client.get(self.event.get_absolute_url())
        self.assertContains(detail, self.event.image_url)
        self.assertContains(detail, 'fetchpriority="high"')

    def test_image_absence_and_unsafe_database_value_still_render_event(self):
        for url in ["", "javascript:alert(1)", "https://127.0.0.1/secret"]:
            Event.objects.filter(pk=self.event.pk).update(image_url=url)
            response = self.client.get("/", {"city": ""})
            self.assertContains(response, self.event.title)
            self.assertNotContains(response, 'class="event-image"')
            if url:
                self.assertNotContains(response, url)

    def test_image_updates_preserve_known_artwork_and_verification_order(self):
        item = Candidate(self.event.title, self.event.start_date, self.event.registration_url, city="Huancayo")
        event, _ = ingest(item, self.source, live=True)
        self.assertEqual(event.image_url, self.event.image_url)
        item.image_url = "https://images.example.org/new.webp"
        stale = event.verified_at - timedelta(days=3)
        event, _ = ingest(item, self.source, live=True, checked_at=stale)
        self.assertEqual(event.image_url, self.event.image_url)
        event, _ = ingest(item, self.source, live=True)
        self.assertEqual(event.image_url, item.image_url)

    def test_active_filters_and_pagination_preserve_multiselect(self):
        request = RequestFactory().get("/", {"topic": ["1", "2"], "city": "Lima", "page": "3", "q": "robotica"})
        context = {"request": request}
        self.assertEqual(query_remove(context, "topic", "1"), "?topic=2&city=Lima&q=robotica")
        self.assertIn("topic=1&topic=2", query_replace(context, page=2))
        self.assertIn("page=2", query_replace(context, page=2))
        self.assertNotIn("page=", query_replace(context, view="week"))
        response = self.client.get("/", {"city": "", "q": "robótica", "price": "free", "topic": self.topic.pk})
        self.assertContains(response, "Quitar Búsqueda: robótica")
        self.assertContains(response, "Quitar Precio: Gratuito")
        self.assertEqual(response.context["total"], 1)

    def test_all_matching_events_render_without_pagination(self):
        for n in range(27):
            ingest(Candidate(f"Encuentro {n}", self.event.start_date, f"https://example.org/events/{n}"), self.source)
        response = self.client.get("/", {"city": ""})
        events = response.context["events"]
        self.assertEqual(len(events), 28)
        self.assertEqual(len({e.pk for e in events}), 28)
        self.assertNotContains(response, 'class="pagination"')
        self.assertEqual(len(self.client.get("/", {"city": "", "page": 2}).context["events"]), 28)

    def test_cards_open_the_event_page_and_keep_registration_as_a_separate_link(self):
        from bs4 import BeautifulSoup

        def card():
            response = self.client.get("/", {"city": ""})
            return BeautifulSoup(response.content, "html.parser").select_one(".event-card")

        first = card()
        title = first.select_one("h4 a.card-title-link")
        self.assertEqual(title["href"], self.event.get_absolute_url())
        self.assertNotIn("target", title.attrs)
        register = first.select_one("a.card-register")
        self.assertEqual(register["href"], self.event.registration_url)
        self.assertEqual(register["target"], "_blank")
        self.assertIn("noopener", register["rel"])
        self.assertIn("Ver convocatoria", register.get_text())
        # Only the title and the registration link leave the card; the poster is decorative.
        self.assertEqual(
            {a["href"] for a in first.select("a")},
            {self.event.get_absolute_url(), self.event.registration_url},
        )
        self.assertEqual(first.select_one("button.bookmark")["data-save-event"], str(self.event.pk))
        self.assertNotIn("href", first.select_one(".bookmark").attrs)
        self.assertNotIn("Fuente consultada", first.get_text())
        # "Inscribirme" is only promised when the source proves registration is open.
        Event.objects.filter(pk=self.event.pk).update(registration="open")
        self.assertIn("Inscribirme", card().select_one("a.card-register").get_text())
        Event.objects.filter(pk=self.event.pk).update(registration="closed")
        self.assertIsNone(card().select_one("a.card-register"))

    def test_home_heading_names_the_topic_and_place(self):
        response = self.client.get("/", {"city": ""})
        self.assertContains(
            response,
            '<h1 id="hero-title">Eventos de tecnología, negocios y más en Perú</h1>',
            html=True,
        )

    def test_event_page_states_known_facts_and_groups_the_unconfirmed(self):
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(self.client.get(self.event.get_absolute_url()).content, "html.parser")
        labels = [dt.get_text() for dt in soup.select(".facts dt")]
        self.assertEqual(labels[0], "Fecha")
        self.assertIn("Precio", labels)
        self.assertNotIn("Nivel", labels)
        self.assertEqual(labels[-1], "Por confirmar")
        pending = soup.select_one(".facts .unconfirmed dd").get_text().lower()
        for name in ("hora", "nivel", "idioma", "requisitos"):
            self.assertIn(name, pending)
        self.assertNotIn("No indicado", soup.get_text())

    def test_event_facts_list_every_stated_fact_and_nothing_unconfirmed(self):
        from events.templatetags.event_tags import event_facts

        Event.objects.filter(pk=self.event.pk).update(
            starts_at=timezone.now() + timedelta(days=2),
            ends_at=timezone.now() + timedelta(days=2, hours=2),
            registration="open",
            registration_deadline=timezone.now() + timedelta(days=1),
            location="Auditorio UNCP",
            level="Intermedio",
            language="Español",
            requirements="Laptop propia",
        )
        facts = event_facts(Event.objects.get(pk=self.event.pk))
        self.assertEqual(
            [label for label, _ in facts["known"]],
            ["Fecha", "Hora", "Ubicación", "Precio", "Inscripción", "Cierre de inscripción", "Nivel", "Idioma", "Requisitos"],
        )
        self.assertEqual(facts["unconfirmed"], [])

    def test_event_facts_do_not_flag_a_missing_location_on_online_events(self):
        from events.templatetags.event_tags import event_facts

        Event.objects.filter(pk=self.event.pk).update(mode="online", location="")
        facts = event_facts(Event.objects.get(pk=self.event.pk))
        self.assertNotIn("ubicación", facts["unconfirmed"])
        self.assertNotIn("Ubicación", [label for label, _ in facts["known"]])

    def test_footer_shows_when_the_sources_were_last_read_not_the_build_date(self):
        from datetime import UTC, datetime

        from django.template.loader import render_to_string

        request = RequestFactory().get("/")
        request.static_site = True
        request.data_checked_at = datetime(2026, 11, 22, 4, 40, tzinfo=UTC)  # 23:40 on the 21st in Lima
        html = render_to_string("events/not_found.html", request=request)
        self.assertIn("Fuentes consultadas el 21 de noviembre de 2026", html)
        request.data_checked_at = None
        self.assertNotIn("Fuentes consultadas", render_to_string("events/not_found.html", request=request))

    def test_every_event_kind_resolves_to_a_symbol_in_the_icon_sprite(self):
        from pathlib import Path

        from django.conf import settings

        from events.templatetags.event_tags import kind_icon

        sprite = (Path(settings.BASE_DIR) / "static/icons.svg").read_text()
        for kind, _ in Event.Kind.choices:
            self.assertIn(f'id="{kind_icon(kind)}"', sprite)
        self.assertEqual(kind_icon("other"), "calendar")

    def test_query_count_does_not_grow_per_card(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as one:
            self.client.get("/", {"city": ""})
        for n in range(10):
            ingest(Candidate(f"Evento {n}", self.event.start_date, f"https://example.org/e/{n}"), self.source)
        with CaptureQueriesContext(connection) as many:
            self.client.get("/", {"city": ""})
        self.assertEqual(len(one), len(many))


class ImageMetadataTests(SimpleTestCase):
    def test_webp_keeps_aspect_ratio_and_transparency_without_upscaling(self):
        original = Image.new("RGBA", (1200, 800), (20, 50, 70, 128))
        source = BytesIO()
        original.save(source, "PNG")
        variants = encode_variants(source.getvalue())
        self.assertEqual([(w, h) for w, h, _ in variants], [(480, 320), (960, 640)])
        for _, _, content in variants:
            with Image.open(BytesIO(content)) as output:
                self.assertEqual(output.format, "WEBP")
                self.assertEqual(output.mode, "RGBA")
        small = BytesIO()
        Image.new("RGB", (200, 100)).save(small, "PNG")
        self.assertEqual([(w, h) for w, h, _ in encode_variants(small.getvalue())], [(200, 100)])

    def test_source_cdn_variants_keep_crop_and_reject_incomplete_path(self):
        url = "https://images.lumacdn.com/cdn-cgi/image/format=auto,fit=cover,width=1920,height=1080/uploads/event.webp"
        variants = image_sources(url)
        self.assertIn("width=480,height=270", variants["small"])
        self.assertIn("width=960,height=540", variants["full"])
        self.assertIn("480w", variants["srcset"])
        incomplete = "https://images.lumacdn.com/cdn-cgi/image/width=100"
        self.assertEqual(image_sources(incomplete)["full"], incomplete)
        regular = "https://example.org/width=1920/event.png"
        self.assertEqual(image_sources(regular)["small"], regular)

    def test_public_https_image_validation(self):
        for url in ["data:image/png;base64,abc", "javascript:alert(1)", "http://example.org/a.jpg", "https://localhost/a", "https://127.0.0.1/a", "https://169.254.169.254/a", "https://[::1]/a", "https://user:secret@example.org/a", "https://example.org:9999/a", "https://test.internal/a"]:
            with self.subTest(url=url):
                self.assertEqual(image_url(url), "")
                with self.assertRaises(ValidationError):
                    validate_image_url(url)
        self.assertEqual(image_url({"contentUrl": "/poster.webp"}, "https://example.org/event"), "https://example.org/poster.webp")
        self.assertEqual(image_url(["invalid", {"url": "https://example.org/image.png"}]), "https://example.org/image.png")

    def test_structured_images_and_multi_event_og_guard(self):
        nodes = [{"@type": "Event", "name": "Robótica Perú", "startDate": "2027-05-10", "url": "https://example.org/events/robotica", "image": [{"url": "/robotica.webp"}]}, {"@type": "Event", "name": "Python Perú", "startDate": "2027-05-11", "url": "https://example.org/events/python"}]
        html = '<meta property="og:image" content="https://example.org/generic.jpg"><script type="application/ld+json">' + json.dumps(nodes) + '</script>'
        items, _ = extract(html, "https://example.org/calendar")
        self.assertEqual(items[0].image_url, "https://example.org/robotica.webp")
        self.assertEqual(items[1].image_url, "")

    def test_backfill_requires_matching_event_and_never_uses_shared_og(self):
        event = SimpleNamespace(title="Python Meetup Lima", start_date=timezone.localdate())
        html = '<title>Python Meetup Lima · Organizador</title><meta property="og:image" content="/poster.webp">'
        self.assertEqual(find_event_image(event, html, "https://example.org/meetup"), "https://example.org/poster.webp")
        self.assertEqual(find_event_image(event, html, "https://example.org/meetup", shared=True), "")
        self.assertEqual(find_event_image(event, html.replace("Python Meetup Lima", "Calendario de eventos"), "https://example.org/meetup"), "")
