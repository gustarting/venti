import json

from django.core.management.base import BaseCommand, CommandError

from events.services.static_site import build_static_site


class Command(BaseCommand):
    help = "Prepara dist y dist.zip con la web pública para Cloudflare Pages, sin datos privados."

    def add_arguments(self, parser):
        parser.add_argument("--output")
        parser.add_argument(
            "--site-url", help="URL HTTPS definitiva del proyecto Pages."
        )
        parser.add_argument(
            "--ga4-id",
            help="ID público G-…; se conserva para las siguientes publicaciones.",
        )

    def handle(self, **options):
        try:
            report = build_static_site(
                options["output"], options["site_url"], options["ga4_id"]
            )
        except ValueError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
        if not report["google_analytics_configured"]:
            self.stdout.write(
                "Google Analytics está preparado y pendiente de tu ID real G-…; aún no recoge datos."
            )
