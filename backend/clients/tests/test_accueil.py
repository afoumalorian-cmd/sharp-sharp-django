from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.templatetags.static import static
from django.urls import reverse

from backend.clients.models import ProfilClient
from backend.livraisons.models import Livraison


class AccueilClientTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.compte = get_user_model().objects.create_user(
            username="cliente_accueil", password="Piment!Brazzaville-2031",
        )
        ProfilClient.objects.create(compte=cls.compte)

    def test_accueil_client_prive(self):
        chemin = reverse("clients:accueil")
        self.assertRedirects(self.client.get(chemin), f"{reverse('clients:connexion')}?next={chemin}")

    def test_connexion_affiche_services_et_galerie(self):
        reponse = self.client.post(reverse("accueil"), {
            "username": self.compte.username, "password": "Piment!Brazzaville-2031",
        }, follow=True)
        self.assertRedirects(reponse, reverse("clients:accueil"))
        self.assertContains(reponse, "Nos services")
        self.assertContains(reponse, "data-indicateur-image", count=4)
        self.assertContains(reponse, "data-image-active", count=1)
        self.assertNotContains(reponse, "data-lecture")
        for nom in ("accueil-telephone.jpg", "accueil-repas.jpg"):
            self.assertIsNotNone(finders.find(f"images/{nom}"))
            self.assertContains(reponse, static(f"images/{nom}"))
        self.assertContains(reponse, "Restaurants")
        self.assertContains(reponse, "restaurants-apercu.jpg", count=2)
        self.assertContains(reponse, "Pharmacies, boutiques et autres")
        self.assertContains(reponse, 'class="galerie-restaurants"', count=2)
        for piste in ("galerie-restaurants", "galerie-commerces"):
            self.assertContains(reponse, f'id="{piste}" data-piste tabindex="0"')
            self.assertContains(reponse, f'aria-controls="{piste}"', count=2)
        for nom in ("shawarma.jpg", "pharmacie.jpg", "cosmetiques.jpg", "vetements.jpg"):
            chemin = f"images/galeries/{nom}"
            self.assertIsNotNone(finders.find(chemin))
            self.assertContains(reponse, static(chemin), count=1)
        self.assertContains(reponse, reverse("clients:mes_commandes"))
        for service in (Livraison.Service.COLIS, Livraison.Service.ACHATS, Livraison.Service.MOTO):
            url = reverse("nouvelle_livraison") + f"?service={service.value}"
            image = f"images/services/{service.value}.jpg"
            self.assertIsNotNone(finders.find(image))
            self.assertContains(reponse, f'<img class="image-service" src="{static(image)}"', count=1)
            self.assertContains(reponse, url)
            self.assertEqual(self.client.get(url).context["form"].initial["service"], service)

    def test_connexion_revient_sur_le_lien_prive_demande(self):
        url = reverse("clients:mes_commandes")
        reponse = self.client.post(reverse("clients:connexion"), {
            "username": self.compte.username, "password": "Piment!Brazzaville-2031", "next": url,
        })
        self.assertRedirects(reponse, url)
