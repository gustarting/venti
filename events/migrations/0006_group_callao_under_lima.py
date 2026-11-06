from django.db import migrations


def group_callao(apps, schema_editor):
    Event = apps.get_model("events", "Event")
    for event in Event.objects.filter(city__iexact="Callao").iterator():
        event.city = "Lima"
        note = "Ciudad publicada: Callao. Agrupada en Lima para la búsqueda."
        if note not in event.notes:
            event.notes = (event.notes + "\n" if event.notes else "") + note
        # Preserve IDs, fingerprints, saved events, exact venues and evidence.
        event.save(update_fields=["city", "notes"])


class Migration(migrations.Migration):
    dependencies = [("events", "0005_event_image_url")]
    operations = [migrations.RunPython(group_callao, migrations.RunPython.noop)]
