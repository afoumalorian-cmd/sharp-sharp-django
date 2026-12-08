from math import ceil
from time import time
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import logout
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.cache import add_never_cache_headers
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods


DERNIERE_ACTIVITE = "derniere_activite"


class SessionInactiveMiddleware:
    """Ferme une session inactive avant que la requête atteigne une vue privée."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info.startswith(reverse("admin:index")):
            return self.get_response(request)

        maintenant = time()
        url_etat = reverse("etat_session")
        sonde = request.path_info == url_etat and request.method == "GET"
        if request.user.is_authenticated:
            derniere = request.session.get(DERNIERE_ACTIVITE, maintenant)
            delai = settings.DUREE_INACTIVITE_SESSION
            request.secondes_session = max(0, ceil(delai - (maintenant - derniere)))
            if maintenant - derniere >= delai:
                logout(request)
                if request.path_info == url_etat:
                    reponse = JsonResponse({"expiree": True}, status=401)
                else:
                    connexion = "connexion_livreur" if request.path_info.startswith(reverse("mes_courses")) else "clients:connexion"
                    parametres = {"session": "expiree"}
                    if request.method == "GET":
                        parametres["next"] = request.get_full_path()
                    reponse = redirect(f"{reverse(connexion)}?{urlencode(parametres)}")
                add_never_cache_headers(reponse)
                return reponse

        reponse = self.get_response(request)
        # Le contrôle automatique de l’expiration ne prolonge jamais la session.
        if not sonde and reponse.status_code < 400 and request.user.is_authenticated:
            request.session[DERNIERE_ACTIVITE] = maintenant
        return reponse


@never_cache
@require_http_methods(["GET", "POST"])
def etat_session(request):
    if not request.user.is_authenticated:
        return JsonResponse({"expiree": True}, status=401)
    if request.method == "POST":
        return JsonResponse({"secondes": settings.DUREE_INACTIVITE_SESSION})
    return JsonResponse({"secondes": request.secondes_session})
