from django.conf import settings
from django.db import models


class ProfilClient(models.Model):
    compte = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profil_client",
        verbose_name="compte",
    )
    telephone = models.CharField("téléphone", max_length=13, blank=True)
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True, editable=False)
    cree_le = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "profil client"
        verbose_name_plural = "profils clients"

    def __str__(self):
        return self.compte.get_username()