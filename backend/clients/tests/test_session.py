from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from backend.clients.models import ProfilClient
from backend.config.session import DERNIERE_ACTIVITE
from backend.livraisons.models import Livraison, Livreur


class InactiviteSessionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        comptes = get_user_model().objects
        cls.compte = comptes.create_user(username="client_session")
        ProfilClient.objects.create(compte=cls.compte)
        cls.livreur = Livreur.objects.create(
            nom="Livreur session", compte=comptes.create_user(username="livreur_session"),
        )
        cls.course = Livraison.objects.create(
            livreur=cls.livreur, statut=Livraison.Statut.AFFECTEE,
            service=Livraison.Service.COLIS, depart="Bacongo", arrivee="Ouenzé",
            telephone="+242060000000", prix_fcfa=1500,
        )

    def test_activite_client_reporte_expiration_et_lecture_etat_ne_prolonge_pas(self):
        navigateur = Client(enforce_csrf_checks=True)
        navigateur.force_login(self.compte)
        with patch("backend.config.session.time", return_value=1000):
            navigateur.get(reverse("clients:accueil"))
        jeton = navigateur.cookies["csrftoken"].value
        with patch("backend.config.session.time", return_value=2700):
            self.assertEqual(navigateur.get(reverse("etat_session")).json(), {"secondes": 100})
            self.assertEqual(navigateur.session[DERNIERE_ACTIVITE], 1000)
            self.assertEqual(navigateur.post(reverse("etat_session")).status_code, 403)
            reponse = navigateur.post(reverse("etat_session"), HTTP_X_CSRFTOKEN=jeton)
            self.assertEqual(reponse.json(), {"secondes": 1800})
            self.assertEqual(navigateur.session[DERNIERE_ACTIVITE], 2700)
        with patch("backend.config.session.time", return_value=4499):
            self.assertEqual(navigateur.get(reverse("etat_session")).json(), {"secondes": 1})
        with patch("backend.config.session.time", return_value=4500):
            self.assertEqual(navigateur.get(reverse("etat_session")).status_code, 401)
            self.assertNotIn("_auth_user_id", navigateur.session)

    def test_action_livreur_expiree_redirige_avant_le_csrf(self):
        navigateur = Client(enforce_csrf_checks=True)
        navigateur.force_login(self.livreur.compte)
        with patch("backend.config.session.time", return_value=1000):
            navigateur.get(reverse("mes_courses"))
        with patch("backend.config.session.time", return_value=2800):
            reponse = navigateur.post(reverse("avancer_course", args=[self.course.reference]), follow=True)
        self.assertRedirects(reponse, f"{reverse('connexion_livreur')}?session=expiree")
        self.assertContains(reponse, "30 minutes d’inactivité")
        self.course.refresh_from_db()
        self.assertEqual(self.course.statut, Livraison.Statut.AFFECTEE)
        self.assertIsNone(self.course.prise_en_charge_le)

    def test_page_client_expiree_redirige_vers_la_connexion_client(self):
        self.client.force_login(self.compte)
        url = reverse("clients:mes_commandes")
        with patch("backend.config.session.time", return_value=1000):
            self.client.get(url)
        with patch("backend.config.session.time", return_value=2800):
            reponse = self.client.get(url, follow=True)
        self.assertEqual(reponse.redirect_chain[0][0].split("?")[0], reverse("clients:connexion"))
        self.assertContains(reponse, "30 minutes d’inactivité")
        self.assertContains(reponse, f'value="{url}"')
