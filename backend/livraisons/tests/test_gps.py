from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from backend.clients.models import ProfilClient
from backend.livraisons.models import Livraison, Livreur


class PositionsCommandeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        comptes = get_user_model().objects
        cls.compte = comptes.create_user(username="client_gps")
        cls.tiers = comptes.create_user(username="autre_client_gps")
        for compte in (cls.compte, cls.tiers):
            ProfilClient.objects.create(compte=compte)
        cls.livreur = Livreur.objects.create(
            nom="Livreur test", compte=comptes.create_user(username="livreur_gps"),
        )
        cls.autre_livreur = Livreur.objects.create(
            nom="Autre livreur", compte=comptes.create_user(username="autre_livreur_gps"),
        )

    def setUp(self):
        self.client.force_login(self.compte)
        self.donnees = {
            "service": Livraison.Service.COLIS,
            "depart": "",
            "arrivee": "Marché de Poto-Poto",
            "quartier_depart": "Bacongo",
            "quartier_arrivee": "Poto-Poto",
            "telephone": "+242061000000",
            "latitude_depart": "-4.258900",
            "longitude_depart": "15.271000",
        }

    def commander(self, **modifications):
        return self.client.post(reverse("nouvelle_livraison"), {**self.donnees, **modifications})

    def test_commande_accepte_une_position_sans_adresse_textuelle(self):
        reponse = self.commander(latitude_arrivee="-4.250000", longitude_arrivee="15.290000")
        self.assertRedirects(reponse, reverse("confirmation_livraison"))
        commande = Livraison.objects.get()
        self.assertEqual(commande.depart, "Position GPS")
        self.assertEqual(commande.arrivee, "Marché de Poto-Poto")
        self.assertEqual(commande.latitude_depart, Decimal("-4.258900"))
        self.assertEqual(commande.longitude_arrivee, Decimal("15.290000"))
        suivi = self.client.get(reverse("confirmation_livraison"))
        self.assertContains(suivi, "Voir le départ sur la carte")
        self.assertContains(suivi, "Voir l’arrivée sur la carte")
        self.assertContains(suivi, "?mlat=-4.258900&amp;mlon=15.271000")

    def test_quartiers_obligatoires_meme_en_mode_gps(self):
        reponse = self.commander(quartier_depart=" ", quartier_arrivee="")
        for champ in ("quartier_depart", "quartier_arrivee"):
            self.assertTrue(reponse.context["form"].has_error(champ, "required"))
        self.assertFalse(Livraison.objects.exists())

    def test_refus_des_positions_incompletes_et_hors_limites(self):
        for modifications, champ in (
            ({"longitude_depart": ""}, "latitude_depart"),
            ({"latitude_depart": "91"}, "latitude_depart"),
            ({"longitude_depart": "-181"}, "longitude_depart"),
        ):
            with self.subTest(modifications=modifications):
                reponse = self.commander(**modifications)
                self.assertIn(champ, reponse.context["form"].errors)
        self.assertFalse(Livraison.objects.exists())

    def test_adresses_textuelles_restent_valides_sans_gps(self):
        reponse = self.commander(depart="Bacongo", latitude_depart="", longitude_depart="")
        self.assertRedirects(reponse, reverse("confirmation_livraison"))
        commande = Livraison.objects.get()
        self.assertIsNone(commande.latitude_depart)
        self.assertNotContains(self.client.get(reverse("confirmation_livraison")), "sur la carte")

    def test_positions_visibles_pour_les_comptes_autorises(self):
        self.commander()
        commande = Livraison.objects.get()
        commande.livreur = self.livreur
        commande.statut = Livraison.Statut.AFFECTEE
        commande.save(update_fields=["livreur", "statut"])
        detail = reverse("clients:detail_commande", args=[commande.reference])
        self.client.force_login(self.tiers)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.client.force_login(self.autre_livreur.compte)
        self.assertNotContains(self.client.get(reverse("mes_courses")), "openstreetmap.org")
        self.client.force_login(self.livreur.compte)
        detail_livreur = reverse("detail_course_livreur", args=[commande.reference])
        self.assertContains(self.client.get(detail_livreur), "Voir le départ sur la carte")
