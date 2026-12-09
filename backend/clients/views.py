from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.views import LoginView
from django.contrib.auth.views import PasswordChangeView
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from backend.livraisons.forms import SERVICES_COMMANDABLES
from backend.livraisons.detail import afficher_detail
from backend.livraisons.models import EvaluationCommande, Livraison
from backend.livraisons.portraits import reponse_portrait

from .forms import ConnexionClientForm, CoordonneesClientForm
from .google import google_configure
from .identifiants import InscriptionForm
from .models import ProfilClient


espace_client_requis = user_passes_test(
    lambda user: user.is_authenticated and hasattr(user, "profil_client"),
    login_url="clients:connexion",
)


@never_cache
@require_http_methods(["GET", "POST"])
def inscription(request):
    if hasattr(request.user, "profil_client"):
        return redirect("clients:accueil")

    form = InscriptionForm(request.POST if request.method == "POST" else None)

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            compte = form.save()
            ProfilClient.objects.create(compte=compte, telephone=form.cleaned_data["telephone"])

        login(request, compte)
        return redirect("clients:accueil")

    return render(
        request, "clients/authentification.html", {"form": form, "inscription": True}
    )


def commandes_client(compte):
    # Le second critère stabilise la pagination en cas de dates identiques.
    return Livraison.objects.filter(client=compte).order_by("-creee_le", "-pk")


class ConnexionClient(LoginView):
    authentication_form = ConnexionClientForm
    template_name = "clients/accueil.html"
    next_page = reverse_lazy("clients:accueil")

    def get_context_data(self, **kwargs):
        return super().get_context_data(google_configure=google_configure(), **kwargs)


@never_cache
@require_http_methods(["GET", "POST"])
def accueil(request):
    if request.method == "GET":
        if hasattr(request.user, "profil_client"):
            return redirect("clients:accueil")
        if hasattr(request.user, "profil_livreur"):
            return redirect("mes_courses")
    return ConnexionClient.as_view()(request)


DESCRIPTIONS_SERVICES = {
    Livraison.Service.COLIS: "Vos colis et documents, remis à la bonne personne à Brazzaville.",
    Livraison.Service.ACHATS: "Confiez votre liste à un livreur et recevez vos achats à l’adresse de votre choix.",
    Livraison.Service.MOTO: "Réservez une moto pour vos déplacements d’un quartier à l’autre.",
}


@never_cache
@espace_client_requis
@require_safe
def accueil_client(request):
    services = [(service, DESCRIPTIONS_SERVICES[service]) for service in SERVICES_COMMANDABLES]
    return render(request, "clients/accueil_client.html", {"services": services})


@never_cache
@espace_client_requis
@require_safe
def mes_commandes(request):
    pagination = Paginator(commandes_client(request.user), 10)
    page = pagination.get_page(request.GET.get("page"))
    return render(request, "clients/mes_commandes.html", {"page": page})


@never_cache
@espace_client_requis
@require_http_methods(["GET", "HEAD", "POST"])
def detail_commande(request, reference):
    # Une référence valide ne donne aucun droit sur la commande.
    livraison = get_object_or_404(
        Livraison.objects.select_related("livreur"), reference=reference, client=request.user,
    )
    return afficher_detail(
        request, livraison, auteur=EvaluationCommande.Auteur.CLIENT, template="clients/detail_commande.html",
    )


@never_cache
@espace_client_requis
@require_safe
def portrait_livreur(request, reference):
    livraison = get_object_or_404(
        Livraison.objects.select_related("livreur"), reference=reference, client=request.user,
    )
    return reponse_portrait(livraison.livreur)


@never_cache
@espace_client_requis
@require_http_methods(["GET", "POST"])
def mon_compte(request):
    # Accepte aussi les anciens formulaires qui postent sur cette adresse.
    if request.method == "POST":
        return modifier_profil(request)

    compte = request.user
    commandes = commandes_client(compte)
    initiales = compte.first_name.strip()[:1] + compte.last_name.strip()[:1]
    return render(request, "clients/mon_compte.html", {
        "initiales": (initiales or compte.get_username()[:1]).upper(),
        "nombre_commandes": commandes.count(),
        "commandes_recentes": commandes[:3],
        "google_configure": google_configure(),
    })


@never_cache
@espace_client_requis
@require_http_methods(["GET", "POST"])
def modifier_profil(request):
    formulaire = CoordonneesClientForm(
        request.POST if request.method == "POST" else None, instance=request.user
    )
    if request.method == "POST" and formulaire.is_valid():
        formulaire.save()
        messages.success(request, "Vos coordonnées ont été mises à jour.")
        return redirect("clients:mon_compte")

    return render(request, "clients/modifier_profil.html", {"form": formulaire})


@method_decorator([never_cache, espace_client_requis], name="dispatch")
class ChangerMotDePasse(PasswordChangeView):
    template_name = "clients/mot_de_passe.html"
    success_url = reverse_lazy("clients:mon_compte")

    def form_valid(self, form):
        # Django renouvelle le hash de session après le changement.
        response = super().form_valid(form)
        messages.success(self.request, "Votre mot de passe a été modifié.")
        return response
