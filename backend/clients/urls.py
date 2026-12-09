from django.contrib.auth.views import LogoutView
from django.urls import path, reverse_lazy

from . import google, views


app_name = "clients"

urlpatterns = [
    path("", views.accueil_client, name="accueil"),
    path("inscription/", views.inscription, name="inscription"),
    path("google/", google.commencer, name="google_commencer"),
    path("google/retour/", google.retour, name="google_retour"),
    path("google/inscription/", google.inscription, name="google_inscription"),
    # Historique des commandes du compte connecté.
    path("commandes/", views.mes_commandes, name="mes_commandes"),
    path("commandes/<uuid:reference>/", views.detail_commande, name="detail_commande"),
    path("commandes/<uuid:reference>/portrait/", views.portrait_livreur, name="portrait_livreur"),
    # Page du compte client connecté.
    path("compte/", views.mon_compte, name="mon_compte"),
    path("compte/modifier/", views.modifier_profil, name="modifier_profil"),
    path("compte/mot-de-passe/", views.ChangerMotDePasse.as_view(), name="mot_de_passe"),
    path(
        "connexion/",
        views.ConnexionClient.as_view(),
        name="connexion",
    ),
    path(
        "deconnexion/",
        LogoutView.as_view(next_page=reverse_lazy("accueil")),
        name="deconnexion",
    ),
]