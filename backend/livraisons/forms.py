from django import forms
from django.utils import timezone

from backend.clients.identifiants import ConnexionParIdentifiantForm, InscriptionForm, TelephoneCongolaisField

from .models import Livraison
from .portraits import FichierPortrait


SERVICES_COMMANDABLES = (
    Livraison.Service.COLIS, Livraison.Service.ACHATS, Livraison.Service.MOTO,
)


class ConnexionLivreurForm(ConnexionParIdentifiantForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not hasattr(user, "profil_livreur"):
            raise forms.ValidationError(
                "Ce compte n’est pas inscrit comme livreur. Ouvrez l’espace client "
                "ou créez un compte livreur.",
                code="profil_livreur_absent",
            )


class InscriptionLivreurForm(InscriptionForm):
    nom = forms.CharField(label="Nom complet", max_length=120,
                          widget=forms.TextInput(attrs={"autocomplete": "name"}))

    photo = FichierPortrait(required=False)
    field_order = ("nom", "username", "email", "telephone", "photo", "password1", "password2")


class ProfilLivreurForm(forms.Form):
    nom = forms.CharField(label="Nom complet", max_length=120,
                          widget=forms.TextInput(attrs={"autocomplete": "name"}))
    telephone = TelephoneCongolaisField()
    photo = FichierPortrait(required=False)


class PortraitLivreurForm(forms.Form):
    photo = FichierPortrait()


class FiltresHistoriqueLivreurForm(forms.Form):
    service = forms.ChoiceField(
        label="Service", required=False,
        choices=[("", "Tous les services"), *Livraison.Service.choices],
    )
    prise_en_charge = forms.ChoiceField(
        label="Prise en charge", required=False,
        choices=(("", "Tous les modes"), ("maintenant", "Maintenant"), ("planifiee", "Planifiée")),
    )


class LivraisonForm(forms.ModelForm):
    moment = forms.ChoiceField(
        label="Quand ?", required=False, initial="maintenant", widget=forms.RadioSelect,
        choices=(("maintenant", "Maintenant"), ("plus_tard", "Planifier")),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["service"].choices = [(service.value, service.label) for service in SERVICES_COMMANDABLES]
        self.fields["telephone"].label = "Téléphone du destinataire"
        if self.is_bound and self.data.get(self.add_prefix("service")) == Livraison.Service.MOTO:
            # Ignorer aussi les coordonnées envoyées par un formulaire ancien.
            self.data = self.data.copy()
            for champ in ("nom_contact", "telephone"):
                self.data[self.add_prefix(champ)] = ""
        self.fields["mode_paiement"].choices = [*Livraison.Paiement.choices, ("", "À préciser")]
        # Le quartier est obligatoire, y compris si le point est indiqué par GPS.
        self.fields["quartier_depart"].required = True
        self.fields["quartier_arrivee"].required = True
        # Pour préciser le point, accepter une adresse textuelle ou deux coordonnées.
        self.fields["depart"].required = False
        self.fields["arrivee"].required = False
        self.fields["prevue_pour"].widget.attrs["min"] = timezone.localtime().strftime("%Y-%m-%dT%H:%M")

    def clean(self):
        donnees = super().clean()
        for adresse in ("depart", "arrivee"):
            lat, lon = (f"latitude_{adresse}", f"longitude_{adresse}")
            if lat in self.errors or lon in self.errors:
                continue
            latitude, longitude = donnees.get(lat), donnees.get(lon)
            if (latitude is None) != (longitude is None):
                self.add_error(lat, "La position GPS est incomplète. Reprenez la position ou retirez-la.")
            elif not donnees.get(adresse) and adresse not in self.errors:
                if latitude is not None:
                    donnees[adresse] = "Position GPS"
                else:
                    self.add_error(adresse, "Saisissez une adresse ou utilisez votre position GPS.")
        service = donnees.get("service")
        if service in (Livraison.Service.COLIS, Livraison.Service.ACHATS):
            if not donnees.get("telephone") and not self.has_error("telephone"):
                self.add_error("telephone", forms.ValidationError("Indiquez le téléphone du destinataire.", code="required"))
        if service == Livraison.Service.ACHATS and not donnees.get("instructions"):
            self.add_error("instructions", "Indiquez les articles à acheter.")
        if service != Livraison.Service.COLIS:
            donnees["categorie_colis"] = ""
        if donnees.get("moment") == "plus_tard":
            prevue = donnees.get("prevue_pour")
            if prevue is None and not self.has_error("prevue_pour"):
                self.add_error("prevue_pour", "Choisissez une date et une heure.")
            elif prevue is not None and prevue <= timezone.now():
                self.add_error("prevue_pour", "Choisissez une date et une heure à venir.")
        else:
            donnees["prevue_pour"] = None
        return donnees

    class Meta:
        model = Livraison
        fields = (
            "service", "depart", "quartier_depart", "repere_depart",
            "arrivee", "quartier_arrivee", "repere_arrivee", "categorie_colis",
            "instructions", "nom_contact", "telephone", "prevue_pour", "mode_paiement",
            "latitude_depart", "longitude_depart", "latitude_arrivee", "longitude_arrivee",
        )
        labels = {
            "depart": "Rue, numéro ou lieu de départ", "arrivee": "Rue, numéro ou destination",
            "instructions": "Note pour le livreur (facultative)",
            "quartier_depart": "Quartier de départ (obligatoire)", "quartier_arrivee": "Quartier d’arrivée (obligatoire)",
            "repere_depart": "Repère (facultatif)", "repere_arrivee": "Repère (facultatif)",
            "nom_contact": "Nom du contact (facultatif)",
            "categorie_colis": "Type de contenu (facultatif)",
            "prevue_pour": "Date et heure souhaitées",
        }
        widgets = {
            "latitude_depart": forms.HiddenInput,
            "longitude_depart": forms.HiddenInput,
            "latitude_arrivee": forms.HiddenInput,
            "longitude_arrivee": forms.HiddenInput,
            "instructions": forms.Textarea(attrs={"rows": 3}),
            "mode_paiement": forms.RadioSelect,
            "prevue_pour": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
            "quartier_depart": forms.TextInput(attrs={"list": "quartiers-brazzaville"}),
            "quartier_arrivee": forms.TextInput(attrs={"list": "quartiers-brazzaville"}),
            "depart": forms.TextInput(
                attrs={"placeholder": "Ex. Bacongo, entrée du marché Total"}
            ),
            "arrivee": forms.TextInput(
                attrs={"placeholder": "Ex. Poto-Poto, près de la pharmacie"}
            ),
            "telephone": forms.TextInput(
                attrs={
                    "type": "tel",
                    "placeholder": "+242 06 000 00 00",
                }
            ),
        }