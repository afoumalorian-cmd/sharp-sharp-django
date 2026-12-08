from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from backend.clients.models import ProfilClient
from backend.livraisons.models import Livraison, Livreur


class HistoriqueLivreurTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        comptes = get_user_model().objects
        cls.livreur = Livreur.objects.create(
            nom="Livreur test", compte=comptes.create_user(username="livreur_historique"),
        )
        cls.autre_livreur = Livreur.objects.create(
            nom="Autre livreur", compte=comptes.create_user(username="autre_livreur_historique"),
        )
        cls.client_seul = comptes.create_user(username="client_historique")
        ProfilClient.objects.create(compte=cls.client_seul)
        cls.immediate = cls.creer_course(cls.livreur, "Moungali", prix_fcfa=1750)
        cls.planifiee = cls.creer_course(
            cls.livreur, "Bacongo", service=Livraison.Service.MOTO,
            statut=Livraison.Statut.LIVREE, prevue_pour=timezone.now() + timedelta(days=1),
            prix_fcfa=0,
        )
        cls.course_tiers = cls.creer_course(cls.autre_livreur, "Départ confidentiel")

    @staticmethod
    def creer_course(livreur, depart, **modifications):
        valeurs = {
            "livreur": livreur, "depart": depart, "arrivee": "Ouenzé",
            "telephone": "+242061000000", "prix_fcfa": 1500,
            "service": Livraison.Service.COLIS, "statut": Livraison.Statut.AFFECTEE,
        }
        return Livraison.objects.create(**(valeurs | modifications))

    def test_historique_reserve_aux_livreurs(self):
        url = reverse("historique_livreur")
        self.assertRedirects(self.client.get(url), f"{reverse('connexion_livreur')}?next={url}")
        self.client.force_login(self.client_seul)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_historique_affiche_course_tarif_et_mode_du_livreur(self):
        self.client.force_login(self.livreur.compte)
        reponse = self.client.get(reverse("historique_livreur"))
        for texte in ("Moungali → Ouenzé", "Bacongo → Ouenzé", "1\u202f750 FCFA",
                      "À confirmer", "Maintenant", "Planifiée", "Demandée le", "Course terminée"):
            self.assertContains(reponse, texte)
        self.assertNotContains(reponse, self.course_tiers.depart)
        self.assertIn("no-store", reponse.headers["Cache-Control"])

    def test_filtres_service_et_prise_en_charge(self):
        self.client.force_login(self.livreur.compte)
        url = reverse("historique_livreur")
        reponse = self.client.get(url, {"service": "moto", "prise_en_charge": "planifiee"})
        self.assertEqual(list(reponse.context["page"]), [self.planifiee])
        immediates = self.client.get(url, {"prise_en_charge": "maintenant"})
        self.assertEqual(list(immediates.context["page"]), [self.immediate])

    def test_pagination_conserve_les_filtres(self):
        for indice in range(10):
            self.creer_course(self.livreur, f"Départ {indice}")
        self.client.force_login(self.livreur.compte)
        reponse = self.client.get(reverse("historique_livreur"), {
            "service": "colis", "prise_en_charge": "maintenant",
        })
        self.assertEqual(len(reponse.context["page"]), 10)
        self.assertContains(reponse, "service=colis&amp;prise_en_charge=maintenant&amp;page=2")
