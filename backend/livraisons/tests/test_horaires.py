from datetime import datetime, timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from backend.clients.models import ProfilClient
from backend.livraisons.code_remise import code_pour_livraison
from backend.livraisons.models import Livraison, Livreur


class HorairesLivraisonTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        comptes = get_user_model().objects
        cls.compte = comptes.create_user(username="client_horaires")
        ProfilClient.objects.create(compte=cls.compte)
        cls.livreur = Livreur.objects.create(
            nom="Livreur horaires", compte=comptes.create_user(username="livreur_horaires"),
        )

    def test_heures_reelles_des_trois_services_et_affichage(self):
        prise = datetime(2026, 12, 8, 8, 15, tzinfo=timezone.utc)
        fin = datetime(2026, 12, 8, 9, 40, tzinfo=timezone.utc)
        for service, libelle_fin in (
            (Livraison.Service.COLIS, "Dépôt du colis"),
            (Livraison.Service.ACHATS, "Remise des achats"),
            (Livraison.Service.MOTO, "Fin de la course"),
        ):
            with self.subTest(service=service):
                course = Livraison.objects.create(
                    client=self.compte, livreur=self.livreur, statut=Livraison.Statut.AFFECTEE,
                    service=service, depart="Bacongo", arrivee="Ouenzé",
                    telephone="+242060000000", prix_fcfa=1500,
                )
                url = reverse("avancer_course", args=[course.reference])
                self.client.force_login(self.livreur.compte)
                with patch("backend.livraisons.views_livreur.timezone.now", return_value=prise):
                    for statut in (Livraison.Statut.AFFECTEE, Livraison.Statut.RECUPEREE):
                        self.client.post(url, {"statut_attendu": statut})

                course.refresh_from_db()
                self.assertEqual(course.prise_en_charge_le, prise)
                self.assertIsNone(course.remise_le)
                code = code_pour_livraison(course.reference)
                faux_code = "000000" if code != "000000" else "111111"
                envoi = {"statut_attendu": Livraison.Statut.EN_LIVRAISON, "code_remise": faux_code}
                self.client.post(url, envoi)
                course.refresh_from_db()
                self.assertIsNone(course.remise_le)
                envoi["code_remise"] = code
                with patch("backend.livraisons.views_livreur.timezone.now", return_value=fin):
                    self.client.post(url, envoi)
                self.client.post(url, envoi)
                course.refresh_from_db()
                self.assertEqual(course.statut, Livraison.Statut.LIVREE)
                self.assertEqual(course.remise_le, fin)

                detail_livreur = reverse("detail_course_livreur", args=[course.reference])
                self.assertContains(self.client.get(reverse("mes_courses")), detail_livreur)
                self.assertContains(self.client.get(reverse("historique_livreur")), detail_livreur)
                self.verifier_affichage(detail_livreur, libelle_fin)
                self.client.force_login(self.compte)
                detail_client = reverse("clients:detail_commande", args=[course.reference])
                self.assertContains(self.client.get(reverse("clients:mes_commandes")), detail_client)
                self.verifier_affichage(detail_client, libelle_fin)

    def verifier_affichage(self, url, libelle_fin):
        reponse = self.client.get(url)
        self.assertContains(reponse, libelle_fin)
        self.assertContains(reponse, "8 décembre 2026 à 09h15")
        self.assertContains(reponse, "8 décembre 2026 à 10h40")
