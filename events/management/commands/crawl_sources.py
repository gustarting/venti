from concurrent.futures import ThreadPoolExecutor, as_completed

from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.db.models import Q
from django.utils import timezone

from events.models import Source
from events.services.crawler import crawl_source


class Command(BaseCommand):
    help = "Rastrea fuentes públicas registradas, con robots.txt y registros de resultados."

    def add_arguments(self, p):
        p.add_argument("--limit", type=int, default=None)
        p.add_argument("--source", type=int)
        p.add_argument("--workers", type=int, default=3)
        p.add_argument("--pages", type=int, default=4)
        p.add_argument("--force", action="store_true", help="Reintentar incluso fuentes con espera por error.")

    def handle(self, *a, **o):
        sources = Source.objects.filter(enabled=True)
        if not o["force"]:
            sources = sources.filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=timezone.now()))
        if o["source"]:
            sources = sources.filter(pk=o["source"])
        # An explicit limit is useful for diagnostics; normal discovery scans all.
        if o["limit"] is not None:
            sources = sources[: max(o["limit"], 0)]
        ids = list(sources.values_list("id", flat=True))

        def job(pk):
            close_old_connections()
            try:
                return crawl_source(pk, max_pages=min(o["pages"], 12), force=o["force"])
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=min(max(o["workers"], 1), 6)) as pool:
            for f in as_completed([pool.submit(job, pk) for pk in ids]):
                self.stdout.write(str(f.result()))
        from events.services.private_directory import refresh_private_after_commit

        refresh_private_after_commit()
