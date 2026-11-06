from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.utils.crypto import salted_hmac

from events.models import RateLimitBucket
from events.services.presence import COOKIE_AGE, COOKIE_NAME, COOKIE_SALT, visitor_id


class SuspendedFeaturesMiddleware:
    """The research directory is local-only; public accounts are paused."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info.rstrip("/")
        private_directory = path == "/comunidades" or path.startswith("/comunidades/")
        accounts = (
            path in {"/login", "/logout", "/crear-cuenta"}
            or path == "/admin" or path.startswith("/admin/")
            or path.endswith(("/guardar", "/recordatorio", "/reportar"))
            or path.startswith("/recordatorios/")
        )
        if private_directory or (accounts and not settings.PUBLIC_ACCOUNTS_ENABLED):
            return HttpResponse("Página no disponible.", status=404)
        if path == "/presencia" and not settings.PRESENCE_ENABLED:
            return HttpResponse("Página no disponible.", status=404)
        return self.get_response(request)


class VisitorIdentityMiddleware:
    """Issue one signed browser identity on HTML pages, without creating sessions."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if settings.PRESENCE_ENABLED and response.get("Content-Type", "").startswith("text/html"):
            patch_vary_headers(response, ("Cookie",))
            if not visitor_id(request):
                response.set_signed_cookie(
                    COOKIE_NAME,
                    uuid4().hex,
                    salt=COOKIE_SALT,
                    max_age=COOKIE_AGE,
                    httponly=True,
                    secure=settings.SESSION_COOKIE_SECURE,
                    samesite="Lax",
                    path="/",
                )
        return response


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "POST" and request.path in ["/login/", "/crear-cuenta/"]:
            key = salted_hmac(
                "auth-rate", request.META.get("REMOTE_ADDR", "unknown")
            ).hexdigest()
            with transaction.atomic():
                bucket, _ = RateLimitBucket.objects.get_or_create(
                    key=key,
                    defaults={"expires_at": timezone.now() + timedelta(minutes=15)},
                )
                bucket = RateLimitBucket.objects.select_for_update().get(pk=bucket.pk)
                if bucket.expires_at < timezone.now():
                    bucket.count = 0
                    bucket.expires_at = timezone.now() + timedelta(minutes=15)
                bucket.count += 1
                bucket.save()
                if bucket.count > 20:
                    return HttpResponse(
                        "Demasiados intentos. Intenta de nuevo en 15 minutos.",
                        status=429,
                    )
        response = self.get_response(request)
        if not request.path.startswith("/admin/"):
            response["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: https:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
            )
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.user.is_authenticated:
            response["Cache-Control"] = "private, no-store"
        return response
