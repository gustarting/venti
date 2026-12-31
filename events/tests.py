import json
from datetime import timedelta, datetime, date
from zoneinfo import ZoneInfo
from unittest.mock import patch
from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from events.models import *
from events.services.extractors import extract, Candidate
from events.services.ingestion import ingest
from events.services.http import validate_public_url, FetchBlocked
from events.services.reminders import send_due_reminders


@override_settings(PUBLIC_ACCOUNTS_ENABLED=True)
class AppTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.community = Community.objects.create(
            name="Test Perú", slug="test", website="https://example.org/"
        )
        cls.source = Source.objects.create(
            community=cls.community, name="Fuente", url="https://example.org/"
        )
        cls.topic = Topic.objects.create(
            name="Software Engineering", slug="software-engineering"
        )
        cls.user = get_user_model().objects.create_user(
            "programador", "test@example.org", "Strong!LongPassword012"
        )
        cls.other = get_user_model().objects.create_user(
            "designer", "other@example.org", "Strong!LongPassword012"
        )

    def event(self, days=2, title="Python Meetup", **kw):
        item = Candidate(
            title,
            timezone.localdate() + timedelta(days=days),
            "https://example.org/" + str(days) + title,
            starts_at=timezone.now() + timedelta(days=days),
            description="Software Engineering",
            city="Lima",
            mode="onsite",
            **kw,
        )
        return ingest(item, self.source, live=True)[0]

    def test_all_future_dates_without_horizon(self):
        future = {self.event(d) for d in (0, 119, 120, 366, 1800)}
        self.event(-1)
        self.assertEqual(set(Event.objects.upcoming()), future)
        response = self.client.get("/")
        self.assertEqual(response.context["total"], 5)
        self.assertContains(response, "5</strong> eventos · desde el")

    def test_cancelled_and_postponed_hidden(self):
        self.event(status="cancelled")
        self.event(3, title="Postponed", status="postponed")
        self.assertFalse(Event.objects.upcoming().exists())

    def test_nontech_outing_hidden(self):
        self.event(title="LEAD Expedition")
        self.assertFalse(Event.objects.upcoming().exists())

    def test_month_week_day_and_search(self):
        e = self.event()
        for mode in ["month", "week", "day"]:
            r = self.client.get("/", {"view": mode, "q": "Python"})
            self.assertEqual(r.status_code, 200)
            self.assertContains(r, e.title)
        self.assertNotContains(self.client.get("/", {"q": "not found"}), e.title)

    def test_filter_topics_city_mode_price(self):
        e = self.event(price="free")
        r = self.client.get(
            "/",
            {"topic": self.topic.pk, "city": "Lima", "mode": "onsite", "price": "free"},
        )
        self.assertContains(r, e.title)
        self.assertNotContains(self.client.get("/", {"mode": "online"}), e.title)

    def test_unknown_topic_does_not_crash(self):
        self.assertEqual(self.client.get("/", {"topic": 9999}).status_code, 200)

    def test_deduplicate_repeated_ingestion(self):
        self.event()
        self.event()
        self.assertEqual(Event.objects.count(), 1)
        self.assertEqual(Evidence.objects.count(), 1)

    def test_calendar_link_does_not_merge_distinct_events(self):
        day = timezone.localdate() + timedelta(days=1)
        for title in ["AI Forum", "Python Forum"]:
            ingest(
                Candidate(title, day, "https://example.org/calendar"), self.source, True
            )
        self.assertEqual(Event.objects.count(), 2)

    def test_favorite_is_post_and_user_scoped(self):
        e = self.event()
        self.client.force_login(self.user)
        self.assertEqual(
            self.client.get(reverse("toggle_saved", args=[e.pk])).status_code, 405
        )
        self.client.post(reverse("toggle_saved", args=[e.pk]))
        self.assertTrue(SavedEvent.objects.filter(user=self.user, event=e).exists())
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("saved")), e.title)

    def test_favorite_toggle(self):
        e = self.event()
        self.client.force_login(self.user)
        self.client.post(reverse("toggle_saved", args=[e.pk]))
        self.client.post(reverse("toggle_saved", args=[e.pk]))
        self.assertFalse(SavedEvent.objects.exists())

    def test_no_reminder_without_event_hour(self):
        e = self.event()
        e.starts_at = None
        e.save()
        self.client.force_login(self.user)
        self.client.post(reverse("add_reminder", args=[e.pk]), {"hours": 24})
        self.assertFalse(Reminder.objects.exists())

    def test_reminder_dedup_and_ownership(self):
        e = self.event()
        self.client.force_login(self.user)
        for _ in range(2):
            self.client.post(reverse("add_reminder", args=[e.pk]), {"hours": 24})
        self.assertEqual(Reminder.objects.count(), 1)
        self.client.force_login(self.other)
        r = Reminder.objects.first()
        self.assertEqual(
            self.client.post(reverse("delete_reminder", args=[r.pk])).status_code, 404
        )

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_email_sent_once(self):
        e = self.event()
        Reminder.objects.create(
            user=self.user, event=e, due_at=timezone.now() - timedelta(minutes=1)
        )
        self.assertEqual(send_due_reminders(), 1)
        self.assertEqual(send_due_reminders(), 0)
        from django.core import mail

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("\nFecha:", mail.outbox[0].body)

    def test_ical_has_safe_escaping(self):
        e = self.event(title="Python, Cloud; Meetup")
        r = self.client.get(reverse("ical", args=[e.slug]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, r"Python\, Cloud\; Meetup", status_code=200)
        self.assertIn(b"BEGIN:VCALENDAR", r.content)

    def test_ical_unknown_time_is_all_day(self):
        e = self.event()
        e.starts_at = None
        e.save()
        r = self.client.get(reverse("ical", args=[e.slug]))
        self.assertIn(b"DTSTART;VALUE=DATE:", r.content)

    def test_report_requires_login(self):
        e = self.event()
        self.assertEqual(
            self.client.post(
                reverse("report", args=[e.pk]), {"message": "Cambio"}
            ).status_code,
            302,
        )
        self.client.force_login(self.user)
        self.client.post(reverse("report", args=[e.pk]), {"message": "Cambio de fecha"})
        self.assertEqual(EventReport.objects.count(), 1)

    def test_csrf_enforced(self):
        e = self.event()
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.user)
        self.assertEqual(c.post(reverse("toggle_saved", args=[e.pk])).status_code, 403)

    def test_xss_escaped(self):
        e = self.event(title='<script>alert("x")</script> Python')
        r = self.client.get(e.get_absolute_url())
        self.assertNotContains(r, '<script>alert("x")</script>')
        self.assertContains(r, "&lt;script&gt;")

    def test_safe_login_redirect(self):
        r = self.client.post(
            reverse("login"),
            {
                "username": "programador",
                "password": "Strong!LongPassword012",
                "next": "https://evil.example",
            },
        )
        self.assertEqual(r.url, reverse("saved"))

    def test_auth_rate_limit(self):
        for _ in range(20):
            self.client.post(reverse("login"), {"username": "no", "password": "no"})
        self.assertEqual(
            self.client.post(
                reverse("login"), {"username": "no", "password": "no"}
            ).status_code,
            429,
        )

    def test_signup_password_rules(self):
        r = self.client.post(
            reverse("signup"),
            {
                "username": "new",
                "email": "new@example.org",
                "password1": "123",
                "password2": "123",
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username="new").exists())

    def test_private_page_not_cached(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/")["Cache-Control"], "private, no-store")

    def test_sources_and_health(self):
        self.assertEqual(self.client.get(reverse("sources")).status_code, 404)
        self.assertEqual(self.client.get(reverse("health")).json(), {"status": "ok"})


class ExtractorTests(TestCase):
    def test_jsonld_dated_event_and_sponsor(self):
        doc = {
            "@type": "Event",
            "name": "AI Day",
            "startDate": "2026-11-01T09:00:00-05:00",
            "sponsor": {"name": "Example"},
            "offers": {"price": 0, "availability": "https://schema.org/InStock"},
            "location": {"@type": "Place", "address": {"addressLocality": "Lima"}},
        }
        items, _ = extract(
            '<script type="application/ld+json">' + json.dumps(doc) + "</script>",
            "https://example.org",
        )
        self.assertEqual(items[0].price, "free")
        self.assertEqual(items[0].registration, "open")
        self.assertEqual(items[0].sponsors[0]["name"], "Example")

    def test_never_guess_missing_year(self):
        doc = {"@type": "Event", "name": "AI Day", "startDate": "12 de octubre"}
        self.assertEqual(
            extract(
                '<script type="application/ld+json">' + json.dumps(doc) + "</script>",
                "https://example.org",
            )[0],
            [],
        )

    def test_bevy_extracts_metadata_not_translation_strings(self):
        data = {
            "props": {
                "pageProps": {
                    "prerenderData": {
                        "upcomingEvents": {
                            "results": [
                                {
                                    "title": "DevFest",
                                    "start_date": "2026-11-14T14:00:00Z",
                                    "url": "https://example.org/e",
                                    "description": "Python cloud",
                                }
                            ]
                        }
                    },
                    "translation": {"start_date": "Inicio", "title": "Título"},
                }
            }
        }
        items, _ = extract(
            '<script id="__NEXT_DATA__">' + json.dumps(data) + "</script>",
            "https://gdg.community.dev/test",
            "bevy",
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].starts_at.hour, 14)

    def test_private_ip_and_redirect_target_denied(self):
        with self.assertRaises(FetchBlocked):
            validate_public_url("http://127.0.0.1", {"127.0.0.1"})
        with self.assertRaises(FetchBlocked):
            validate_public_url("https://evil.org", {"example.org"})
        with self.assertRaises(FetchBlocked):
            validate_public_url("file:///etc/passwd", set())

    def test_invalid_iso_date_ignored(self):
        doc = {"@type": "Event", "name": "AI", "startDate": "2026-99-99"}
        self.assertEqual(
            extract(
                '<script type="application/ld+json">' + json.dumps(doc) + "</script>",
                "https://example.org",
            )[0],
            [],
        )


class LinkSafetyTests(TestCase):
    setUpTestData = classmethod(AppTests.setUpTestData.__func__)

    def test_javascript_registration_link_rejected(self):
        item = Candidate("AI Day", timezone.localdate(), "javascript:alert(1)")
        with self.assertRaises(ValueError):
            ingest(item, self.source, True)

    def test_rescheduled_event_updates_pending_reminders(self):
        item = Candidate(
            "AI Day",
            timezone.localdate() + timedelta(days=2),
            "https://example.org/single-event",
            starts_at=timezone.now() + timedelta(days=2),
        )
        e, _ = ingest(item, self.source, True)
        r = Reminder.objects.create(
            user=self.user,
            event=e,
            hours_before=24,
            due_at=item.starts_at - timedelta(hours=24),
        )
        item.start_date += timedelta(days=1)
        item.starts_at += timedelta(days=1)
        updated, _ = ingest(item, self.source, True)
        r.refresh_from_db()
        self.assertEqual(updated.pk, e.pk)
        self.assertEqual(r.due_at, item.starts_at - timedelta(hours=24))


class EvidenceIntegrityTests(TestCase):
    setUpTestData = classmethod(AppTests.setUpTestData.__func__)

    def test_legacy_import_never_downgrades_live_evidence(self):
        item = Candidate(
            "Live Python Event", timezone.localdate(), "https://example.org/event"
        )
        event, _ = ingest(item, self.source, True)
        ingest(item, self.source, False)
        self.assertTrue(Evidence.objects.get(event=event).live)


class ExpandedAgendaTests(TestCase):
    setUpTestData = classmethod(AppTests.setUpTestData.__func__)

    def test_same_title_in_two_cities_keeps_both_editions(self):
        day = timezone.localdate() + timedelta(days=150)
        for city in ("Lima", "Arequipa"):
            ingest(
                Candidate("Campus AI Hackathon", day, self.source.url, city=city),
                self.source,
                True,
            )
        self.assertEqual(Event.objects.upcoming().count(), 2)
        self.assertEqual(
            set(Event.objects.values_list("city", flat=True)), {"Lima", "Arequipa"}
        )

    def test_price_type_currency_and_future_filter_work_together(self):
        day = timezone.localdate() + timedelta(days=500)
        e, _ = ingest(
            Candidate(
                "Curso Python",
                day,
                "https://example.org/paid",
                city="Cuzco",
                mode="online",
                price="paid",
                price_amount="1299.50",
                price_currency="PEN",
                format="Curso de pago",
            ),
            self.source,
            True,
        )
        self.assertEqual(e.price_label, "S/ 1,299.50")
        self.assertEqual(e.city, "Cusco")
        response = self.client.get(
            "/", {"city": "Cuzco", "kind": "course", "price": "paid", "currency": "PEN"}
        )
        self.assertContains(response, e.title)
        self.assertNotContains(self.client.get("/", {"period": "month"}), e.title)
        self.assertNotContains(self.client.get("/", {"kind": "hackathon"}), e.title)

    def test_all_requested_cities_are_available_even_without_events(self):
        from events.locations import CITIES

        response = self.client.get("/")
        for city in CITIES:
            self.assertContains(response, f'value="{city}"')
        self.assertEqual(self.client.get("/comunidades/").status_code, 404)
        self.assertNotIn("Callao", CITIES)

    def test_hardware_networking_it_and_social_networks_are_distinct(self):
        from events.topics import classify

        self.assertIn("Hardware", classify("Robótica con Arduino y ESP32"))
        self.assertIn("Networking", classify("Redes empresariales, Cisco CCNA"))
        self.assertIn("IT", classify("ITIL y soporte técnico"))
        self.assertNotIn(
            "Networking", classify("Marketing digital en redes sociales y TikTok")
        )

    def test_old_research_cannot_overwrite_recent_verified_facts(self):
        now = timezone.now()
        item = Candidate(
            "Live AI Course",
            timezone.localdate(),
            "https://example.org/course",
            price="paid",
            price_amount="800",
            price_currency="PEN",
        )
        e, _ = ingest(item, self.source, True, checked_at=now)
        item.price_amount = "500"
        ingest(item, self.source, True, checked_at=now - timedelta(days=5))
        e.refresh_from_db()
        self.assertEqual(e.price_amount, 800)
        self.assertEqual(e.verified_at, now)
        self.assertEqual(Evidence.objects.get(event=e).checked_at, now)

    def test_bad_prices_never_become_displayed_amounts(self):
        for i, price in enumerate(("-1", "NaN", "Infinity", "not a price")):
            e, _ = ingest(
                Candidate(
                    "Course " + str(i),
                    timezone.localdate(),
                    "https://example.org/" + str(i),
                    price="paid",
                    price_amount=price,
                    price_currency="PEN",
                ),
                self.source,
                True,
            )
            self.assertIsNone(e.price_amount)
            self.assertEqual(e.price_label, "De pago")

    def test_crawler_imports_distant_future_announcement(self):
        from types import SimpleNamespace
        from events.services.crawler import crawl_source

        day = timezone.localdate() + timedelta(days=700)
        doc = {
            "@type": "Event",
            "name": "Future Hardware Congress",
            "startDate": day.isoformat(),
        }
        response = SimpleNamespace(
            url=self.source.url,
            text='<script type="application/ld+json">' + json.dumps(doc) + "</script>",
            headers={},
        )
        with patch("events.services.crawler.PublicFetcher") as fetcher:
            fetcher.return_value.get.return_value = response
            result = crawl_source(self.source.pk, max_pages=1)
        self.assertEqual(result["found"], 1)
        self.assertEqual(Event.objects.upcoming().get().start_date, day)

    def test_curated_date_and_price_changes_need_review(self):
        from events.services.research import matching_curated_candidates
        from bs4 import BeautifulSoup

        row = {
            "source_url": self.source.url,
            "candidate": {
                "title": "Curso AI",
                "start_date": "2027-04-14",
                "url": self.source.url,
                "price": "paid",
                "price_amount": "900",
                "price_currency": "PEN",
            },
            "date_signals": ["14 de abril de 2027"],
            "title_signals": ["Curso AI"],
        }
        with patch(
            "events.services.research.research_registry", return_value={"events": [row]}
        ):
            good = BeautifulSoup(
                "Curso AI · 14 de abril de 2027 · S/ 900", "html.parser"
            )
            changed = BeautifulSoup(
                "Curso AI · 14 de abril de 2027 · S/ 950", "html.parser"
            )
            old = BeautifulSoup(
                "Curso AI · 14 de abril de 2026 · S/ 900", "html.parser"
            )
            self.assertEqual(
                len(list(matching_curated_candidates(good, self.source.url))), 1
            )
            self.assertEqual(
                list(matching_curated_candidates(changed, self.source.url)), []
            )
            self.assertEqual(
                list(matching_curated_candidates(old, self.source.url)), []
            )

    def test_research_parser_requires_year_and_timezone(self):
        from events.services.research import candidate_from_dict

        for value in ("12 de octubre", "2026-99-99"):
            with self.assertRaises(ValueError):
                candidate_from_dict(
                    {"title": "AI", "start_date": value, "url": self.source.url}
                )
        with self.assertRaises(ValueError):
            candidate_from_dict(
                {
                    "title": "AI",
                    "start_date": "2027-04-14",
                    "url": self.source.url,
                    "starts_at": "2027-04-14T19:00:00",
                }
            )

    def test_paid_jsonld_preserves_amount_and_currency(self):
        doc = {
            "@type": "EducationEvent",
            "name": "Hardware Course",
            "startDate": "2027-04-14",
            "offers": {"price": "250.00", "priceCurrency": "PEN"},
        }
        items, _ = extract(
            '<script type="application/ld+json">' + json.dumps(doc) + "</script>",
            self.source.url,
        )
        e, _ = ingest(items[0], self.source, True)
        self.assertEqual(e.price_label, "S/ 250.00")

    def test_pending_announcements_have_no_invented_calendar_card(self):
        registry = {
            "events": [],
            "sources": [],
            "pending": [
                {
                    "title": "Curso sin año",
                    "city": "Iquitos",
                    "source_url": self.source.url,
                    "reason": "La publicación no indica año.",
                }
            ],
            "researched_at": "2026-10-11",
        }
        with patch("events.services.research.research_registry", return_value=registry):
            response = self.client.get("/comunidades/", {"city": "Iquitos"})
            self.assertEqual(response.status_code, 404)
            from tempfile import TemporaryDirectory
            from pathlib import Path
            from events.services.private_directory import export_private_directory

            with TemporaryDirectory() as directory, override_settings(PRIVATE_DIRECTORY_PATH=Path(directory) / "private"):
                exported = export_private_directory()
                private_html = Path(exported["html"]).read_text()
                self.assertIn("Curso sin año", private_html)
                self.assertIn("Convocatorias por confirmar", private_html)
            self.assertEqual(Event.objects.count(), 0)


class ResearchRestoreTests(TestCase):
    setUpTestData = classmethod(AppTests.setUpTestData.__func__)

    def test_duplicate_redirect_preserves_saved_record(self):
        from django.core.management import call_command

        day = timezone.localdate() + timedelta(days=2)
        old, _ = ingest(
            Candidate("Same AI meetup", day, "https://example.org/event", city="Lima"),
            self.source,
            True,
        )
        saved = SavedEvent.objects.create(user=self.user, event=old)
        new, _ = ingest(
            Candidate(
                "Same AI meetup", day, "https://example.org/event", city="Trujillo"
            ),
            self.source,
            True,
        )
        call_command("reconcile_events", verbosity=0)
        old.refresh_from_db()
        self.assertEqual(old.superseded_by_id, new.pk)
        self.assertTrue(
            SavedEvent.objects.filter(pk=saved.pk, user=self.user, event=old).exists()
        )
        self.assertEqual(
            self.client.get(old.get_absolute_url()).url, new.get_absolute_url()
        )
        self.assertEqual(Event.objects.upcoming().count(), 1)

    @patch("django.utils.timezone.localdate", return_value=date(2026, 10, 11))
    def test_bootstrap_restores_real_data_without_network(self, mocked_today):
        from django.core.management import call_command
        from events.services.research import research_registry
        from events.topics import TOPICS
        from io import StringIO

        out = StringIO()
        expected_topics = {name for name, _ in TOPICS}
        for cmd in (
            "import_directory",
            "add_national_sources",
            "import_research",
            "import_snapshot",
            "reconcile_events",
        ):
            call_command(cmd, stdout=out)
        self.assertEqual(
            set(Topic.objects.values_list("name", flat=True)), expected_topics
        )
        self.assertEqual(Community.objects.exclude(legacy_id="").count(), 150)
        self.assertGreaterEqual(Source.objects.count(), 202)
        future = Event.objects.upcoming()
        self.assertTrue(future.filter(start_date__year=2027).exists())
        self.assertTrue(
            future.filter(price_currency="PEN", price_amount__gt=0).exists()
        )
        self.assertFalse(
            future.filter(registration_url__contains="/dashboard/").exists()
        )
        for cmd in (
            "import_directory",
            "import_research",
            "import_snapshot",
            "reconcile_events",
        ):
            call_command(cmd, stdout=out)
        self.assertEqual(
            set(Topic.objects.values_list("name", flat=True)), expected_topics
        )
        self.assertEqual(Community.objects.exclude(legacy_id="").count(), 150)
        for city in (
            "Lima",
            "Arequipa",
            "Cusco",
            "Huancayo",
            "Ica",
            "Tacna",
            "Piura",
            "Chimbote",
            "Trujillo",
        ):
            self.assertTrue(Event.objects.upcoming().filter(city=city).exists(), city)

    def test_bevy_conflicting_explicit_dates_are_tentative(self):
        data = {
            "props": {
                "pageProps": {
                    "chapterData": {"city": "Tacna"},
                    "prerenderData": {
                        "upcomingEvents": {
                            "results": [
                                {
                                    "title": "DevFest Tacna",
                                    "start_date": "2026-11-20T13:30:00Z",
                                    "url": "https://example.org/devfest",
                                    "description": "Fecha: Sábado 21 de noviembre del 2026",
                                }
                            ]
                        }
                    },
                }
            }
        }
        items, _ = extract(
            '<script id="__NEXT_DATA__">' + json.dumps(data) + "</script>",
            "https://gdg.community.dev/gdg-tacna/",
            "bevy",
        )
        self.assertTrue(items)
        for item in items:
            self.assertEqual(item.status, "tentative")
            self.assertIn("2026-11-21", item.notes)
