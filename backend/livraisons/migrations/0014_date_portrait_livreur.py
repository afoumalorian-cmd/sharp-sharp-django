from django.db import migrations, models
from django.utils import timezone


def dater_les_photos_existantes(apps, schema_editor):
    livreurs = apps.get_model("livraisons", "Livreur").objects.using(schema_editor.connection.alias)
    livreurs.exclude(photo="").update(photo_modifiee_le=timezone.now())


class Migration(migrations.Migration):
    dependencies = [("livraisons", "0013_details_et_evaluations")]

    operations = [
        migrations.AddField(
            model_name="livreur", name="photo_modifiee_le",
            field=models.DateTimeField("Dernier changement de photo", null=True, blank=True, editable=False),
        ),
        migrations.RunPython(dater_les_photos_existantes, migrations.RunPython.noop),
    ]
