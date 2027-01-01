import copy
import io
import json
import tempfile
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from events.models import Community, CrawlRun, Event, Evidence, Source, Sponsor, Topic
from events.services.browser_security import browser_headers
from events.services.public_catalog import catalog
from events.services.public_snapshot import (
    publication_data,
    require_build_database,
    restore_public_snapshot,
    validate_snapshot,
)
from events.services.static_site import build_static_site, public_assets
from scripts.cloudflare_target import production_branch
from scripts.verificar_github import check_public_data, forbidden, has_credential


@override_settings(PUBLIC_ACCOUNTS_ENABLED=False, PRESENCE_ENABLED=False)
class PublicSnapshotTests(TestCase):
    def setUp(self):
        self.topic = Topic.objects.create(id=45, name="Software", slug="software")
        self.community = Community.objects.create(
            id=82,
            name="Organizador público",
            slug="publico",
            research_notes=["PRIVATE_RESEARCH"],
            social_links=["PRIVATE_SOCIAL"],
            universities=["PRIVATE_UNIVERSITY"],
        )
        self.private = Community.objects.create(
            name="PRIVATE_DIRECTORY", slug="privada"
        )
        self.source = Source.objects.create(
            name="Agenda oficial",
            community=self.private,
            url="https://example.org/agenda",
            note="PRIVATE_SOURCE_NOTE",
        )
        self.event = Event.objects.create(
            id=325,
            title="Encuentro de Python",
            slug="python-publico",
            fingerprint="public-fingerprint",
            community=self.community,
            start_date=timezone.localdate() + timedelta(days=1),
            end_date=timezone.localdate() + timedelta(days=3),
            city="Lima",
            mode="onsite",
            price="paid",
            price_amount="50.00",
            price_currency="PEN",
            registration_url="https://example.org/evento",
            registration="open",
            notes="Nota publicada y visible",
            description="Contenido del evento.",
        )
        self.event.topics.add(self.topic)
        self.alias = Event.objects.create(
            id=210,
            title="Título anterior",
            slug="python-anterior",
            fingerprint="alias",
            community=self.community,
            start_date=self.event.start_date,
            superseded_by=self.event,
        )
        Event.objects.create(
            title="PRIVATE_DRAFT",
            slug="borrador",
            fingerprint="draft",
            community=self.private,
            start_date=self.event.start_date,
            is_published=False,
        )
        Evidence.objects.create(
            source=self.source,
            event=self.event,
            url="https://example.org/anuncio",
            extracted={"original": "PRIVATE_RAW_TEXT"},
            live=True,
        )
        Sponsor.objects.create(
            name="Patrocinador publicado",
            event=self.event,
            evidence_url="https://example.org/patrocinadores",
        )
        CrawlRun.objects.create(
            source=self.source,
            finished_at=timezone.now(),
            status="ok",
            error="PRIVATE_CRAWL_LOG",
        )

    def clear_editorial_fixture(self):
        Event.objects.all().delete()
        Source.objects.all().delete()
        Community.objects.all().delete()
        Topic.objects.all().delete()

    def test_projection_excludes_research_unpublished_profiles_and_raw_text(self):
        data = publication_data()
        validate_snapshot(data)
        self.assertNotIn("PRIVATE_", json.dumps(data))
        self.assertEqual([row["id"] for row in data["events"]], [325])
        self.assertEqual(
            data["communities"],
            [{"id": 82, "name": "Organizador público", "slug": "publico"}],
        )
        self.assertEqual(data["events"][0]["topics"], [45])
        self.assertEqual(data["events"][0]["notes"], "Nota publicada y visible")
        self.assertEqual(
            data["aliases"], [{"id": 210, "slug": "python-anterior", "target": 325}]
        )

    def test_public_luma_links_keep_the_event_and_leave_local_evidence_alone(self):
        link = "https://luma.com/demo?tk=sample&lang=es%2DPE#agenda"
        Event.objects.filter(pk=self.event.pk).update(registration_url=link)
        Source.objects.filter(pk=self.source.pk).update(url=link)
        Evidence.objects.filter(event=self.event).update(url=link)
        data = publication_data()
        validate_snapshot(data)
        for section, field in (
            ("events", "registration_url"),
            ("sources", "url"),
            ("evidence", "url"),
        ):
            self.assertEqual(
                data[section][0][field], "https://luma.com/demo?lang=es%2DPE#agenda"
            )
        self.assertEqual(Evidence.objects.get(event=self.event).url, link)

    def test_unsafe_links_are_blocked_without_echoing_their_contents(self):
        data = publication_data()
        for section, field, link in (
            ("events", "registration_url", "javascript:PRIVATE"),
            ("events", "image_url", "https://user:PRIVATE@example.org/"),
            ("events", "registration_url", "https://luma.com/demo?tk=PRIVATE"),
            ("sources", "url", "https://example.org/?access%5Ftoken=PRIVATE"),
            ("evidence", "url", "http://127.0.0.1/PRIVATE"),
            ("sponsors", "url", "//example.org/PRIVATE"),
            ("sponsors", "evidence_url", "https://example.org/#api-key=PRIVATE"),
        ):
            with self.subTest(section=section, field=field):
                changed = copy.deepcopy(data)
                changed[section][0][field] = link
                with self.assertRaisesMessage(ValueError, "Enlace público") as error:
                    validate_snapshot(changed)
                self.assertNotIn("PRIVATE", str(error.exception))
                with self.assertRaises(ValueError):
                    check_public_data("data/public_events.json", json.dumps(changed))

    def test_detail_and_calendar_only_expose_published_targets(self):
        for suffix in ("", "calendario.ics"):
            response = self.client.get("/eventos/borrador/" + suffix)
            self.assertEqual(response.status_code, 404)
            self.assertNotIn(b"PRIVATE_DRAFT", response.content)
            self.assertRedirects(
                self.client.get(self.alias.get_absolute_url() + suffix),
                self.event.get_absolute_url() + suffix,
                status_code=301,
            )
        Event.objects.filter(pk=self.event.pk).update(is_published=False)
        for event in (self.alias, self.event):
            for suffix in ("", "calendario.ics"):
                self.assertEqual(
                    self.client.get(event.get_absolute_url() + suffix).status_code, 404
                )
        self.assertEqual(catalog()["aliases"], {})

    def test_catalogue_sends_fields_and_keeps_markup_in_the_template(self):
        title = 'Taller <em>datos</em> & "análisis"'
        Event.objects.filter(pk=self.event.pk).update(title=title)
        data = self.client.get("/eventos.json").json()
        self.assertEqual(data["version"], 2)
        [row] = data["events"]
        self.assertEqual(row["title"], title)
        self.assertEqual(row["url"], self.event.get_absolute_url())
        self.assertNotIn("card", row)
        self.assertEqual(row["display"]["tags"], ["Software"])
        self.assertTrue(row["display"]["can_register"])
        self.assertContains(
            self.client.get("/guardados/"), '<template id="catalogue-card">'
        )
        detail = self.client.get(row["url"])
        self.assertContains(detail, "&lt;em&gt;datos&lt;/em&gt;")
        self.assertNotContains(detail, "<em>datos</em>")

    def test_local_html_calendar_and_catalogue_omit_unapproved_urls(self):
        invalid = "https://example.org/event?token=PRIVATE_VALUE"
        Event.objects.filter(pk=self.event.pk).update(registration_url=invalid)
        Evidence.objects.filter(event=self.event).update(url=invalid)
        Sponsor.objects.filter(event=self.event).update(evidence_url=invalid)
        for path in (
            "/",
            self.event.get_absolute_url(),
            self.event.get_absolute_url() + "calendario.ics",
            "/eventos.json",
        ):
            self.assertNotContains(self.client.get(path), "PRIVATE_VALUE")
        self.assertEqual(catalog()["events"][0]["registration_url"], "")

    def test_browser_controls_separate_local_and_public_origins(self):
        local = self.client.get("/")
        self.assertNotIn("Strict-Transport-Security", local.headers)
        self.assertNotIn("googletagmanager", local["Content-Security-Policy"])
        headers = browser_headers(
            pages=True,
            analytics=True,
            images=["https://cdn.example.org/banner.png", "/static/example.webp"],
        )
        self.assertEqual(headers["Strict-Transport-Security"], "max-age=31536000")
        self.assertIn("https://cdn.example.org", headers["Content-Security-Policy"])
        for source in (headers, local.headers):
            self.assertEqual(source["Referrer-Policy"], "no-referrer")
            self.assertEqual(source["X-Frame-Options"], "DENY")
            self.assertEqual(source["X-Content-Type-Options"], "nosniff")
            for directive in (
                "base-uri 'none'",
                "script-src-attr 'none'",
                "frame-ancestors 'none'",
            ):
                self.assertIn(directive, source["Content-Security-Policy"])
            self.assertNotIn("unsafe-inline", source["Content-Security-Policy"])

    def test_search_suggestions_only_index_upcoming_public_events(self):
        response = self.client.get("/busqueda.json")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "PRIVATE_")
        [item] = response.json()
        self.assertEqual(item["url"], self.event.get_absolute_url())
        self.assertEqual(item["title"], self.event.title)
        self.assertEqual(item["end"], self.event.end_date.isoformat())
        self.assertIn(self.topic.name, item["search"])
        self.assertNotIn("card", item)
        for status in ("cancelled", "postponed"):
            Event.objects.filter(pk=self.event.pk).update(status=status)
            self.assertEqual(self.client.get("/busqueda.json").json(), [])
        yesterday = timezone.localdate() - timedelta(days=1)
        Event.objects.filter(pk=self.event.pk).update(
            status="announced", start_date=yesterday, end_date=yesterday
        )
        self.assertEqual(self.client.get("/busqueda.json").json(), [])

    def test_roundtrip_preserves_ids_sources_multiday_cards_and_details(self):
        data = publication_data()
        expected = catalog()
        self.clear_editorial_fixture()
        with patch("events.services.public_snapshot.require_build_database"):
            restore_public_snapshot(data)
        restored = catalog()
        for row in (expected, restored):
            row.pop("generated_at")
        self.assertEqual(restored, expected)
        self.assertEqual(
            Event.objects.get(pk=325).date_range_label, self.event.date_range_label
        )
        self.assertEqual(Event.objects.get(pk=210).superseded_by_id, 325)
        self.assertEqual(Community.objects.count(), 1)
        self.assertEqual(Evidence.objects.get().extracted, {})
        self.assertEqual(Source.objects.get().note, "")
        with tempfile.TemporaryDirectory() as root:
            result = build_static_site(
                Path(root) / "site", refresh_private=False, persist_config=False
            )
            directory = Path(result["directory"])
            self.assertIn(
                '<template id="catalogue-card">', (directory / "index.html").read_text()
            )
            headers = (directory / "_headers").read_text()
            self.assertIn("/static/*\n  Cache-Control: public, max-age=3600", headers)
            self.assertNotIn("Cache-Control", headers.split("/static/*")[0])
            self.assertIn("Strict-Transport-Security: max-age=31536000", headers)
            self.assertIn("frame-ancestors 'none'", headers)
            self.assertTrue(
                all(len(line.encode()) <= 2000 for line in headers.splitlines())
            )
            self.assertNotIn(
                "innerHTML", (directory / "static/catalogue.js").read_text()
            )
            self.assertEqual(
                json.loads((directory / "busqueda.json").read_text()),
                self.client.get("/busqueda.json").json(),
            )
            detail = (directory / "eventos/python-publico/index.html").read_text()
            self.assertIn("Patrocinador publicado", detail)
            self.assertIn("Agenda oficial", detail)
            self.assertIn("https://example.org/anuncio", detail)
            self.assertIn(
                "/eventos/python-anterior/ /eventos/python-publico/ 301",
                (directory / "_redirects").read_text(),
            )
            self.assertNotIn("PRIVATE_", detail)

    def test_alias_chains_resolve_to_the_published_event(self):
        Event.objects.create(
            id=190,
            title="Alias antiguo",
            slug="alias-antiguo",
            fingerprint="alias2",
            community=self.community,
            start_date=self.event.start_date,
            superseded_by=self.alias,
        )
        aliases = publication_data()["aliases"]
        self.assertEqual(
            aliases[0], {"id": 190, "slug": "alias-antiguo", "target": 325}
        )

    def test_restore_refuses_a_nonempty_database_and_preserves_existing_data(self):
        data = publication_data()
        original = Event.objects.count()
        with (
            patch("events.services.public_snapshot.require_build_database"),
            self.assertRaisesMessage(ValueError, "debe estar vacía"),
        ):
            restore_public_snapshot(data)
        self.assertEqual(Event.objects.count(), original)
        self.assertTrue(Community.objects.filter(pk=self.private.pk).exists())

    @override_settings(PUBLIC_BUILD=False)
    def test_restore_is_disabled_in_the_normal_editorial_environment(self):
        with self.assertRaisesMessage(ValueError, "No uses tu base local"):
            restore_public_snapshot(publication_data())
        self.assertTrue(Event.objects.filter(pk=325).exists())

    @override_settings(PUBLIC_BUILD=True)
    def test_build_flag_alone_does_not_allow_using_the_editorial_database(self):
        fake = SimpleNamespace(settings_dict={"NAME": "venti"})
        with (
            patch("events.services.public_snapshot.connection", fake),
            self.assertRaisesMessage(ValueError, "base temporal"),
        ):
            require_build_database()
        fake.settings_dict["NAME"] = "venti_public_build_checks"
        with patch("events.services.public_snapshot.connection", fake):
            require_build_database()

    def test_unknown_private_fields_and_broken_references_are_rejected(self):
        data = publication_data()
        with_private_field = copy.deepcopy(data)
        with_private_field["communities"][0]["research_notes"] = ["PRIVATE"]
        with self.assertRaisesMessage(ValueError, "Campos no permitidos"):
            validate_snapshot(with_private_field)
        nested = copy.deepcopy(data)
        nested["events"][0]["notes"] = {"research": "PRIVATE"}
        with self.assertRaisesMessage(ValueError, "Datos anidados"):
            validate_snapshot(nested)
        data["events"][0]["community_id"] = 999999
        self.clear_editorial_fixture()
        with (
            patch("events.services.public_snapshot.require_build_database"),
            self.assertRaisesMessage(ValueError, "Organizador ausente"),
        ):
            restore_public_snapshot(data)
        self.assertEqual(Topic.objects.count(), 0)
        self.assertEqual(Event.objects.count(), 0)


class GitIndexPrivacyTests(SimpleTestCase):
    def test_only_reviewed_static_files_and_manifest_images_can_ship(self):
        with (
            tempfile.TemporaryDirectory() as root,
            override_settings(BASE_DIR=Path(root)),
        ):
            (Path(root) / "data").mkdir()
            image = "b" * 20
            (Path(root) / "data/event_image_assets.json").write_text(
                json.dumps({image: [{"width": 480, "height": 230, "bytes": 123}]})
            )
            assets = public_assets()
            self.assertIn(f"event-images/{image}-480.webp", assets)
            self.assertIn("catalogue.js", assets)
            for unexpected in (
                "debug.json",
                "test.png",
                "presence.js",
                f"event-images/{image}-960.webp",
            ):
                self.assertNotIn(unexpected, assets)

    def test_literal_credentials_and_private_manifest_fields_are_rejected(self):
        for key in (
            b"CLOUDFLARE_API_TOKEN",
            b"POSTGRES_PASSWORD",
            b"DJANGO_SECRET_KEY",
        ):
            self.assertTrue(has_credential(key + b"='sample-value'"))
        self.assertTrue(
            has_credential(b"DATABASE_URL=postgresql://user:example@localhost/db")
        )
        self.assertFalse(
            has_credential(
                b"  CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}"
            )
        )
        self.assertFalse(
            has_credential(b"DJANGO_SECRET_KEY=replace-with-a-long-random-secret")
        )
        with self.assertRaises(ValueError):
            check_public_data(
                "data/public_site.json",
                json.dumps(
                    {
                        "site_url": "https://example.org",
                        "ga4_measurement_id": "",
                        "secret": "PRIVATE",
                    }
                ),
            )
        with self.assertRaises(ValueError):
            check_public_data("data/event_image_assets.json", '{"private": []}')

    def test_public_code_and_approved_data_are_allowed(self):
        for name in (
            ".env.example",
            "templates/events/home.html",
            "templates/private/communities.html",
            "static/app.css",
            ".github/workflows/publicar.yml",
            "data/public_events.json",
            "data/public_site.json",
            "data/event_image_assets.json",
        ):
            with self.subTest(name=name):
                self.assertFalse(forbidden(name))

    def test_local_credentials_databases_and_research_are_rejected(self):
        for name in (
            ".env",
            ".env.local",
            "app/.env.example",
            ".dev.vars",
            "cloudflare/.dev.vars.production",
            ".ssh/id_ed25519",
            "private-key.p12",
            "docs/INVESTIGACION_LOCAL.md",
            "docs/preview-communities.png",
            "designs/preview.html",
            "backup.sql.gz",
            "db.sqlite3-wal",
            "session.har",
            "server.log",
            "private/comunidades.html",
            "private/comunidades.md",
            ".runtime/pgdata/postgresql.conf",
            "backup.dump",
            "db.sqlite3",
            "data/discovery_research.json",
            "data/national_research.json",
            "data/private/mis-datos.json",
            ".venv/bin/python",
            "dist.zip",
            "dist/index.html",
            ".impeccable/review/communities-mobile.png",
        ):
            with self.subTest(name=name):
                self.assertTrue(forbidden(name))


class CloudflareTargetTests(SimpleTestCase):
    def test_existing_direct_upload_production_branch_is_preserved(self):
        for branch in ("production", "main"):
            response = MagicMock()
            response.__enter__.return_value = io.BytesIO(
                json.dumps(
                    {
                        "success": True,
                        "result": {"name": "perueventos", "production_branch": branch},
                    }
                ).encode()
            )
            with patch(
                "scripts.cloudflare_target.urlopen", return_value=response
            ) as fetch:
                self.assertEqual(
                    production_branch("a" * 32, "perueventos", "token-for-test"), branch
                )
                self.assertEqual(
                    fetch.call_args.args[0].full_url,
                    "https://api.cloudflare.com/client/v4/accounts/"
                    + "a" * 32
                    + "/pages/projects/perueventos",
                )

    def test_invalid_account_and_branch_do_not_produce_a_deployment_target(self):
        with self.assertRaisesMessage(ValueError, "32 caracteres"):
            production_branch("cuenta-invalida", "perueventos", "test-token")
        response = MagicMock()
        response.__enter__.return_value = io.BytesIO(
            json.dumps(
                {
                    "success": True,
                    "result": {
                        "name": "perueventos",
                        "production_branch": "main\ninvalid",
                    },
                }
            ).encode()
        )
        with (
            patch("scripts.cloudflare_target.urlopen", return_value=response),
            self.assertRaisesMessage(ValueError, "rama de producción válida"),
        ):
            production_branch("a" * 32, "perueventos", "test-token")
