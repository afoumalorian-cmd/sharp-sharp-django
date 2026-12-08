from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("livraisons", "0011_livreur_date_entree")]

    operations = [
        migrations.AddField(
            model_name="livraison", name="prise_en_charge_le",
            field=models.DateTimeField("Prise en charge réelle", null=True, blank=True, editable=False),
        ),
        migrations.AddField(
            model_name="livraison", name="remise_le",
            field=models.DateTimeField("Remise ou fin réelle", null=True, blank=True, editable=False),
        ),
    ]
