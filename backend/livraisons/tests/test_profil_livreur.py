from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from backend.livraisons.models import Livreur


class ProfilLivreurTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        comptes = get_user_model().objects
        cls.livreur = Livreur.objects.create(
            nom="Livreur profil", telephone="+242061234567", date_entree=date(2023, 10, 8),
            compte=comptes.create_user(username="livreur_profil", email="livreur@example.test"),
        )
        cls.autre_livreur = Livreur.objects.create(
            nom="Autre livreur", date_entree=None,
            compte=comptes.create_user(username="autre_livreur"),
        )
        cls.compte_sans_profil = comptes.create_user(username="sans_profil")

    def test_acces_reserve_aux_livreurs(self):
        url = reverse("profil_livreur")
        self.assertRedirects(self.client.get(url), f"{reverse('connexion_livreur')}?next={url}")
        self.client.force_login(self.compte_sans_profil)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_profil_personnel_et_anciennete(self):
        self.client.force_login(self.livreur.compte)
        with patch("backend.livraisons.views_livreur.timezone.localdate", return_value=date(2026, 12, 8)):
            reponse = self.client.get(reverse("profil_livreur"), {"livreur": self.autre_livreur.pk})
        self.assertContains(reponse, self.livreur.numero_equipement)
        self.assertContains(reponse, self.livreur.compte.email)
        self.assertContains(reponse, self.livreur.telephone)
        self.assertContains(reponse, "8 octobre 2023")
        self.assertEqual(reponse.context["anciennete"].replace("\xa0", " "), "3 ans, 2 mois")
        self.assertNotContains(reponse, self.autre_livreur.numero_equipement)
        self.assertNotContains(reponse, self.autre_livreur.nom)
        self.assertIn("no-store", reponse.headers["Cache-Control"])

    def test_post_refuse_sans_modifier_le_profil(self):
        self.client.force_login(self.livreur.compte)
        reponse = self.client.post(reverse("profil_livreur"), {"nom": "Nouveau nom"})
        self.assertEqual(reponse.status_code, 405)
        self.livreur.refresh_from_db()
        self.assertEqual(self.livreur.nom, "Livreur profil")

    def test_date_inconnue_affichee_sans_anciennete_inventee(self):
        self.client.force_login(self.autre_livreur.compte)
        self.assertContains(self.client.get(reverse("profil_livreur")), "À confirmer", count=2)

    def test_numero_stable_et_date_par_defaut(self):
        nouveau = Livreur.objects.create(nom="Nouveau livreur")
        self.assertEqual(nouveau.date_entree, timezone.localdate())
        numero = nouveau.numero_equipement
        self.assertNotEqual(numero, self.livreur.numero_equipement)
        nouveau.nom = "Nom corrigé"
        nouveau.save(update_fields=["nom"])
        nouveau.refresh_from_db()
        self.assertEqual(nouveau.numero_equipement, numero)
