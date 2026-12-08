from django.db import migrations, models
from django.utils import timezone


class Migration(migrations.Migration):
    dependencies = [
        ("livraisons", "0010_livraison_latitude_arrivee_livraison_latitude_depart_and_more"),
    ]

    operations = [
        # Laisser vide la date des profils existants. L’administration peut la renseigner.
        migrations.AddField(
            model_name="livreur",
            name="date_entree",
            field=models.DateField("Date d’entrée", null=True, blank=True),
        ),
        migrations.AlterField(
            model_name="livreur",
            name="date_entree",
            field=models.DateField("Date d’entrée", default=timezone.localdate, null=True, blank=True),
        ),
    ]
