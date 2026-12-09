from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from backend.livraisons.models import Livraison, Livreur


class PortraitLivreurTests(TestCase):
    def setUp(self):
        dossier = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(MEDIA_ROOT=dossier))
        self.compte = get_user_model().objects.create_user(username="livreur_photo")
        self.livreur = Livreur.objects.create(nom="Livreur portrait", compte=self.compte)
        self.profil = reverse("profil_livreur")
        self.modifier = reverse("modifier_portrait_livreur")

    @staticmethod
    def photo(couleur="yellow"):
        contenu = BytesIO()
        Image.new("RGB", (4, 4), couleur).save(contenu, format="PNG")
        return SimpleUploadedFile("portrait.png", contenu.getvalue(), content_type="image/png")

    def test_inscription_avec_portrait(self):
        url = reverse("inscription_livreur")
        self.assertContains(self.client.get(url), 'enctype="multipart/form-data"')
        reponse = self.client.post(url, {
            "nom": "Nouveau livreur", "username": "nouveau_portrait", "email": "portrait@example.test",
            "telephone": "061000001", "password1": "Un!Portrait-2026", "password2": "Un!Portrait-2026",
            "photo": self.photo(),
        })
        self.assertRedirects(reponse, reverse("mes_courses"))
        livreur = Livreur.objects.get(compte__username="nouveau_portrait")
        self.assertTrue(livreur.photo.name.endswith(".jpg"))
        self.assertIsNotNone(livreur.photo_modifiee_le)
        self.assertContains(self.client.get(self.profil), "Prochain changement possible")

    def test_ajout_immediat_puis_limite_de_30_jours(self):
        self.client.force_login(self.compte)
        self.assertContains(self.client.get(self.profil), "Ajouter ma photo")
        self.client.post(self.modifier, {"photo": self.photo(), "nom": "Interdit"})
        self.livreur.refresh_from_db()
        premiere = self.livreur.photo.name
        self.assertTrue(premiere.endswith(".jpg"))
        self.assertEqual(self.livreur.nom, "Livreur portrait")
        self.assertContains(self.client.get(self.profil), reverse("portrait_profil_livreur"))
        self.client.post(self.modifier, {"photo": self.photo("blue")})
        self.livreur.refresh_from_db()
        self.assertEqual(self.livreur.photo.name, premiere)

        Livreur.objects.filter(pk=self.livreur.pk).update(photo_modifiee_le=timezone.now() - timedelta(days=30))
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.modifier, {"photo": self.photo("red")})
        self.livreur.refresh_from_db()
        self.assertNotEqual(self.livreur.photo.name, premiere)
        self.assertFalse(self.livreur.photo.storage.exists(premiere))
        self.assertContains(self.client.get(self.profil), "Prochain changement possible")

    def test_fichier_invalide_et_compte_tiers(self):
        autre = get_user_model().objects.create_user(username="tiers_portrait")
        self.client.force_login(autre)
        self.assertEqual(self.client.post(self.modifier, {"photo": self.photo()}).status_code, 403)
        self.assertEqual(self.client.get(reverse("portrait_profil_livreur")).status_code, 403)
        self.client.force_login(self.compte)
        faux = SimpleUploadedFile("faux.jpg", b"ceci n'est pas une photo", content_type="image/jpeg")
        self.assertContains(self.client.post(self.modifier, {"photo": faux}, follow=True), "JPEG, PNG ou WebP lisible")
        self.livreur.refresh_from_db()
        self.assertFalse(self.livreur.photo)

    def test_navigation_compacte_et_retour_au_detail_apres_action(self):
        self.client.force_login(self.compte)
        course = Livraison.objects.create(
            livreur=self.livreur, statut=Livraison.Statut.AFFECTEE, service=Livraison.Service.COLIS,
            depart="Bacongo", arrivee="Ouenzé", telephone="+242060000000", prix_fcfa=1500,
        )
        detail = reverse("detail_course_livreur", args=[course.reference])
        liste = self.client.get(reverse("mes_courses"))
        self.assertContains(liste, 'class="journal-ligne"')
        self.assertContains(liste, detail)
        self.assertNotContains(liste, "Confirmer la récupération")
        self.assertContains(self.client.get(detail), "Confirmer la récupération")
        reponse = self.client.post(reverse("avancer_course", args=[course.reference]), {
            "statut_attendu": Livraison.Statut.AFFECTEE, "depuis_detail": "1",
        })
        self.assertRedirects(reponse, detail)
        self.assertContains(self.client.get(detail), "Démarrer la livraison")
