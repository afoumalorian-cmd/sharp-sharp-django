from django.db.models import Q

from backend.clients.views import espace_client_requis
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .forms import SERVICES_COMMANDABLES, LivraisonForm
from .models import Livraison
from .suivi import contexte_suivi, formater_prix


TARIFS = {
    Livraison.Service.COLIS: 1500,
    Livraison.Service.ACHATS: 0,
    Livraison.Service.MOTO: 0,
}


@never_cache
@espace_client_requis
@require_http_methods(["GET", "POST"])
def nouvelle_livraison(request):
    service = request.GET.get("service")
    if service not in SERVICES_COMMANDABLES:
        service = Livraison.Service.COLIS
    form = LivraisonForm(
        request.POST if request.method == "POST" else None,
        initial={"service": service},
    )

    if request.method == "POST" and form.is_valid():
        # Le serveur fixe le tarif avant d’enregistrer la commande.
        livraison = form.save(commit=False)
        livraison.prix_fcfa = TARIFS[livraison.service]

        livraison.client = request.user

        livraison.save()

        request.session["derniere_livraison"] = {
            "reference": str(livraison.reference),
        }
        return redirect("confirmation_livraison")

    services = [
        (service.value, service.label, formater_prix(TARIFS[service]) if TARIFS[service] else "")
        for service in SERVICES_COMMANDABLES
    ]
    return render(
        request,
        "nouvelle_livraison.html",
        {"form": form, "services": services},
    )


@never_cache
@espace_client_requis
@require_safe
def confirmation_livraison(request):
    derniere_livraison = request.session.get("derniere_livraison", {})
    reference = derniere_livraison.get("reference")
    if not reference:
        return redirect("nouvelle_livraison")

    # Relit le statut en base à chaque actualisation du suivi.
    commandes = Livraison.objects.filter(reference=reference)
    acces = Q(client__isnull=True)
    if request.user.is_authenticated:
        acces |= Q(client=request.user)
    livraison = commandes.filter(acces).first()
    if livraison is None:
        request.session.pop("derniere_livraison", None)
        return redirect("nouvelle_livraison")

    return render(request, "suivi_livraison.html", contexte_suivi(livraison))