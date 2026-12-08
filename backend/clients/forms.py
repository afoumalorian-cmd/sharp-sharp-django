from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q

from .identifiants import ConnexionParIdentifiantForm


class ConnexionClientForm(ConnexionParIdentifiantForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)

        if not hasattr(user, "profil_client"):
            raise forms.ValidationError(
                "Ce compte ne dispose pas d’un espace client.",
                code="profil_client_absent",
            )


class CoordonneesClientForm(forms.ModelForm):
    class Meta:
        model = get_user_model()
        fields = ("first_name", "last_name", "email")
        labels = {"first_name": "Prénom", "last_name": "Nom de famille", "email": "Adresse e-mail"}
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
        }

    def clean_email(self):
        email = self.cleaned_data["email"]
        if email and email.casefold() != self.instance.email.casefold():
            comptes = self._meta.model.objects.exclude(pk=self.instance.pk)
            if comptes.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
                raise forms.ValidationError("Cette adresse e-mail est déjà utilisée.", code="email_deja_utilise")
        return email

    def save(self, commit=True):
        compte = super().save(commit=False)
        # Évite de réécrire un mot de passe ou des permissions modifiés en parallèle.
        if commit and self.changed_data:
            compte.save(update_fields=self.changed_data)
        return compte