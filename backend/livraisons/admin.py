from django import forms
from django.contrib import admin, messages
from django.utils import timezone

from .models import EvaluationCommande, Livraison, Livreur
from .portraits import FichierPortrait


class LivreurAdminForm(forms.ModelForm):
    photo = FichierPortrait(required=False)

    class Meta:
        model = Livreur
        fields = "__all__"

    def save(self, commit=True):
        if "photo" in self.changed_data:
            self.instance.photo_modifiee_le = timezone.now()
        return super().save(commit=commit)


@admin.register(Livreur)
class LivreurAdmin(admin.ModelAdmin):
    form = LivreurAdminForm
    list_display = ("nom", "numero_equipement", "date_entree")
    search_fields = ("nom", "telephone")
    readonly_fields = ("numero_equipement",)

    @admin.display(description="Numéro d’équipement", ordering="pk")
    def numero_equipement(self, livreur):
        return livreur.numero_equipement if livreur else None


@admin.register(EvaluationCommande)
class EvaluationCommandeAdmin(admin.ModelAdmin):
    list_display = ("commande", "auteur", "note", "livreur", "client", "creee_le")
    list_filter = ("auteur", "note")
    list_select_related = ("commande", "livreur", "client")
    readonly_fields = ("commande", "auteur", "note", "commentaire", "livreur", "client", "creee_le")

    def has_add_permission(self, request):
        return False


@admin.register(Livraison)
class LivraisonAdmin(admin.ModelAdmin):

    # Colonnes affichées dans la liste des livraisons.
    list_display = (
        "numero_reference",
        "reference",
        "service",
        "depart",
        "arrivee",
        "statut",
        "livreur",
        "prix_fcfa",
        "mode_paiement",
        "creee_le",
        "prevue_pour",
    )

    # Filtres disponibles dans l'administration.
    list_filter = (
        "statut",
        "motif_incident",
        "service",
        "creee_le",
    )

    search_fields = (
        "reference",
        "depart",
        "arrivee",
    )

    ordering = ("-creee_le",)
    list_select_related = ("livreur",)
    autocomplete_fields = ("livreur",)

    # Actions de traitement des incidents.
    actions = (
        "relancer_livraison",
        "demander_retour",
    )

    # Champs consultables en lecture seule.
    readonly_fields = (
        "reference",
        "service",
        "depart",
        "arrivee",
        "telephone",
        "nom_contact",
        "latitude_depart",
        "longitude_depart",
        "latitude_arrivee",
        "longitude_arrivee",
        "quartier_depart",
        "quartier_arrivee",
        "repere_depart",
        "repere_arrivee",
        "categorie_colis",
        "prevue_pour",
        "instructions",
        "prix_fcfa",
        "creee_le",
        "motif_incident",
        "incident_signale_le",
        "prise_en_charge_le",
        "remise_le",
    )

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.service in (Livraison.Service.ACHATS, Livraison.Service.MOTO):
            return tuple(champ for champ in self.readonly_fields if champ != "prix_fcfa")
        return self.readonly_fields

    def get_search_results(self, request, queryset, search_term):
        if search_term.upper().startswith("SS-"):
            numero = search_term[3:]
            if numero.isascii() and numero.isdecimal() and len(numero) <= 19:
                return queryset.filter(pk=int(numero)), False
        return super().get_search_results(request, queryset, search_term)

    def has_add_permission(self, request):
        """Les commandes sont créées depuis l'espace client."""
        return False

    @admin.action(
        description="Relancer la livraison après un incident",
        permissions=["change"],
    )
    def relancer_livraison(self, request, queryset):
        """Relance les courses ayant fait l'objet d'un signalement."""
        nombre = queryset.filter(
            statut=Livraison.Statut.INCIDENT
        ).update(
            statut=Livraison.Statut.EN_LIVRAISON,
            tentatives_code_remise=0,
        )

        self.message_user(
            request,
            f"Courses relancées : {nombre}.",
            messages.INFO,
        )

    @admin.action(
        description="Demander le retour du colis",
        permissions=["change"],
    )
    def demander_retour(self, request, queryset):
        """Demande au livreur de retourner les colis concernés."""
        nombre = queryset.filter(
            statut=Livraison.Statut.INCIDENT
        ).update(
            statut=Livraison.Statut.RETOUR,
        )

        self.message_user(
            request,
            f"Retours demandés : {nombre}.",
            messages.INFO,
        )