from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from backend.clients.models import ProfilClient
from backend.livraisons.models import Livraison, Livreur


class GestionCompteTests(TestCase):
    ancien_mot_de_passe = "Grenat!Livraison-2026"
    nouveau_mot_de_passe = "Prairie!Emballage-2027"

    @classmethod
    def setUpTestData(cls):
        cls.compte = get_user_model().objects.create_user(
            username="client_test",
            email="initial@example.com",
            password=cls.ancien_mot_de_passe,
        )
        ProfilClient.objects.create(compte=cls.compte, telephone="+242061000010")

    def setUp(self):
        self.client.force_login(self.compte)
        self.compte_url = reverse("clients:mon_compte")
        self.edition_url = reverse("clients:modifier_profil")
        self.mot_de_passe_url = reverse("clients:mot_de_passe")

    def test_modification_limitee_aux_coordonnees(self):
        response = self.client.post(self.edition_url, {
            "telephone": "+242061000099", "first_name": "Aline", "last_name": "Mavoungou",
            "email": "aline@example.com", "username": "modifie", "is_staff": "true",
        }, follow=True)
        self.assertContains(response, "Vos coordonnées ont été mises à jour.")
        self.compte.refresh_from_db()
        self.assertEqual(self.compte.get_full_name(), "Aline Mavoungou")
        self.assertEqual(self.compte.email, "aline@example.com")
        self.assertEqual(self.compte.username, "client_test")
        self.assertFalse(self.compte.is_staff)
        self.assertEqual(ProfilClient.objects.get(compte=self.compte).telephone, "+242061000010")

    @override_settings(SHARP_SHARP_SUPPORT_EMAIL="support@example.com")
    def test_edition_affiche_le_telephone_et_le_contact_sans_champ_modifiable(self):
        reponse = self.client.get(self.edition_url)
        self.assertContains(reponse, "+242061000010")
        self.assertContains(reponse, "mailto:support@example.com")
        self.assertEqual(set(reponse.context["form"].fields), {"first_name", "last_name", "email"})

    @override_settings(SHARP_SHARP_SUPPORT_EMAIL="")
    def test_pied_de_page_contact_et_recrutement(self):
        Livreur.objects.create(nom="Livreur et client", compte=self.compte)
        reponse = self.client.get(self.compte_url)
        self.assertNotContains(reponse, "Ouvrir mon espace livreur")
        self.assertNotContains(reponse, f'href="{reverse("connexion_livreur")}"')
        self.assertContains(reponse, "Devenir livreur ?")
        self.assertContains(reponse, "Contactez-nous")
        self.assertContains(reponse, 'href="tel:+242065973168"')
        self.assertContains(reponse, 'href="https://wa.me/242065973168"')
        self.assertContains(reponse, 'href="https://wa.me/242065973168?text=')
        self.assertContains(reponse, "En attente")
        self.assertContains(self.client.get(self.edition_url), 'href="#contact"')

    def test_le_profil_affiche_uniquement_les_commandes_du_client(self):
        for indice in range(4):
            Livraison.objects.create(
                client=self.compte, depart=f"Mon départ {indice}", arrivee="Ouenzé",
                telephone="+242061000010", prix_fcfa=1500, service=Livraison.Service.COLIS,
            )
        Livraison.objects.create(
            depart="Autre départ", arrivee="Bacongo", telephone="+242061000011",
            prix_fcfa=1500, service=Livraison.Service.COLIS,
        )
        reponse = self.client.get(self.compte_url)
        self.assertContains(reponse, "4 commandes au total")
        self.assertContains(reponse, "Mon départ 3")
        self.assertNotContains(reponse, "Mon départ 0")
        self.assertNotContains(reponse, "Autre départ")

    def test_email_deja_utilise_non_enregistre(self):
        get_user_model().objects.create_user(username="autre_compte", email="adresse@example.com")
        reponse = self.client.post(self.edition_url, {"email": "ADRESSE@example.com"})
        self.assertTrue(reponse.context["form"].has_error("email", "email_deja_utilise"))
        self.compte.refresh_from_db()
        self.assertEqual(self.compte.email, "initial@example.com")

    def test_email_invalide_non_enregistre(self):
        response = self.client.post(self.compte_url, {"email": "invalide"})
        self.assertTrue(response.context["form"].has_error("email", "invalid"))
        self.compte.refresh_from_db()
        self.assertEqual(self.compte.email, "initial@example.com")

    def test_modification_de_compte_protegee_par_csrf(self):
        navigateur = Client(enforce_csrf_checks=True)
        navigateur.force_login(self.compte)
        for url in (self.compte_url, self.edition_url, self.mot_de_passe_url):
            with self.subTest(url=url):
                self.assertEqual(navigateur.post(url).status_code, 403)

    def test_changer_mot_de_passe_preserve_la_session(self):
        response = self.client.post(self.mot_de_passe_url, {
            "old_password": self.ancien_mot_de_passe,
            "new_password1": self.nouveau_mot_de_passe,
            "new_password2": self.nouveau_mot_de_passe,
        }, follow=True)
        self.assertContains(response, "Votre mot de passe a été modifié.")
        self.compte.refresh_from_db()
        self.assertTrue(self.compte.check_password(self.nouveau_mot_de_passe))
        self.assertFalse(self.compte.check_password(self.ancien_mot_de_passe))

    def test_ancien_mot_de_passe_incorrect(self):
        response = self.client.post(self.mot_de_passe_url, {
            "old_password": "incorrect",
            "new_password1": self.nouveau_mot_de_passe,
            "new_password2": self.nouveau_mot_de_passe,
        })
        self.assertTrue(response.context["form"].has_error("old_password"))
        self.compte.refresh_from_db()
        self.assertTrue(self.compte.check_password(self.ancien_mot_de_passe))
