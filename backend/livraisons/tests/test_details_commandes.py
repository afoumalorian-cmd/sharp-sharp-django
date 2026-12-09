from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from backend.clients.models import ProfilClient
from backend.livraisons.admin import LivreurAdminForm
from backend.livraisons.models import EvaluationCommande, Livraison, Livreur
from backend.livraisons.code_remise import code_pour_livraison


class DetailsCommandesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        comptes = get_user_model().objects
        cls.proprietaire = comptes.create_user(username="commande_client", first_name="Marie", last_name="Kaya")
        cls.tiers = comptes.create_user(username="commande_tiers")
        for compte in (cls.proprietaire, cls.tiers):
            ProfilClient.objects.create(compte=compte)
        cls.livreur = Livreur.objects.create(
            nom="Livreur Mavoungou", compte=comptes.create_user(username="commande_livreur"),
        )
        cls.autre_livreur = Livreur.objects.create(
            nom="Autre livreur", compte=comptes.create_user(username="commande_autre_livreur"),
        )
        cls.commande = Livraison.objects.create(
            client=cls.proprietaire, livreur=cls.livreur, statut=Livraison.Statut.LIVREE,
            service=Livraison.Service.MOTO, depart="Rue départ", arrivee="Rue arrivée",
            telephone="+242060000000", prix_fcfa=1750, mode_paiement=Livraison.Paiement.MOBILE,
        )

    def detail(self, nom):
        return reverse(nom, args=[self.commande.reference])

    def test_details_des_deux_parties_et_protection_de_la_remise(self):
        Livraison.objects.filter(pk=self.commande.pk).update(statut=Livraison.Statut.EN_LIVRAISON)
        code = code_pour_livraison(self.commande.reference)
        self.client.force_login(self.proprietaire)
        reponse = self.client.get(self.detail("clients:detail_commande"))
        for valeur in ("Livreur Mavoungou", "Mobile Money", "1\u202f750 FCFA", "Rue départ", "Rue arrivée", code):
            self.assertContains(reponse, valeur)
        self.client.force_login(self.livreur.compte)
        reponse = self.client.get(self.detail("detail_course_livreur"))
        self.assertContains(reponse, "Marie Kaya")
        self.assertEqual(reponse.context["code_remise"], "")

    def test_avis_reciproques_uniques_et_moyennes(self):
        for compte, route, note in (
            (self.proprietaire, "clients:detail_commande", 5),
            (self.livreur.compte, "detail_course_livreur", 3),
        ):
            self.client.force_login(compte)
            url = self.detail(route)
            self.assertContains(self.client.get(url), "Envoyer l’évaluation")
            self.assertContains(self.client.post(url, {"note": 8}), "Envoyer l’évaluation")
            self.assertRedirects(self.client.post(url, {"note": note}), url)
            self.assertRedirects(self.client.post(url, {"note": 1}), url)
        self.assertEqual(sorted(EvaluationCommande.objects.values_list("note", flat=True)), [3, 5])
        self.assertEqual(self.client.get(self.detail("detail_course_livreur")).context["score"]["moyenne"], 3)
        self.client.force_login(self.proprietaire)
        self.assertEqual(self.client.get(self.detail("clients:detail_commande")).context["score"]["moyenne"], 5)

    def test_commentaires_visibles_uniquement_dans_administration(self):
        participants = (
            (self.proprietaire, "clients:detail_commande", "Commentaire privé client"),
            (self.livreur.compte, "detail_course_livreur", "Commentaire privé livreur"),
        )
        for compte, route, commentaire in participants:
            self.client.force_login(compte)
            url = self.detail(route)
            self.assertContains(self.client.get(url), "Commentaire confidentiel")
            self.assertRedirects(self.client.post(url, {"note": 4, "commentaire": commentaire}), url)

        avis = list(EvaluationCommande.objects.order_by("pk"))
        self.assertEqual([evaluation.commentaire for evaluation in avis], [p[2] for p in participants])
        for compte, route, _ in participants:
            self.client.force_login(compte)
            page = self.client.get(self.detail(route))
            for evaluation in avis:
                self.assertNotContains(page, evaluation.commentaire)

        admin = get_user_model().objects.create_superuser(username="admin_avis")
        self.client.force_login(admin)
        for evaluation in avis:
            url = reverse("admin:livraisons_evaluationcommande_change", args=[evaluation.pk])
            self.assertContains(self.client.get(url), evaluation.commentaire)

    def test_tiers_refuses_et_commande_annulee_non_evaluable(self):
        for compte, route in (
            (self.tiers, "clients:detail_commande"),
            (self.autre_livreur.compte, "detail_course_livreur"),
        ):
            self.client.force_login(compte)
            self.assertEqual(self.client.post(self.detail(route), {"note": 4}).status_code, 404)
        Livraison.objects.filter(pk=self.commande.pk).update(statut=Livraison.Statut.ANNULEE)
        self.client.force_login(self.proprietaire)
        url = self.detail("clients:detail_commande")
        self.assertContains(self.client.get(url), "Annulée")
        self.assertEqual(self.client.post(url, {"note": 4}).status_code, 403)
        self.assertFalse(EvaluationCommande.objects.exists())

    def test_annulation_sans_livreur_et_mode_optionnel(self):
        self.commande.statut = Livraison.Statut.ANNULEE
        self.commande.livreur = None
        self.commande.mode_paiement = ""
        self.commande.full_clean()
        self.commande.save()
        self.client.force_login(self.proprietaire)
        self.assertContains(self.client.get(self.detail("clients:detail_commande")), "Non renseigné")

    def test_portrait_normalise_et_reserve_au_client_de_la_commande(self):
        contenu = BytesIO()
        Image.new("RGB", (800, 700), "yellow").save(contenu, format="PNG")
        photo = SimpleUploadedFile("portrait.png", contenu.getvalue(), content_type="image/png")
        with TemporaryDirectory() as dossier, self.settings(MEDIA_ROOT=dossier):
            form = LivreurAdminForm({"nom": self.livreur.nom, "compte": self.livreur.compte_id},
                                     {"photo": photo}, instance=self.livreur)
            self.assertTrue(form.is_valid(), form.errors)
            form.save()
            url = self.detail("clients:portrait_livreur")
            self.client.force_login(self.tiers)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.client.force_login(self.proprietaire)
            self.assertContains(self.client.get(self.detail("clients:detail_commande")), url)
            reponse = self.client.get(url)
            self.assertEqual(reponse.headers["Content-Type"], "image/jpeg")
            with Image.open(BytesIO(b"".join(reponse.streaming_content))) as image:
                self.assertEqual(image.format, "JPEG")
                self.assertLessEqual(max(image.size), 640)
            reponse.close()
