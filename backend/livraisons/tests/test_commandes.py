from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from backend.clients.models import ProfilClient
from backend.livraisons.models import Livraison


class CommandesTests(TestCase):
    """Tests fonctionnels de création des commandes client."""

    @classmethod
    def setUpTestData(cls):
        cls.compte = get_user_model().objects.create_user(username="client_commandes")
        ProfilClient.objects.create(compte=cls.compte)

    def setUp(self):
        self.client.force_login(self.compte)
        self.url = reverse("nouvelle_livraison")

        self.donnees_valides = {
            "service": Livraison.Service.COLIS,
            "depart": "Moungali",
            "arrivee": "Ouenze",
            "quartier_depart": "Moungali",
            "quartier_arrivee": "Ouenzé",
            "telephone": "+242060000000",
        }

    def commander(self, **modifications):
        """Envoie une demande de livraison avec des données fictives."""
        return self.client.post(
            self.url,
            {
                **self.donnees_valides,
                **modifications,
            },
        )

    def test_commande_guest_rejetee(self):
        response = Client().post(self.url, self.donnees_valides)
        self.assertRedirects(response, f"{reverse('clients:connexion')}?next={self.url}")
        self.assertFalse(Livraison.objects.exists())

    def test_page_commande_accessible(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        self.assertTemplateUsed(
            response,
            "nouvelle_livraison.html",
        )

    def test_formulaire_disponible(self):
        response = self.client.get(self.url)

        self.assertIn("form", response.context)
        self.assertIn("services", response.context)

    def test_service_initial_colis(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.context["form"].initial["service"],
            Livraison.Service.COLIS,
        )

    def test_consultation_page_sans_creation(self):
        self.client.get(self.url)

        self.assertEqual(Livraison.objects.count(), 0)

    def test_creation_commande_colis(self):
        self.commander()

        self.assertEqual(Livraison.objects.count(), 1)

        livraison = Livraison.objects.get()

        self.assertEqual(
            livraison.service,
            Livraison.Service.COLIS,
        )

        self.assertEqual(livraison.depart, "Moungali")
        self.assertEqual(livraison.arrivee, "Ouenze")
        self.assertEqual(livraison.telephone, "+242060000000")

    def test_moto_ne_conserve_pas_de_coordonnees_de_contact(self):
        for coordonnees in ({"telephone": ""}, {"telephone": "invalide", "nom_contact": "Ancien contact"}):
            with self.subTest(coordonnees=coordonnees):
                reponse = self.commander(service=Livraison.Service.MOTO, mode_paiement="mobile", **coordonnees)
                self.assertRedirects(reponse, reverse("confirmation_livraison"))
                commande = Livraison.objects.latest("pk")
                self.assertEqual(commande.telephone, "")
                self.assertEqual(commande.nom_contact, "")
                self.assertEqual(commande.mode_paiement, Livraison.Paiement.MOBILE)

    def test_contact_reste_obligatoire_pour_colis_et_achats(self):
        for service in (Livraison.Service.COLIS, Livraison.Service.ACHATS):
            reponse = self.commander(service=service, telephone="", instructions="Deux cahiers")
            self.assertTrue(reponse.context["form"].has_error("telephone", "required"))
        self.assertFalse(Livraison.objects.exists())

    def test_documents_n_est_plus_un_service_distinct(self):
        response = self.commander(service=Livraison.Service.DOCUMENTS)
        self.assertTrue(response.context["form"].has_error("service"))
        self.assertFalse(Livraison.objects.exists())

    def test_tarif_colis(self):
        self.commander(
            service=Livraison.Service.COLIS,
        )

        livraison = Livraison.objects.get()

        self.assertEqual(livraison.prix_fcfa, 1500)

    def test_achats_express_avec_liste_et_tarif_a_confirmer(self):
        response = self.commander(service=Livraison.Service.ACHATS)
        self.assertTrue(response.context["form"].has_error("instructions"))
        self.assertFalse(Livraison.objects.exists())
        self.commander(service=Livraison.Service.ACHATS, instructions="Deux cahiers")
        livraison = Livraison.objects.get()
        self.assertEqual(livraison.client, self.compte)
        self.assertEqual(livraison.instructions, "Deux cahiers")
        self.assertEqual(livraison.prix_fcfa, 0)
        self.assertContains(self.client.get(reverse("confirmation_livraison")), "À confirmer")

    def test_tarif_calcule_par_serveur(self):
        # Vérifie que le montant appliqué provient de la grille
        # tarifaire du serveur.
        self.commander()

        livraison = Livraison.objects.get()

        self.assertEqual(livraison.prix_fcfa, 1500)

    def test_statut_initial_commande(self):
        self.commander()

        livraison = Livraison.objects.get()

        self.assertEqual(
            livraison.statut,
            Livraison.Statut.RECUE,
        )

    def test_commande_initialement_sans_livreur(self):
        self.commander()

        livraison = Livraison.objects.get()

        self.assertIsNone(livraison.livreur)

    def test_compteur_code_initial(self):
        self.commander()

        livraison = Livraison.objects.get()

        self.assertEqual(
            livraison.tentatives_code_remise,
            0,
        )

    def test_redirection_apres_commande(self):
        response = self.commander()

        self.assertRedirects(
            response,
            reverse("confirmation_livraison"),
        )

    def test_reference_conservee_en_session(self):
        self.commander()

        livraison = Livraison.objects.get()

        session = self.client.session

        self.assertIn(
            "derniere_livraison",
            session,
        )

        self.assertEqual(
            session["derniere_livraison"]["reference"],
            str(livraison.reference),
        )

    def test_commande_invalide_non_enregistree(self):
        response = self.commander(depart="")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Livraison.objects.count(), 0)

        self.assertIn(
            "depart",
            response.context["form"].errors,
        )

    def test_telephone_invalide_non_enregistre(self):
        response = self.commander(telephone="123")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Livraison.objects.count(), 0)

        self.assertIn(
            "telephone",
            response.context["form"].errors,
        )

    def test_service_invalide_non_enregistre(self):
        response = self.commander(
            service="service_inconnu",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Livraison.objects.count(), 0)

        self.assertIn(
            "service",
            response.context["form"].errors,
        )

    def test_creation_plusieurs_commandes(self):
        self.commander()

        self.commander(
            service=Livraison.Service.MOTO,
            depart="Bacongo",
            arrivee="Poto-Poto",
        )

        self.assertEqual(Livraison.objects.count(), 2)

        references = list(
            Livraison.objects.values_list(
                "reference",
                flat=True,
            )
        )

        self.assertEqual(len(set(references)), 2)

    def test_session_actualisee_apres_nouvelle_commande(self):
        self.commander()

        premiere_reference = Livraison.objects.get().reference

        self.commander(
            service=Livraison.Service.MOTO,
        )

        seconde = Livraison.objects.exclude(
            reference=premiere_reference,
        ).get()

        self.assertEqual(
            self.client.session["derniere_livraison"]["reference"],
            str(seconde.reference),
        )

    def test_actualisation_confirmation_sans_doublon(self):
        self.commander()

        url_confirmation = reverse("confirmation_livraison")

        self.client.get(url_confirmation)
        self.client.get(url_confirmation)

        self.assertEqual(Livraison.objects.count(), 1)