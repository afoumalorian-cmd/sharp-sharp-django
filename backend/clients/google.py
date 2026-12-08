"""Connexion Google par code d’autorisation et identité fournie par UserInfo."""

import base64
import hashlib
import json
import secrets
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.forms import UsernameField
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .identifiants import TelephoneCongolaisField
from .models import ProfilClient


DELAI = 600
SESSION_ETAT = "google_etat"
SESSION_INSCRIPTION = "google_inscription"


def google_configure():
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET and settings.GOOGLE_REDIRECT_URI)


def lire_json(requete):
    with urlopen(requete, timeout=8) as reponse:
        return json.load(reponse)


def identite_google(code, verifier):
    arguments = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "client_secret": settings.GOOGLE_CLIENT_SECRET,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "grant_type": "authorization_code",
        "code": code,
        "code_verifier": verifier,
    }
    jeton = lire_json(Request("https://oauth2.googleapis.com/token", urlencode(arguments).encode()))
    info = lire_json(Request(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={"Authorization": f"Bearer {jeton['access_token']}"},
    ))
    sub, email = info["sub"], info["email"]
    if info.get("email_verified") is not True or not isinstance(sub, str) or not sub or len(sub) > 255:
        raise ValueError("Identité Google invalide.")
    if not isinstance(email, str) or len(email) > 254:
        raise ValueError("Adresse Google invalide.")
    validate_email(email)
    return {"sub": sub, "email": email.lower()}


@never_cache
@require_POST
def commencer(request):
    if not google_configure():
        messages.error(request, "La connexion Google est temporairement indisponible.")
        return redirect("clients:connexion")

    lier = request.POST.get("action") == "lier"
    if lier and not hasattr(request.user, "profil_client"):
        return redirect("clients:connexion")
    if request.user.is_authenticated and not lier:
        messages.info(request, "Déconnectez-vous pour utiliser un autre compte.")
        return redirect("accueil")

    etat = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    request.session[SESSION_ETAT] = {
        "etat": etat, "verifier": verifier, "heure": time.time(),
        "compte": request.user.pk if lier else None,
    }
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    options = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code", "scope": "openid email",
        "state": etat, "code_challenge": challenge, "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return redirect("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(options))


@never_cache
@require_safe
def retour(request):
    etat = request.session.pop(SESSION_ETAT, None)
    if (
        not google_configure() or not etat or time.time() - etat["heure"] > DELAI
        or not constant_time_compare(etat["etat"], request.GET.get("state", ""))
        or not request.GET.get("code") or request.user.pk != etat["compte"]
    ):
        messages.error(request, "La connexion Google a été annulée ou a expiré. Réessayez.")
        return redirect("clients:connexion")

    try:
        identite = identite_google(request.GET["code"], etat["verifier"])
    except (OSError, KeyError, ValueError, TypeError, ValidationError):
        messages.error(request, "Google n’a pas pu confirmer votre identité. Réessayez.")
        return redirect("clients:connexion")

    if etat["compte"] is not None:
        try:
            modifie = ProfilClient.objects.filter(compte=request.user, google_sub__isnull=True).update(
                google_sub=identite["sub"]
            )
        except IntegrityError:
            modifie = False
        if modifie:
            messages.success(request, "Le compte Google a été associé.")
        else:
            messages.error(request, "Ce compte Google ou ce profil possède déjà une association.")
        return redirect("clients:mon_compte")

    profil = ProfilClient.objects.select_related("compte").filter(google_sub=identite["sub"]).first()
    if profil and profil.compte.is_active:
        login(request, profil.compte)
        return redirect("clients:accueil")
    if profil or email_occupe(identite["email"]):
        messages.error(request, "Connectez-vous avec votre mot de passe, puis associez Google dans Mon profil.")
        return redirect("clients:connexion")

    request.session[SESSION_INSCRIPTION] = {**identite, "heure": time.time()}
    return redirect("clients:google_inscription")


def email_occupe(email):
    comptes = get_user_model().objects
    return comptes.filter(email__iexact=email).exists() or comptes.filter(username__iexact=email).exists()


class InscriptionGoogleForm(forms.Form):
    username = UsernameField(
        label="Nom d’utilisateur", max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "username"}),
        validators=list(get_user_model()._meta.get_field("username").validators),
    )
    telephone = TelephoneCongolaisField()


@never_cache
@require_http_methods(["GET", "POST"])
def inscription(request):
    identite = request.session.get(SESSION_INSCRIPTION)
    if request.user.is_authenticated or not identite or time.time() - identite["heure"] > DELAI:
        request.session.pop(SESSION_INSCRIPTION, None)
        return redirect("clients:connexion")

    formulaire = InscriptionGoogleForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and formulaire.is_valid():
        nom = formulaire.cleaned_data["username"]
        comptes = get_user_model().objects
        if comptes.filter(username__iexact=nom).exists():
            formulaire.add_error("username", "Ce nom d’utilisateur est déjà utilisé.")
        elif email_occupe(identite["email"]):
            request.session.pop(SESSION_INSCRIPTION, None)
            messages.error(request, "Connectez-vous à votre compte pour associer Google.")
            return redirect("clients:connexion")
        else:
            try:
                with transaction.atomic():
                    compte = comptes.create_user(username=nom, email=identite["email"])
                    ProfilClient.objects.create(
                        compte=compte, google_sub=identite["sub"],
                        telephone=formulaire.cleaned_data["telephone"],
                    )
            except IntegrityError:
                formulaire.add_error(None, "Ce compte ne peut pas être créé. Vérifiez vos identifiants.")
            else:
                request.session.pop(SESSION_INSCRIPTION, None)
                login(request, compte)
                return redirect("clients:accueil")

    return render(request, "clients/inscription_google.html",
                  {"form": formulaire, "email_google": identite["email"]})
