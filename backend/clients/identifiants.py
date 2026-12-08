import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError


class TelephoneCongolaisField(forms.CharField):
    def __init__(self):
        super().__init__(
            label="Téléphone congolais",
            max_length=30,
            widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel",
                                         "placeholder": "+242 06 100 00 00"}),
        )

    def clean(self, value):
        numero = re.sub(r"[ .-]", "", super().clean(value))
        if numero.startswith("00242"):
            numero = "+" + numero[2:]
        if numero.startswith("+242"):
            numero = numero[4:]
        if not re.fullmatch(r"[0-9]{9}", numero):
            raise ValidationError("Saisissez un numéro du Congo-Brazzaville (+242 et neuf chiffres).")
        return f"+242{numero}"


class ConnexionParIdentifiantForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": (
            "Aucun compte ne correspond à ces identifiants. "
            "Vérifiez votre identifiant et votre mot de passe, ou créez un compte."
        ),
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Nom d’utilisateur ou e-mail"

    def clean(self):
        identifiant = self.cleaned_data.get("username", "")
        if "@" in identifiant:
            utilisateurs = get_user_model()._default_manager
            # Les anciens comptes peuvent avoir une adresse e-mail comme identifiant.
            if not utilisateurs.filter(username__iexact=identifiant).exists():
                noms = list(utilisateurs.filter(email__iexact=identifiant)
                            .values_list("username", flat=True)[:2])
            else:
                noms = list(utilisateurs.filter(username__iexact=identifiant)
                            .values_list("username", flat=True)[:2])
            if len(noms) == 1:
                self.cleaned_data["username"] = noms[0]
        return super().clean()


class InscriptionForm(UserCreationForm):
    email = forms.EmailField(label="Adresse e-mail", widget=forms.EmailInput(
        attrs={"autocomplete": "email"},
    ))
    telephone = TelephoneCongolaisField()

    class Meta(UserCreationForm.Meta):
        fields = ("username", "email", "telephone")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        comptes = get_user_model().objects
        if comptes.filter(email__iexact=email).exists() or comptes.filter(username__iexact=email).exists():
            raise ValidationError("Cette adresse est déjà utilisée. Connectez-vous à votre compte.")
        return email
