from django.test import TestCase
from django.urls import reverse

from backend.clients.models import ProfilClient
from backend.livraisons.models import Livraison


class AuthentificationClientTests(TestCase):
    def inscrire_client(self):
        return self.client.post(
            reverse("clients:inscription"),
            {
                "username": "client_test",
                "email": "client-test@example.com",
                "telephone": "06 100 00 00",
                "password1": "Lilas!Trajet-2026",
                "password2": "Lilas!Trajet-2026",
            },
        )

    def test_inscription_puis_commande_rattachee_au_compte(self):
        response = self.inscrire_client()
        self.assertRedirects(response, reverse("clients:accueil"))
        profil = ProfilClient.objects.get(compte__username="client_test")

        response = self.client.post(
            reverse("nouvelle_livraison"),
            {
                "service": Livraison.Service.COLIS,
                "depart": "Bacongo",
                "arrivee": "Poto-Poto",
                "quartier_depart": "Bacongo",
                "quartier_arrivee": "Poto-Poto",
                "telephone": "+242060000000",
            },
        )

        self.assertRedirects(response, reverse("confirmation_livraison"))
        self.assertEqual(Livraison.objects.get().client_id, profil.compte_id)
        self.assertEqual(profil.telephone, "+242061000000")

    def test_client_peut_se_reconnecter_apres_deconnexion(self):
        self.inscrire_client()
        response = self.client.post(reverse("clients:deconnexion"))
        self.assertRedirects(response, reverse("accueil"))
        self.assertNotIn("_auth_user_id", self.client.session)

        response = self.client.post(
            reverse("clients:connexion"),
            {"username": "CLIENT-TEST@example.com", "password": "Lilas!Trajet-2026"},
        )
        self.assertRedirects(response, reverse("clients:accueil"))
        profil = ProfilClient.objects.get(compte__username="client_test")
        self.assertEqual(self.client.session["_auth_user_id"], str(profil.compte_id))