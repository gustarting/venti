from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from events.models import ActiveVisitor
from events.services.presence import ACTIVE_SECONDS, COOKIE_NAME


@override_settings(PRESENCE_ENABLED=True, PUBLIC_ACCOUNTS_ENABLED=True)
class ActiveVisitorTests(TestCase):
    def visitor(self, path="/"):
        client = Client()
        response = client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertIn(COOKIE_NAME, client.cookies)
        return client

    def heartbeat(self, client):
        response = client.post(
            reverse("presence"), data="{}", content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        return response.json()["active"]

    def test_anonymous_browsers_on_different_routes_share_the_global_total(self):
        first = self.visitor("/")
        second = self.visitor("/?q=Python")
        self.assertEqual(self.heartbeat(first), 1)
        self.assertEqual(self.heartbeat(second), 2)
        self.assertEqual(self.heartbeat(first), 2)
        self.assertEqual(ActiveVisitor.objects.count(), 2)

    def test_same_browser_tabs_and_navigation_only_count_once(self):
        first_tab = self.visitor()
        cookie = first_tab.cookies[COOKIE_NAME].value
        self.heartbeat(first_tab)
        first_tab.get(reverse("login"))
        second_tab = Client()
        second_tab.cookies = first_tab.cookies.copy()
        second_tab.get("/?q=Python")
        self.assertEqual(self.heartbeat(second_tab), 1)
        self.assertEqual(second_tab.cookies[COOKIE_NAME].value, cookie)
        self.assertEqual(self.heartbeat(first_tab), 1)

    def test_only_recent_presence_counts_and_expired_records_are_cleaned(self):
        now = timezone.now()
        ActiveVisitor.objects.create(
            key="old", last_seen=now - timedelta(seconds=ACTIVE_SECONDS + 1)
        )
        ActiveVisitor.objects.create(
            key="recent", last_seen=now - timedelta(seconds=ACTIVE_SECONDS - 1)
        )
        with patch("events.services.presence.timezone.now", return_value=now):
            response = self.client.get(reverse("presence"))
            self.assertEqual(response.json()["active"], 1)
            # A read never renews anyone's lease.
            self.assertEqual(ActiveVisitor.objects.count(), 2)
            self.assertEqual(self.heartbeat(self.visitor()), 2)
        self.assertFalse(ActiveVisitor.objects.filter(key="old").exists())

    def test_a_browser_reading_the_same_page_keeps_its_lease_alive(self):
        visitor = self.visitor()
        self.heartbeat(visitor)
        later = timezone.now() + timedelta(seconds=ACTIVE_SECONDS + 5)
        with patch("events.services.presence.timezone.now", return_value=later):
            self.assertEqual(self.client.get(reverse("presence")).json()["active"], 0)
            self.assertEqual(self.heartbeat(visitor), 1)
        self.assertEqual(ActiveVisitor.objects.count(), 1)

    def test_missing_or_tampered_identity_cannot_inflate_the_count(self):
        endpoint = reverse("presence")
        self.assertEqual(self.client.post(endpoint).status_code, 400)
        self.client.cookies[COOKIE_NAME] = "forged-token"
        self.assertEqual(self.client.post(endpoint).status_code, 400)
        self.assertFalse(ActiveVisitor.objects.exists())
        # Visiting an HTML page replaces the invalid cookie.
        self.client.get(reverse("login"))
        self.assertEqual(self.heartbeat(self.client), 1)

    def test_cookie_is_httponly_shared_by_routes_and_no_session_is_required(self):
        response = self.client.get(reverse("login"))
        cookie = response.cookies[COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(cookie["path"], "/")
        self.assertNotIn("sessionid", response.cookies)
        self.assertIn("Cookie", response["Vary"])
        self.assertNotIn(COOKIE_NAME, self.client.get(reverse("presence")).cookies)

    def test_heartbeat_requires_csrf_and_get_is_read_only(self):
        visitor = Client(enforce_csrf_checks=True)
        visitor.get(reverse("login"))
        endpoint = reverse("presence")
        self.assertEqual(visitor.post(endpoint).status_code, 403)
        self.assertEqual(visitor.get(endpoint).json()["active"], 0)
        response = visitor.post(
            endpoint,
            data="{}",
            content_type="application/json",
            HTTP_X_CSRFTOKEN=visitor.cookies["csrftoken"].value,
        )
        self.assertEqual(response.json()["active"], 1)
        self.assertEqual(
            visitor.delete(
                endpoint, HTTP_X_CSRFTOKEN=visitor.cookies["csrftoken"].value
            ).status_code,
            405,
        )

    def test_widget_is_present_on_public_account_and_admin_pages(self):
        for path in [
            "/",
            "/?q=Python",
            reverse("login"),
            reverse("signup"),
            reverse("admin:login"),
        ]:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(response, "data-active-visitors", count=1)
                self.assertContains(response, "presence.js")
                self.assertContains(response, "presence.css")
                self.assertContains(response, "#eye")

    def test_signing_in_does_not_duplicate_the_browser(self):
        visitor = self.visitor()
        self.heartbeat(visitor)
        user = get_user_model().objects.create_user(username="presence-test")
        visitor.force_login(user)
        visitor.get("/?q=Python")
        self.assertEqual(self.heartbeat(visitor), 1)
        self.assertEqual(ActiveVisitor.objects.count(), 1)
