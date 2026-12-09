from datetime import timedelta
from io import BytesIO
from uuid import uuid4

from django import forms
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.utils import timezone
from PIL import Image, ImageOps

from .models import Livreur


DELAI_PORTRAIT = timedelta(days=30)


class FichierPortrait(forms.FileField):
    def __init__(self, **kwargs):
        super().__init__(label="Photo de profil", widget=forms.FileInput(attrs={
            "accept": "image/jpeg,image/png,image/webp",
        }), **kwargs)

    def clean(self, data, initial=None):
        photo = super().clean(data, initial)
        return normaliser_portrait(photo) if data else photo


def normaliser_portrait(photo):
    if photo.size > 5 * 1024 * 1024:
        raise forms.ValidationError("La photo doit peser au maximum 5 Mo.")
    try:
        with Image.open(photo, formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 20_000_000:
                raise forms.ValidationError("La résolution de la photo est trop élevée.")
            portrait = ImageOps.exif_transpose(image).convert("RGB")
            portrait.thumbnail((640, 640))
            resultat = BytesIO()
            # Le JPEG final ne conserve pas les métadonnées de la photo source.
            portrait.save(resultat, format="JPEG", quality=86)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise forms.ValidationError("Choisissez une photo JPEG, PNG ou WebP lisible.") from exc
    return ContentFile(resultat.getvalue(), name=f"{uuid4().hex}.jpg")


def prochaine_modification(livreur):
    if livreur.photo and livreur.photo_modifiee_le:
        return livreur.photo_modifiee_le + DELAI_PORTRAIT
    return None


def remplacer_portrait(livreur, photo):
    """Mettre à jour la photo si aucun autre changement n’a déjà utilisé ce créneau."""
    maintenant = timezone.now()
    ancienne = livreur.photo.name
    stockage = livreur.photo.storage
    nom = stockage.save(livreur.photo.field.generate_filename(livreur, photo.name), photo)
    conservee = False
    try:
        conservee = bool(Livreur.objects.filter(pk=livreur.pk, photo=ancienne).filter(
            Q(photo="") | Q(photo_modifiee_le__lte=maintenant - DELAI_PORTRAIT),
        ).update(photo=nom, photo_modifiee_le=maintenant))
    finally:
        if not conservee:
            stockage.delete(nom)
    if conservee and ancienne:
        transaction.on_commit(lambda: stockage.delete(ancienne))
    return conservee


def reponse_portrait(livreur):
    if not livreur or not livreur.photo:
        raise Http404
    try:
        return FileResponse(livreur.photo.open("rb"), content_type="image/jpeg")
    except FileNotFoundError as exc:
        raise Http404 from exc
