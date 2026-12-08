from django.shortcuts import render
from django.urls import reverse


def interdit(request, exception):
    return render(request, "403.html", status=403)


def csrf(request, reason=""):
    page_livreur = request.path_info.startswith(reverse("mes_courses"))
    reprise = None
    if request.user.is_authenticated:
        reprise = reverse("mes_courses" if page_livreur else "clients:accueil")
    return render(request, "403.html", {
        "csrf_expire": True, "page_livreur": page_livreur, "reprise": reprise,
    }, status=403)
