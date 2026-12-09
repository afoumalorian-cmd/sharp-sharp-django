from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path, reverse_lazy

from backend.clients import views as vues_client
from backend.config.session import etat_session
from backend.livraisons import views, views_livreur
from backend.livraisons.forms import ConnexionLivreurForm


handler403 = "backend.config.erreurs.interdit"

urlpatterns = [
    path("", vues_client.accueil, name="accueil"),
    path("commande/nouvelle/", views.nouvelle_livraison, name="nouvelle_livraison"),
    path("confirmation/", views.confirmation_livraison, name="confirmation_livraison"),
    path("client/", include("backend.clients.urls")),
    path("session/etat/", etat_session, name="etat_session"),
    path("livreur/inscription/", views_livreur.inscription, name="inscription_livreur"),
    path(
        "livreur/connexion/",
        LoginView.as_view(
            template_name="espace_livreur.html",
            authentication_form=ConnexionLivreurForm,
            extra_context={"page_connexion": True},
            next_page=reverse_lazy("mes_courses"),
        ),
        name="connexion_livreur",
    ),
    path(
        "livreur/deconnexion/",
        LogoutView.as_view(next_page=reverse_lazy("connexion_livreur")),
        name="deconnexion_livreur",
    ),
    path("livreur/", views_livreur.mes_courses, name="mes_courses"),
    path("livreur/historique/", views_livreur.historique_livreur, name="historique_livreur"),
    path("livreur/profil/", views_livreur.profil_livreur, name="profil_livreur"),
    path("livreur/profil/portrait/", views_livreur.mon_portrait, name="portrait_profil_livreur"),
    path("livreur/profil/photo/modifier/", views_livreur.modifier_portrait, name="modifier_portrait_livreur"),
    path("livreur/course/<uuid:reference>/", views_livreur.detail_course, name="detail_course_livreur"),
    path(
        "livreur/course/<uuid:reference>/avancer/",
        views_livreur.avancer_course,
        name="avancer_course",
    ),
    path(
        "livreur/course/<uuid:reference>/incident/",
        views_livreur.signaler_incident,
        name="signaler_incident",
    ),
    path("admin/", admin.site.urls),
]