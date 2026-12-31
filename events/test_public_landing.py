import stat
import tempfile
import zipfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from events.models import Community, SavedEvent, Source
from events.services.extractors import Candidate
from events.services.ingestion import ingest
from events.services.private_directory import export_private_directory
from events.services.refresh import refresh_events
from events.services.static_site import build_static_site, public_config


@override_settings(PUBLIC_ACCOUNTS_ENABLED=False, PRESENCE_ENABLED=False)
class PublicLandingTests(TestCase):
    def test_an_old_community_filter_does_not_reveal_the_private_directory(self):
        private_community = Community.objects.create(name="COMUNIDAD_SOLO_DUENO", slug="solo-dueno")
        response = self.client.get("/", {"community": private_community.pk})
        self.assertNotContains(response, private_community.name)
        self.assertNotIn("community", response.context["form"].fields)

    def test_suspended_accounts_do_not_dispatch_email_reminders(self):
        from events.tasks import deliver_reminders

        with patch("events.services.reminders.send_due_reminders") as send:
            self.assertEqual(deliver_reminders(), 0)
            send.assert_not_called()
    @classmethod
    def setUpTestData(cls):
        cls.community = Community.objects.create(
            name="Organizador público",
            slug="publico",
            research_notes=[
                {
                    "text": "SOLO_DUENO_INVESTIGACION",
                    "evidence_url": "https://example.org/evidencia",
                }
            ],
        )
        cls.source = Source.objects.create(
            name="Fuente oficial",
            community=cls.community,
            url="https://example.org/calendario",
            note="SOLO_DUENO_FUENTE",
        )
        cls.event = ingest(
            Candidate(
                title="Encuentro de Python",
                start_date=timezone.localdate() + timedelta(days=2),
                url="https://example.org/evento",
                city="Lima",
                organizer=cls.community.name,
            ),
            cls.source,
            live=True,
        )[0]

    def test_landing_and_agenda_need_no_account_or_presence_cookie(self):
        response = self.client.get("/")
        self.assertContains(response, 'data-save-event="' + str(self.event.pk) + '"')
        for text in [
            'href="/comunidades/"',
            'href="/login/"',
            'href="/crear-cuenta/"',
            "data-active-visitors",
            'name="community"',
        ]:
            self.assertNotContains(response, text)
        self.assertNotIn("venti_visitor", response.cookies)
        self.assertNotIn("sessionid", response.cookies)
        self.assertEqual(self.client.get("/guardados/").status_code, 200)
        self.assertContains(
            self.client.get("/guardados/"), "Se guardan en este navegador"
        )

    def test_private_and_account_routes_are_closed_even_for_an_existing_user(self):
        owner = get_user_model().objects.create_user("propietario")
        SavedEvent.objects.create(user=owner, event=self.event)
        self.client.force_login(owner)
        for path in [
            "/comunidades/",
            "/comunidades",
            "/login/",
            "/crear-cuenta/",
            "/logout/",
            "/admin/",
            "/admin/login/",
            "/presencia/",
            "/private/comunidades.html",
            "/private/comunidades.md",
            f"/eventos/{self.event.pk}/guardar/",
            f"/eventos/{self.event.pk}/recordatorio/",
            f"/eventos/{self.event.pk}/reportar/",
        ]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(SavedEvent.objects.filter(user=owner).count(), 1)

    def test_public_catalogue_has_no_source_notes_research_or_unpublished_events(self):
        hidden = ingest(
            Candidate(
                "SOLO_DUENO_EVENTO", timezone.localdate(), "https://example.org/privado"
            ),
            self.source,
        )[0]
        hidden.is_published = False
        hidden.save()
        response = self.client.get("/eventos.json")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual([row["id"] for row in data["events"]], [str(self.event.pk)])
        self.assertNotIn("SOLO_DUENO", response.content.decode())
        self.assertNotIn("research_notes", data["events"][0])

    @patch("events.services.research.research_registry", return_value={"pending": []})
    def test_private_exports_are_owner_only_and_replace_updated_information(
        self, registry
    ):
        with (
            tempfile.TemporaryDirectory() as root,
            override_settings(PRIVATE_DIRECTORY_PATH=Path(root) / "private"),
        ):
            paths = export_private_directory()
            html, markdown = Path(paths["html"]), Path(paths["markdown"])
            self.assertIn("SOLO_DUENO_FUENTE", html.read_text())
            self.assertIn("SOLO_DUENO_INVESTIGACION", markdown.read_text())
            self.assertEqual(stat.S_IMODE(html.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(html.parent.stat().st_mode), 0o700)
            self.source.note = "NOTA_ACTUALIZADA"
            self.source.save()
            export_private_directory()
            self.assertIn("NOTA_ACTUALIZADA", html.read_text())
            self.assertNotIn("SOLO_DUENO_FUENTE", html.read_text())

    @patch("events.services.discovery.discover", return_value={})
    @patch("events.services.discovery.probe_links", return_value={})
    @patch("events.services.refresh.refresh_sources", return_value={})
    @patch("events.services.research.research_registry", return_value={"pending": []})
    def test_refresh_updates_the_private_files_after_commit(
        self, registry, sources, probe, discover
    ):
        with (
            tempfile.TemporaryDirectory() as root,
            override_settings(PRIVATE_DIRECTORY_PATH=Path(root) / "private"),
        ):
            with self.captureOnCommitCallbacks(execute=True):
                refresh_events(0, 0, 0)
            self.assertIn(
                "SOLO_DUENO_INVESTIGACION",
                (Path(root) / "private/comunidades.html").read_text(),
            )

    def test_public_export_is_portable_and_excludes_private_material(self):
        with tempfile.TemporaryDirectory() as root:
            report = build_static_site(
                Path(root) / "site", ga4_id="", refresh_private=False, persist_config=False
            )
            directory = Path(report["directory"])
            with zipfile.ZipFile(report["zip"]) as archive:
                names = archive.namelist()
                self.assertIn("index.html", names)
                self.assertIn("guardados/index.html", names)
                self.assertIn("404.html", names)
                self.assertIn("eventos.json", names)
                self.assertIn("busqueda.json", names)
                self.assertTrue(
                    all(
                        not any(
                            part in name.split("/")
                            for part in [
                                "private",
                                "comunidades",
                                ".env",
                                ".runtime",
                                "data",
                                "templates",
                            ]
                        )
                        for name in names
                    )
                )
                for name in names:
                    if name.endswith((".html", ".json")):
                        self.assertNotIn(b"SOLO_DUENO", archive.read(name))
            self.assertNotIn(
                "data-active-visitors", (directory / "index.html").read_text()
            )
            self.assertNotIn("data-ga4-id=", (directory / "index.html").read_text())
            self.assertFalse(report["google_analytics_configured"])
            self.assertIn(
                "cloudflareinsights.com", (directory / "_headers").read_text()
            )
            self.assertTrue(
                (
                    directory / self.event.get_absolute_url().strip("/") / "index.html"
                ).exists()
            )

    def test_google_tag_requires_a_real_configuration_and_headers_allow_it(self):
        with tempfile.TemporaryDirectory() as root:
            report = build_static_site(
                Path(root) / "site",
                ga4_id="G-TEST123456",
                refresh_private=False,
                persist_config=False,
            )
            directory = Path(report["directory"])
            self.assertIn(
                'data-ga4-id="G-TEST123456"', (directory / "index.html").read_text()
            )
            self.assertIn(
                "/static/analytics.js", (directory / "index.html").read_text()
            )
            self.assertIn(
                "https://www.googletagmanager.com", (directory / "_headers").read_text()
            )
            self.assertIn(
                "https://*.google-analytics.com", (directory / "_headers").read_text()
            )
            self.assertIn("https://*.google.com", (directory / "_headers").read_text())

    def test_export_refuses_an_unrelated_directory_and_bad_analytics_ids(self):
        with tempfile.TemporaryDirectory() as root:
            output = Path(root) / "site"
            output.mkdir()
            (output / "mi-documento.txt").write_text("Conservar")
            with self.assertRaises(ValueError):
                build_static_site(output, refresh_private=False)
            self.assertEqual((output / "mi-documento.txt").read_text(), "Conservar")
        with self.assertRaises(ValueError):
            public_config(ga4_id='G-INVALIDO"<script>', persist=False)
        with self.assertRaises(ValueError):
            public_config(site_url="https://usuario:clave@example.org", persist=False)
