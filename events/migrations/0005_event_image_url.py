import events.services.images
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("events", "0004_event_superseded_by")]
    operations = [
        migrations.AddField(
            model_name="event", name="image_url",
            field=models.URLField(
                "Imagen del evento", blank=True, max_length=1200,
                help_text="URL HTTPS de una imagen publicada para este evento. Déjala vacía si no existe.",
                validators=[events.services.images.validate_image_url],
            ),
        ),
    ]
