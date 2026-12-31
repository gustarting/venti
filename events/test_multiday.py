import json
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase

from events.models import Community, Event, Source
from events.services.extractors import Candidate
from events.services.ingestion import ingest
from events.services.leads import rejection_reason


class MultiDayEventsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.community = Community.objects.create(name="Comunidad de robótica", slug="robotica")
        cls.source = Source.objects.create(community=cls.community, name="Congreso", url="https://example.org/events/robotica")
        cls.event = ingest(Candidate(
            title="Congreso de robótica", start_date=date(2026, 11, 5), end_date=date(2026, 11, 7),
            url=cls.source.url, organizer=cls.community.name, city="Lima", mode="onsite",
        ), cls.source, live=True)[0]

    def test_event_remains_visible_through_last_day_inclusive(self):
        for day in [date(2026, 11, 5), date(2026, 11, 6), date(2026, 11, 7)]:
            with self.subTest(day=day):
                self.assertTrue(Event.objects.upcoming(today=day).filter(pk=self.event.pk).exists())
        self.assertFalse(Event.objects.upcoming(today=date(2026, 11, 8)).filter(pk=self.event.pk).exists())

    def test_search_periods_and_grouping_include_ongoing_event_once(self):
        for day in [date(2026, 11, 6), date(2026, 11, 7)]:
            with patch("django.utils.timezone.localdate", return_value=day):
                for period in ["", "today", "week", "month"]:
                    for view in ["day", "week", "month"]:
                        with self.subTest(day=day, period=period, view=view):
                            result = self.client.get("/", {"q": "robotica", "period": period, "view": view})
                            self.assertEqual(result.context["total"], 1)
                            self.assertContains(result, 'class="pill event-date-range"', count=1)
                            self.assertContains(result, "de 05/11 - 07/11")
                            self.assertContains(result, "En curso")
                            expected = day if view == "day" else day - timedelta(days=day.weekday()) if view == "week" else day.replace(day=1)
                            self.assertEqual(result.context["groups"][0]["date"], expected)
        with patch("django.utils.timezone.localdate", return_value=date(2026, 11, 8)):
            self.assertEqual(self.client.get("/", {"q": "robotica", "period": "today"}).context["total"], 0)

    def test_event_crossing_a_month_appears_in_current_month(self):
        Event.objects.filter(pk=self.event.pk).update(start_date=date(2026, 10, 31))
        with patch("django.utils.timezone.localdate", return_value=date(2026, 11, 1)):
            filters = {"view": "month", "period": "today"}
            self.assertEqual(self.client.get("/", filters).context["total"], 0)
            response = self.client.get("/", {**filters, "duration": "ongoing"})
        self.assertEqual(response.context["total"], 1)
        self.assertEqual(response.context["groups"][0]["date"], date(2026, 11, 1))

    def test_duration_uses_inclusive_dates_then_verified_format(self):
        first = self.event.start_date
        with patch("django.utils.timezone.localdate", return_value=first):
            for days, label, is_long in [
                (None, "", False),
                (None, "Curso de varias semanas", True),
                (1, "", False),
                (7, "Curso de varias semanas", False),
                (8, "", True),
            ]:
                with self.subTest(days=days, label=label):
                    Event.objects.filter(pk=self.event.pk).update(
                        end_date=first + timedelta(days=days - 1) if days else None,
                        format=label,
                    )
                    default = self.client.get("/")
                    ongoing = self.client.get("/?duration=ongoing")
                    [item] = self.client.get("/eventos.json").json()["events"]
                    self.assertEqual(default.context["total"], int(not is_long))
                    self.assertEqual(ongoing.context["total"], int(is_long))
                    self.assertEqual(item["long_duration"], is_long)

    def test_ended_single_day_and_unpublished_events_stay_hidden(self):
        Event.objects.filter(pk=self.event.pk).update(end_date=None)
        self.assertTrue(Event.objects.upcoming(today=date(2026, 11, 5)).exists())
        self.assertFalse(Event.objects.upcoming(today=date(2026, 11, 6)).exists())
        Event.objects.filter(pk=self.event.pk).update(end_date=date(2026, 11, 7))
        for status in ["cancelled", "postponed"]:
            Event.objects.filter(pk=self.event.pk).update(status=status)
            self.assertFalse(Event.objects.upcoming(today=date(2026, 11, 6)).exists())
        Event.objects.filter(pk=self.event.pk).update(status="announced", is_published=False)
        self.assertFalse(Event.objects.upcoming(today=date(2026, 11, 6)).exists())

    def test_date_badge_omits_single_day_and_disambiguates_year_boundary(self):
        self.event.end_date = self.event.start_date
        self.assertFalse(self.event.is_multiday)
        self.assertEqual(self.event.date_range_label, "")
        self.event.start_date, self.event.end_date = date(2026, 12, 31), date(2027, 1, 2)
        self.assertEqual(self.event.date_range_label, "de 31/12/2026 - 02/01/2027")

    def test_discovery_accepts_an_ongoing_event(self):
        item = Candidate("Taller de Python", date(2026, 11, 5), self.source.url,
                         end_date=date(2026, 11, 7), organizer=self.community.name, city="Lima")
        with patch("django.utils.timezone.localdate", return_value=date(2026, 11, 6)):
            self.assertEqual(rejection_reason(item, item.url), "")
        with patch("django.utils.timezone.localdate", return_value=date(2026, 11, 8)):
            self.assertEqual(rejection_reason(item, item.url), "Fecha pasada")

    def test_crawler_imports_new_ongoing_event_but_skips_ended_announcement(self):
        from events.services.crawler import crawl_source

        announcements = [
            {
                "@type": "Event", "name": "Congreso de Python en curso",
                "startDate": "2026-11-04", "endDate": "2026-11-07",
                "url": "https://example.org/events/python-ongoing",
            },
            {
                "@type": "Event", "name": "Congreso de Python terminado",
                "startDate": "2026-10-30", "endDate": "2026-11-04",
                "url": "https://example.org/events/python-ended",
            },
        ]
        response = SimpleNamespace(
            url=self.source.url,
            text='<script type="application/ld+json">' + json.dumps(announcements) + "</script>",
            headers={},
        )
        with (
            patch("django.utils.timezone.localdate", return_value=date(2026, 11, 6)),
            patch("events.services.crawler.PublicFetcher") as fetcher,
        ):
            fetcher.return_value.get.return_value = response
            result = crawl_source(self.source.pk, max_pages=1)
        self.assertEqual(result["found"], 1)
        self.assertTrue(Event.objects.filter(title="Congreso de Python en curso").exists())
        self.assertFalse(Event.objects.filter(title="Congreso de Python terminado").exists())

    def test_detail_shows_range_and_calendar_retains_exclusive_end(self):
        self.assertContains(self.client.get(self.event.get_absolute_url()), "de 05/11 - 07/11")
        from django.urls import reverse
        response = self.client.get(reverse("ical", args=[self.event.slug]))
        self.assertContains(response, "DTSTART;VALUE=DATE:20261105")
        self.assertContains(response, "DTEND;VALUE=DATE:20261108")
