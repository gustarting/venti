from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from events.models import Source
from events.services.crawler import crawl_source


@shared_task
def crawl_one(source_id):
    return crawl_source(source_id)


@shared_task
def dispatch_crawls():
    due = Source.objects.filter(enabled=True).filter(
        Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=timezone.now())
    ).filter(
        Q(last_attempt__isnull=True)
        | Q(last_attempt__lt=timezone.now() - timedelta(hours=48))
    )
    for source_id in due.values_list("id", flat=True):
        crawl_one.delay(source_id)
    return due.count()


@shared_task
def discover_links():
    from events.services.discovery import discover, probe_links
    from events.services.ospina import scan

    result = discover(limit=8)
    result["ospina"] = scan(apply=True)
    result["validation"] = probe_links(limit=12, pages=2)
    return result


@shared_task
def deliver_reminders():
    if not settings.PUBLIC_ACCOUNTS_ENABLED:
        return 0
    from events.services.reminders import send_due_reminders

    return send_due_reminders()
