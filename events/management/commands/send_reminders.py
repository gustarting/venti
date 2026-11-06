from django.core.management.base import BaseCommand
from events.services.reminders import send_due_reminders


class Command(BaseCommand):
    help = "Entrega recordatorios pendientes mediante el backend de correo configurado."

    def handle(self, *a, **o):
        self.stdout.write(f"Enviados: {send_due_reminders()}")
