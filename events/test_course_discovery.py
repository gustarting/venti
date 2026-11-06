import json
from datetime import date
from html import escape
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings

from events.models import Community, Event, SearchQuery, Source
from events.services.discovery import is_event_detail, links_from_html, remember_link
from events.services.extractors import extract
from events.services.ingestion import ingest
from events.services.leads import claim_lead
from events.services.search import discover
from events.services.we_educacion import cohort_start
from events.topics import classify

URL = "https://www.we-educacion.com/slides/power-bi-presencial-463"


def course_html():
    prices = [
        {
            "type_buyer": "general",
            "total_contado": 436,
            "total_credito": 485,
            "inicial_credito": 150,
            "currency_id": [162, "PEN [Comercial]"],
        },
        {
            "type_buyer": "student",
            "total_contado": 400,
            "currency_id": [162, "PEN [Comercial]"],
        },
    ]
    groups = []
    for group_id, start, payment in [
        (3348, "07 - Noviembre", "13/11/2026"),
        (3520, "09 - Enero", "15/01/2027"),
    ]:
        groups.append(
            f'<div class="box-option-horario"><input name="horario" data-slide_group_id="{group_id}" data-installments_date="{escape(json.dumps([["Cuota 1", payment]]), quote=True)}">'
            f'<div class="box-horario"><h6>Inicio</h6><h5>{start}</h5></div>'
            '<div class="box-horario"><h6>Duración</h6><h5>6 sesiones</h5></div>'
            '<div class="box-horario"><h6>Sábado</h6><h5>3:00pm - 7:00pm</h5></div></div>'
        )
    return (
        '<main><h4>Power BI | Presencial</h4><div id="container_pricing" data-pricing="'
        + escape(json.dumps(prices), quote=True)
        + '">'
        + "".join(groups)
        + "</div><p>Ubicación: Torre Barlovento, San Isidro</p></main>"
    )


class WECourseTests(TestCase):
    def test_public_cohorts_keep_tentative_years_prices_and_unknown_last_session(self):
        items, _ = extract(course_html(), URL)
        self.assertEqual(
            [item.start_date for item in items], [date(2026, 11, 7), date(2027, 1, 9)]
        )
        for item in items:
            self.assertEqual(item.status, "tentative")
            self.assertEqual(item.price_amount, "436.00")
            self.assertEqual(item.price_currency, "PEN")
            self.assertEqual(item.starts_at.hour, 15)
            self.assertIsNone(item.end_date)
            self.assertIsNone(item.ends_at)
            self.assertIsNone(item.registration_deadline)
            self.assertIn("sin año", item.notes)
            self.assertIn("400", item.notes)
            self.assertIn("485", item.notes)

    def test_year_needs_cohort_context_and_matching_weekday(self):
        self.assertEqual(
            cohort_start("07 - Noviembre", 5, '[["Cuota 1","13/11/2026"]]'),
            (date(2026, 11, 7), True),
        )
        for installments, weekday in [
            ("[]", 5),
            ('[["Cuota 1","13/11/2026"]]', 6),
            ('[["Cuota 1","13/11/2027"]]', 5),
            ('[["Cuota 1","13/01/2027"]]', 5),
        ]:
            self.assertEqual(
                cohort_start("07 - Noviembre", weekday, installments), (None, False)
            )
        self.assertEqual(
            cohort_start("07 - Noviembre 2026", 5, "[]"), (date(2026, 11, 7), False)
        )

    def test_two_cohorts_sharing_a_registration_page_never_merge(self):
        community = Community.objects.create(name="WE Educación", slug="we")
        source = Source.objects.create(name="Power BI", url=URL, community=community)
        items, _ = extract(course_html(), URL)
        for _ in range(2):
            for item in items:
                ingest(item, source, live=True)
        self.assertEqual(Event.objects.count(), 2)

    def test_catalogue_links_are_discoverable_without_becoming_unique_event_urls(self):
        links = list(
            links_from_html(
                '<a href="/slides/power-bi-presencial-463">Ver programa</a>',
                "https://www.we-educacion.com/cursos-presenciales",
            )
        )
        self.assertEqual(links, [(URL, "Ver programa", "event")])
        self.assertFalse(is_event_detail(URL))

    def test_business_software_and_automation_are_technology_topics(self):
        self.assertIn("IT", classify("SAP S/4 HANA Integral"))
        self.assertIn("Workflow Integration", classify("Power Apps y Power Automate"))


@override_settings(SEARXNG_ENGINES=["bing"], SEARXNG_INTERVAL=10)
class HealthyEnginePacingTests(TestCase):
    def test_fresh_search_results_precede_backlog_without_bypassing_cooldowns(self):
        old = remember_link("https://example.edu.pe/eventos/old", "Python Lima", {})
        fresh = remember_link("https://example.edu.pe/eventos/new", "Python Lima", {})
        old.priority, fresh.priority = 190, 100
        old.save(update_fields=["priority"])
        fresh.save(update_fields=["priority"])
        self.assertEqual(claim_lead(preferred_urls=[fresh.url]).pk, fresh.pk)
        # The preferred item is now leased and cooling down. A preference cannot
        # retry it or displace the remaining eligible item.
        self.assertEqual(claim_lead(preferred_urls=[fresh.url]).pk, old.pk)

    @patch("events.services.discovery.seed_queries")
    @patch("events.services.search.time.sleep")
    @patch("events.services.search.requests.Session.get")
    def test_normal_provider_pause_does_not_end_a_batch_early(self, get, sleep, seed):
        for number in range(3):
            SearchQuery.objects.create(query=f"Python Lima {number}", family="software")
        get.return_value.json.return_value = {"results": []}
        report = discover(3)
        self.assertEqual(report["queries"], 3)
        self.assertEqual(report["stopped"], "")
        self.assertEqual(get.call_count, 3)
        self.assertTrue(any(call.args[0] >= 9 for call in sleep.call_args_list))

    @patch("events.services.refresh.refresh_sources")
    @patch("events.management.commands.discover_sources.probe_links", return_value={})
    @patch(
        "events.management.commands.discover_sources.discover",
        return_value={"errors": 0, "engine_errors": {"duckduckgo": "unexpected crash"}},
    )
    def test_old_command_uses_known_sources_when_search_is_limited(
        self, discover_mock, probe, refresh
    ):
        refresh.return_value = {"created": 0}
        call_command(
            "discover_sources", limit=24, crawl=12, stdout=StringIO(), stderr=StringIO()
        )
        self.assertEqual(refresh.call_args.args[:2], (8, 3))
        self.assertEqual(probe.call_args.args[0], 12)

    @patch("events.services.refresh.refresh_sources")
    @patch("events.management.commands.discover_sources.probe_links", return_value={})
    @patch(
        "events.management.commands.discover_sources.discover",
        return_value={"errors": 0, "engine_errors": {}},
    )
    def test_explicit_url_does_not_start_an_unrelated_calendar_scan(
        self, discover_mock, probe, refresh
    ):
        call_command("discover_sources", limit=0, crawl=1, url=[URL], stdout=StringIO())
        refresh.assert_not_called()
