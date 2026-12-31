"""Shared presence leases for anonymous and signed-in browsers."""

import re
from datetime import timedelta

from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from events.models import ActiveVisitor

COOKIE_NAME = "venti_visitor"
COOKIE_SALT = "venti.presence"
COOKIE_AGE = 86400
REFRESH_SECONDS = 10
ACTIVE_SECONDS = 30


def visitor_id(request):
    value = request.get_signed_cookie(
        COOKIE_NAME, default="", salt=COOKIE_SALT, max_age=COOKIE_AGE
    )
    return value if re.fullmatch(r"[a-f0-9]{32}", value) else ""


def widget_context(request):
    return {
        "public_accounts_enabled": settings.PUBLIC_ACCOUNTS_ENABLED,
        "show_presence": settings.PRESENCE_ENABLED and not getattr(request, "static_site", False),
        "static_site": getattr(request, "static_site", False),
        "ga4_measurement_id": getattr(request, "ga4_measurement_id", ""),
        "data_checked_at": getattr(request, "data_checked_at", None),
        "presence_refresh_ms": REFRESH_SECONDS * 1000,
        "presence_csrf_cookie_name": settings.CSRF_COOKIE_NAME,
    }


@never_cache
@require_http_methods(["GET", "POST"])
def presence(request):
    now = timezone.now()
    cutoff = now - timedelta(seconds=ACTIVE_SECONDS)
    if request.method == "POST":
        identity = visitor_id(request)
        if not identity:
            return JsonResponse(
                {"error": "Recarga la página para activar el recuento."}, status=400
            )
        key = salted_hmac(COOKIE_SALT, identity, algorithm="sha256").hexdigest()
        ActiveVisitor.objects.update_or_create(key=key, defaults={"last_seen": now})
        # Keep only presence. No historical traffic, account, IP or path is saved.
        ActiveVisitor.objects.filter(last_seen__lt=cutoff).delete()
    return JsonResponse(
        {
            "active": ActiveVisitor.objects.filter(last_seen__gte=cutoff).count(),
            "refresh_seconds": REFRESH_SECONDS,
            "active_seconds": ACTIVE_SECONDS,
        }
    )
