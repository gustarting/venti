import importlib
import json
from datetime import timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.apps import apps
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, RequestFactory
from django.utils import timezone

from events.locations import CITIES, normalize_city
from events.models import Community, Event, Evidence, Source, Topic
from events.services.extractors import Candidate, extract
from events.services.ingestion import ingest
from events.templatetags.event_tags import query_remove


class MetropolitanAgendaTests(TestCase):
    def setUp(self):
        community = Community.objects.create(name="Comunidad", slug="comunidad")
        self.source = Source.objects.create(name="Fuente", community=community, url="https://example.org")
        self.day = timezone.localdate() + timedelta(days=2)
        self.events = []
        for n, (city, mode) in enumerate([("Lima", "onsite"), ("Callao", "hybrid"), ("Lima", "online"), ("", "online"), ("Arequipa", "onsite")]):
            self.events.append(ingest(Candidate(f"Python {n}", self.day, f"https://example.org/{n}", city=city, mode=mode), self.source)[0])

    def test_default_lima_all_modalities_and_national_online(self):
        response = self.client.get("/")
        self.assertEqual(response.context["selected_city"], "Lima")
        self.assertEqual(response.context["total"], 4)
        self.assertEqual(response.context["upcoming_total"], 4)
        self.assertEqual({e.mode for e in response.context["events"]}, {"onsite", "online", "hybrid"})
        self.assertFalse(response.context["has_filters"])
        self.assertIsNotNone(response.context["featured_event"])
        self.assertNotContains(response, '<option value="Callao"')

    def test_explicit_nationwide_city_and_mode(self):
        self.assertEqual(self.client.get("/", {"city": ""}).context["total"], 5)
        self.assertEqual(self.client.get("/", {"city": "Lima", "mode": "onsite"}).context["total"], 1)
        self.assertEqual(self.client.get("/", {"city": "Callao"}).context["selected_city"], "Lima")
        request = RequestFactory().get("/", {"city": "Lima"})
        self.assertEqual(query_remove({"request": request}, "city", "Lima"), "?city=")

    def test_callao_is_searchable_without_changing_venue(self):
        response = self.client.get("/", {"q": "Callao"})
        self.assertEqual(response.context["total"], 1)
        self.assertEqual(response.context["events"][0].pk, self.events[1].pk)
        self.assertEqual(self.events[1].city, "Lima")
        self.assertNotIn("Callao", CITIES)
        self.assertEqual(normalize_city("Ventanilla"), "Lima")

    def test_search_returns_one_card_when_event_has_multiple_topics(self):
        event = self.events[0]
        event.topics.add(
            Topic.objects.create(name="Data Science", slug="data-science"),
            Topic.objects.create(name="Artificial Intelligence", slug="artificial-intelligence"),
        )
        response = self.client.get("/", {"q": "Python 0"})
        self.assertEqual(response.context["total"], 1)
        self.assertEqual([e.pk for e in response.context["events"]], [event.pk])
        self.assertEqual(self.client.get("/", {"q": "Data Science"}).context["total"], 1)

    def test_migration_keeps_existing_identity_fields(self):
        event = self.events[1]
        Event.objects.filter(pk=event.pk).update(city="Callao", location="Auditorio UNAC", notes="Dato editorial")
        migration = importlib.import_module("events.migrations.0006_group_callao_under_lima")
        migration.group_callao(apps, None)
        event.refresh_from_db()
        self.assertEqual(event.city, "Lima")
        self.assertEqual(event.location, "Auditorio UNAC")
        self.assertTrue(event.notes.startswith("Dato editorial"))
        self.assertEqual(event.fingerprint, self.events[1].fingerprint)
        original = event.notes
        migration.group_callao(apps, None)
        event.refresh_from_db()
        self.assertEqual(event.notes, original)

    def test_import_adds_evidence_preserves_edited_fields_and_is_idempotent(self):
        existing = self.events[0]
        existing.description = "Descripción editada por el propietario"
        existing.price, existing.price_amount, existing.price_currency = "paid", 79, "PEN"
        existing.save()
        checked = timezone.now().isoformat()
        data = {"sources": [{"url": "https://catalog.example.org/", "name": "Catálogo", "checked_at": checked}], "events": [
            {"source_url": "https://catalog.example.org/", "checked_at": checked, "candidate": Candidate(existing.title, self.day, existing.registration_url, price="free").payload()},
            {"source_url": "https://catalog.example.org/", "checked_at": checked, "evidence_url": "https://catalog.example.org/nuevo", "summary": "Encuentro de programación.", "candidate": Candidate("Nuevo Python", self.day, "https://organizer.example.org/nuevo", city="Callao").payload()},
        ]}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "data.json"
            path.write_text(json.dumps(data))
            for _ in range(2):
                call_command("import_discovery", path=str(path), stdout=StringIO())
        existing.refresh_from_db()
        self.assertEqual(existing.description, "Descripción editada por el propietario")
        self.assertEqual(existing.price_amount, 79)
        self.assertEqual(Event.objects.count(), 6)
        new = Event.objects.get(title="Nuevo Python")
        self.assertEqual(new.city, "Lima")
        self.assertEqual(new.evidence.count(), 1)
        self.assertEqual(new.evidence.get().url, "https://catalog.example.org/nuevo")
        self.assertEqual(new.registration_url, "https://organizer.example.org/nuevo")

    def test_directory_refresh_preserves_primary_details(self):
        event = self.events[0]
        item = Candidate(event.title, event.start_date, event.registration_url, city="Lima", mode="online", price="free")
        ingest(item, self.source, live=True, preserve_existing=True, evidence_url=self.source.url)
        event.refresh_from_db()
        self.assertEqual(event.mode, "onsite")
        self.assertEqual(event.price, "unknown")
        self.assertIsNone(event.verified_at)
        self.assertTrue(event.evidence.get(url=self.source.url).live)

    def test_import_disambiguates_same_title_date_and_link_by_reviewed_city(self):
        existing = self.events[0]
        other, _ = ingest(Candidate(existing.title, self.day, existing.registration_url, city="Arequipa"), self.source)
        checked = timezone.now().isoformat()
        evidence_url = 'https://catalog.example.org/event'
        data = {
            'sources': [{'url': evidence_url, 'name': 'Fuente revisada', 'checked_at': checked}],
            'events': [{'source_url': evidence_url, 'checked_at': checked, 'candidate': Candidate(existing.title, self.day, existing.registration_url, city='Lima').payload()}],
        }
        with TemporaryDirectory() as directory:
            path = Path(directory)/'review.json'
            path.write_text(json.dumps(data))
            for _ in range(2):
                call_command('import_discovery', path=str(path), stdout=StringIO())
        self.assertEqual(Event.objects.count(), 6)
        self.assertTrue(existing.evidence.filter(url=evidence_url).exists())
        self.assertFalse(other.evidence.filter(url=evidence_url).exists())
        self.assertTrue(Event.objects.filter(pk=other.pk, city='Arequipa').exists())

    def test_explicit_review_corrects_date_without_changing_identity(self):
        event = self.events[0]
        original_id, original_slug = event.pk, event.slug
        corrected = self.day + timedelta(days=1)
        item = Candidate(event.title, corrected, 'https://example.org/corrected', city='Lima', registration='waitlist')
        checked = timezone.now().isoformat()
        data = {'sources':[{'url':self.source.url,'name':'Fuente','checked_at':checked}], 'events':[{
            'source_url':self.source.url,'checked_at':checked,'candidate':item.payload(),
            'match':{'title':event.title,'start_date':self.day.isoformat()},
            'summary':'Resumen de la convocatoria revisada.',
        }]}
        with TemporaryDirectory() as directory:
            path=Path(directory)/'review.json';path.write_text(json.dumps(data))
            for _ in range(2):
                call_command('import_discovery',path=str(path),refresh_existing=True,stdout=StringIO())
        event.refresh_from_db()
        self.assertEqual(Event.objects.count(),5)
        self.assertEqual(event.pk,original_id)
        self.assertEqual(event.slug,original_slug)
        self.assertEqual(event.start_date,corrected)
        self.assertEqual(event.registration,'waitlist')
        self.assertEqual(event.registration_label,'Lista de espera')
        self.assertEqual(event.description,'Resumen de la convocatoria revisada.')


class PublicCalendarTests(SimpleTestCase):
    def test_luma_waitlist_and_public_hosts_override_sold_out_schema(self):
        node={'@type':'Event','name':'Python Lima','startDate':'2026-11-05T18:00:00-05:00','offers':{'availability':'https://schema.org/SoldOut'}}
        data={'props':{'pageProps':{'initialData':{'data':{
            'event':{'name':'Python Lima'},'registration_availability':'waitlist','waitlist_active':True,
            'hosts':[{'name':'Comunidad Python'}], 'ticket_info':{'require_approval':True},
            'featured_guests':[{'name':'No recopilar asistentes'}],
        }}}}}
        html='<script type="application/ld+json">'+json.dumps(node)+'</script><script id="__NEXT_DATA__" type="application/json">'+json.dumps(data)+'</script>'
        items,_=extract(html,'https://luma.com/python')
        self.assertEqual(items[0].registration,'waitlist')
        self.assertEqual(items[0].organizer,'Comunidad Python')
        self.assertIn('aprobación',items[0].requirements)
        self.assertNotIn('No recopilar',str(items[0].payload()))

    def test_festival_offer_range_and_explicit_online_mode(self):
        node = {"@type": "Festival", "name": "Feria tecnológica", "startDate": "2026-12-05T10:00:00-05:00", "eventAttendanceMode": "https://schema.org/OnlineEventAttendanceMode", "location": {"@type": "Place", "address": {"addressLocality": "Lima"}}, "offers": [{"@type": "AggregateOffer", "lowPrice": "10.0", "highPrice": "53.64", "priceCurrency": "USD"}]}
        html = '<script type="application/ld+json">' + json.dumps(node) + '</script>'
        items, _ = extract(html, "https://example.org/feria")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].mode, "online")
        self.assertEqual(items[0].price, "paid")
        self.assertEqual(items[0].price_amount, "10.0")
        self.assertIn("desde", items[0].price_note)

    def test_peruanos_requires_explicit_date_and_keeps_unknown_price(self):
        rows = [{"title": "Python Lima", "date": "2026-11-20", "time": "18:00", "city": "Lima", "type": "Virtual", "registration_url": "https://example.org/python"}, {"title": "Sin fecha", "date": "noviembre", "registration_url": "https://example.org/unknown"}]
        items, _ = extract(json.dumps(rows), "https://www.peruanos.dev/api/events", "peruanos")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].mode, "online")
        self.assertEqual(items[0].price, "unknown")
        self.assertEqual(items[0].starts_at.utcoffset(), timedelta(hours=-5))

    def test_events_en_lima_converts_utc_day_and_ignores_unrelated_events(self):
        rows = [{"title": "Taller IA", "start_at": "2026-10-30T00:00:00+00:00", "source_url": "https://example.org/ia", "city": "Lima", "format": "virtual", "category": "AI", "price_type": "gratis", "price_amount": 0, "currency": "PEN"}, {"title": "Maratón", "category": "Deportes", "start_at": "2026-10-30", "source_url": "https://example.org/run"}]
        flight = '0:' + json.dumps({"initialEvents": rows})
        html = '<script>self.__next_f.push(' + json.dumps([1, flight]) + ')</script>'
        items, _ = extract(html, "https://www.eventosenlima.online/", "eventosenlima")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].start_date.isoformat(), "2026-10-29")
        self.assertEqual(items[0].mode, "online")
        self.assertEqual(items[0].price, "free")
