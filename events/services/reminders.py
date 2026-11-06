from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.conf import settings
from django.core.mail import send_mail
from events.models import Reminder


def send_due_reminders(limit=100):
    now = timezone.now()
    sent = 0
    # Recover claims after worker failure. A provider idempotency key is advised for SMTP ambiguity.
    Reminder.objects.filter(
        state="sending", claimed_at__lt=now - timedelta(minutes=15)
    ).update(state="pending")
    while sent < limit:
        with transaction.atomic():
            reminder = (
                Reminder.objects.select_for_update(skip_locked=True)
                .filter(state="pending", due_at__lte=now, attempts__lt=5)
                .select_related("user", "event")
                .first()
            )
            if not reminder:
                break
            if (
                reminder.event.status in ["cancelled", "postponed"]
                or reminder.event.start_date < timezone.localdate()
            ):
                reminder.state = "cancelled"
                reminder.save(update_fields=["state"])
                continue
            reminder.state = "sending"
            reminder.claimed_at = now
            reminder.attempts += 1
            reminder.save()
        try:
            event = reminder.event
            text = f"Tu evento guardado: {event.title}\nFecha: {event.start_date} ({event.timezone_name})\nLugar: {event.location or 'Por confirmar'}\nConsulta: {settings.SITE_URL}{event.get_absolute_url()}\nConvocatoria: {event.registration_url}\nGestiona tus recordatorios: {settings.SITE_URL}/guardados/"
            send_mail(
                f"Venti · {event.title}",
                text,
                settings.DEFAULT_FROM_EMAIL,
                [reminder.user.email],
                fail_silently=False,
            )
            Reminder.objects.filter(pk=reminder.pk, state="sending").update(
                state="sent", sent_at=timezone.now(), error=""
            )
            sent += 1
        except Exception as exc:
            Reminder.objects.filter(pk=reminder.pk).update(
                state="pending" if reminder.attempts < 5 else "failed",
                due_at=now + timedelta(minutes=5 * reminder.attempts),
                error=str(exc)[:500],
            )
    return sent
