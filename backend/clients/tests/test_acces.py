from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from backend.clients.google import SESSION_ETAT
from backend.clients.models import ProfilClient
from backend.livraisons.models import Livreur


class AccesTests(TestCase):
    mot_de_passe = "Piment!Brazzaville-2031"

    @classmethod
    def setUpTestData(cls):
        cls.compte = get_user_model().objects.create_user(
            username="cliente_test", email="cliente@example.com", password=cls.mot_de_passe,
        )
        ProfilClient.objects.create(compte=cls.compte)

    def test_accueil_public_est_une_page_de_connexion(self):
        reponse = self.client.get(reverse("accueil"))
        self.assertContains(reponse, "Connexion client")
        self.assertNotContains(reponse, "Envoyer la demande")
        self.assertNotContains(reponse, "Tableau de bord")

    def test_identifiants_invalides_restant_sur_le_formulaire(self):
        for url in (reverse("connexion_livreur"), reverse("accueil")):
            with self.subTest(url=url):
                reponse = self.client.post(url, {"username": "inexistant", "password": self.mot_de_passe})
                self.assertContains(reponse, "Aucun compte ne correspond")
                self.assertNotIn("_auth_user_id", self.client.session)

    def test_compte_client_refuse_par_le_formulaire_livreur(self):
        reponse = self.client.post(reverse("connexion_livreur"), {
            "username": "cliente@example.com", "password": self.mot_de_passe,
        })
        self.assertContains(reponse, "Ce compte n’est pas inscrit comme livreur.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_inscriptions_rejettent_telephone_manquant_ou_etranger(self):
        for route in ("clients:inscription", "inscription_livreur"):
            for numero in ("", "+243 81 234 56 78"):
                with self.subTest(route=route, telephone=numero):
                    reponse = self.client.post(reverse(route), {
                        "nom": "Livreur test", "username": "nouveau", "email": "nouveau@example.com",
                        "password1": self.mot_de_passe, "password2": self.mot_de_passe,
                        "telephone": numero,
                    })
                    self.assertIn("telephone", reponse.context["form"].errors)
        self.assertFalse(get_user_model().objects.filter(username="nouveau").exists())

    def test_client_connecte_peut_creer_son_profil_livreur(self):
        self.client.force_login(self.compte)
        reponse = self.client.post(reverse("inscription_livreur"), {
            "nom": "Livreur test", "telephone": "061000001",
        })
        self.assertRedirects(reponse, reverse("mes_courses"))
        self.assertEqual(Livreur.objects.get().compte, self.compte)
        self.assertEqual(Livreur.objects.get().telephone, "+242061000001")
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_inscription_livreur_et_reconnexion_par_email(self):
        reponse = self.client.post(reverse("inscription_livreur"), {
            "nom": "Livreur test", "username": "coursier", "email": "coursier@example.com",
            "password1": self.mot_de_passe, "password2": self.mot_de_passe,
            "telephone": "00242 06 100 00 01",
        })
        self.assertRedirects(reponse, reverse("mes_courses"))
        self.assertEqual(Livreur.objects.get(compte__username="coursier").telephone, "+242061000001")
        self.client.logout()
        reponse = self.client.post(reverse("connexion_livreur"), {
            "username": "coursier@example.com", "password": self.mot_de_passe,
        })
        self.assertRedirects(reponse, reverse("mes_courses"))


@override_settings(
    GOOGLE_CLIENT_ID="client-test", GOOGLE_CLIENT_SECRET="secret-test",
    GOOGLE_REDIRECT_URI="http://127.0.0.1:8000/client/google/retour/",
)
class ConnexionGoogleTests(TestCase):
    def commencer(self):
        reponse = self.client.post(reverse("clients:google_commencer"))
        self.assertIn("code_challenge_method=S256", reponse.url)
        return self.client.session[SESSION_ETAT]["etat"]

    @patch("backend.clients.google.identite_google")
    def test_etat_incorrect_refuse_sans_appel_google(self, identite_google):
        self.commencer()
        reponse = self.client.get(reverse("clients:google_retour"), {"state": "incorrect", "code": "test"})
        self.assertRedirects(reponse, reverse("clients:connexion"))
        identite_google.assert_not_called()

    @patch("backend.clients.google.identite_google", return_value={"sub": "google-1", "email": "nouveau@example.com"})
    def test_inscription_google_exige_le_telephone_et_connexion_par_sub(self, identite_google):
        retour = reverse("clients:google_retour")
        reponse = self.client.get(retour, {"state": self.commencer(), "code": "test"})
        inscription = reverse("clients:google_inscription")
        self.assertRedirects(reponse, inscription)
        refus = self.client.post(inscription, {"username": "google_test"})
        self.assertIn("telephone", refus.context["form"].errors)
        reponse = self.client.post(inscription, {"username": "google_test", "telephone": "061000001"})
        self.assertRedirects(reponse, reverse("clients:accueil"))
        profil = ProfilClient.objects.get()
        self.assertEqual(profil.telephone, "+242061000001")
        self.assertFalse(profil.compte.has_usable_password())
        self.client.logout()
        identite_google.return_value["email"] = "autre-adresse@example.com"
        reponse = self.client.get(retour, {"state": self.commencer(), "code": "test"})
        self.assertRedirects(reponse, reverse("clients:accueil"))
        self.assertEqual(self.client.session["_auth_user_id"], str(profil.compte_id))

    @patch("backend.clients.google.identite_google", return_value={"sub": "google-2", "email": "existant@example.com"})
    def test_email_identique_ne_lie_pas_un_compte_existant(self, identite_google):
        compte = get_user_model().objects.create_user(username="existant", email="existant@example.com")
        profil = ProfilClient.objects.create(compte=compte)
        reponse = self.client.get(reverse("clients:google_retour"), {"state": self.commencer(), "code": "test"})
        self.assertRedirects(reponse, reverse("clients:connexion"))
        profil.refresh_from_db()
        self.assertIsNone(profil.google_sub)
        self.assertNotIn("_auth_user_id", self.client.session)
