from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from backend.clients.models import ProfilClient
from backend.livraisons.models import Livraison, Livreur


class PlanificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        comptes = get_user_model().objects
        cls.compte = comptes.create_user(username="client_planification")
        ProfilClient.objects.create(compte=cls.compte)
        cls.livreur = Livreur.objects.create(
            nom="Livreur test", compte=comptes.create_user(username="livreur_planification"),
        )

    def setUp(self):
        self.client.force_login(self.compte)
        self.url = reverse("nouvelle_livraison")
        self.donnees = {
            "service": Livraison.Service.COLIS, "depart": "Rue de la Paix", "arrivee": "Rue 14",
            "quartier_depart": "Bacongo", "quartier_arrivee": "Ouenzé",
            "repere_arrivee": "Portail bleu", "nom_contact": "Aline",
            "telephone": "+242061000000", "categorie_colis": Livraison.CategorieColis.DOCUMENTS,
            "moment": "plus_tard",
        }

    def test_creneau_futur_et_details_enregistres(self):
        date = timezone.localtime().replace(second=0, microsecond=0) + timedelta(days=1)
        reponse = self.client.post(self.url, {**self.donnees, "prevue_pour": date.strftime("%Y-%m-%dT%H:%M")})
        self.assertRedirects(reponse, reverse("confirmation_livraison"))
        commande = Livraison.objects.get()
        self.assertEqual(commande.prevue_pour, date)
        self.assertEqual(commande.adresse_arrivee, "Rue 14, Ouenzé, Portail bleu")
        self.assertEqual(commande.nom_contact, "Aline")
        self.assertEqual(commande.categorie_colis, Livraison.CategorieColis.DOCUMENTS)
        self.assertContains(self.client.get(reverse("confirmation_livraison")), "Prise en charge souhaitée")

    def test_planifier_refuse_un_creneau_manquant_ou_passe(self):
        passe = (timezone.localtime() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        for date in ("", passe):
            with self.subTest(date=date):
                reponse = self.client.post(self.url, {**self.donnees, "prevue_pour": date})
                self.assertIn("prevue_pour", reponse.context["form"].errors)
        self.assertFalse(Livraison.objects.exists())

    def test_prise_en_charge_bloquee_avant_creneau(self):
        date = timezone.now() + timedelta(days=1)
        commande = Livraison.objects.create(
            client=self.compte, livreur=self.livreur, statut=Livraison.Statut.AFFECTEE,
            service=Livraison.Service.COLIS, depart="Bacongo", arrivee="Ouenzé",
            telephone="+242061000000", prix_fcfa=1500, prevue_pour=date,
        )
        self.client.force_login(self.livreur.compte)
        detail = reverse("detail_course_livreur", args=[commande.reference])
        self.assertContains(self.client.get(detail), "L’action de prise en charge sera disponible")
        url = reverse("avancer_course", args=[commande.reference])
        self.client.post(url, {"statut_attendu": Livraison.Statut.AFFECTEE})
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Livraison.Statut.AFFECTEE)
        commande.prevue_pour = timezone.now() - timedelta(minutes=1)
        commande.save(update_fields=["prevue_pour"])
        self.assertContains(self.client.get(detail), "Confirmer la récupération")
        self.client.post(url, {"statut_attendu": Livraison.Statut.AFFECTEE})
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Livraison.Statut.RECUPEREE)
