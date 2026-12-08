from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from backend.clients.models import ProfilClient
from backend.livraisons.code_remise import code_pour_livraison
from backend.livraisons.models import Livraison, Livreur


class HistoriqueClientTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        comptes = get_user_model().objects
        cls.proprietaire = comptes.create_user(username="proprietaire")
        cls.autre = comptes.create_user(username="autre")
        cls.sans_profil = comptes.create_user(username="sans_profil")
        for compte in (cls.proprietaire, cls.autre):
            ProfilClient.objects.create(compte=compte)
        cls.livreur = Livreur.objects.create(nom="Livreur test")
        cls.invitee = cls.creer_livraison(None, "Commande invitée")
        cls.commande = cls.creer_livraison(cls.proprietaire, "Ma commande")
        cls.commande_tiers = cls.creer_livraison(cls.autre, "Commande tierce")

    @staticmethod
    def creer_livraison(compte, depart):
        return Livraison.objects.create(
            client=compte, depart=depart, arrivee="Ouenzé",
            telephone="+242060000000", service=Livraison.Service.COLIS,
            prix_fcfa=1500,
        )

    def test_pages_reservees_aux_comptes_client(self):
        for compte in (None, self.sans_profil):
            if compte is not None:
                self.client.force_login(compte)
            for page in ("mes_commandes", "mon_compte", "mot_de_passe", "detail_commande"):
                with self.subTest(compte=compte, page=page):
                    args = [self.commande.reference] if page == "detail_commande" else []
                    url = reverse(f"clients:{page}", args=args)
                    self.assertRedirects(
                        self.client.get(url), f"{reverse('clients:connexion')}?next={url}"
                    )

    def test_listes_limitees_aux_commandes_du_compte(self):
        self.client.force_login(self.proprietaire)
        response = self.client.get(reverse("clients:mes_commandes"))
        self.assertContains(response, self.commande.numero_reference)
        self.assertNotContains(response, self.invitee.numero_reference)
        self.assertNotContains(response, self.commande_tiers.numero_reference)
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_historique_pagine_et_tri_recent(self):
        for indice in range(10):
            recente = self.creer_livraison(self.proprietaire, f"Commande {indice}")
        self.client.force_login(self.proprietaire)
        url = reverse("clients:mes_commandes")
        premiere_page = self.client.get(url).context["page"]
        self.assertEqual(len(premiere_page.object_list), 10)
        self.assertEqual(premiere_page.object_list[0], recente)
        self.assertContains(self.client.get(reverse("clients:accueil")), "Nos services")
        page = self.client.get(url, {"page": 2}).context["page"]
        self.assertEqual(list(page.object_list), [self.commande])

    def test_detail_prive_et_code_disponible_uniquement_en_livraison(self):
        url = reverse("clients:detail_commande", args=[self.commande.reference])
        self.client.force_login(self.autre)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.proprietaire)
        self.assertEqual(self.client.get(url).context["code_remise"], "")
        self.commande.statut = Livraison.Statut.EN_LIVRAISON
        self.commande.livreur = self.livreur
        self.commande.save(update_fields=["statut", "livreur"])
        response = self.client.get(url)
        self.assertContains(response, code_pour_livraison(self.commande.reference))
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_suivi_de_session_respecte_le_rattachement_actuel(self):
        self.client.force_login(self.autre)
        session = self.client.session
        session["derniere_livraison"] = {"reference": str(self.commande.reference)}
        session.save()
        self.assertRedirects(
            self.client.get(reverse("confirmation_livraison")),
            reverse("nouvelle_livraison"),
        )
