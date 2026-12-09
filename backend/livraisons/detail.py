from django import forms
from django.contrib import messages
from django.db.models import Avg, Count
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render

from .models import EvaluationCommande, Livraison
from .suivi import contexte_suivi


class EvaluationForm(forms.Form):
    note = forms.TypedChoiceField(
        label="Votre note",
        choices=[(note, f"{note} sur 5") for note in range(1, 6)],
        coerce=int,
        widget=forms.RadioSelect,
    )
    commentaire = forms.CharField(
        label="Commentaire confidentiel (facultatif)",
        help_text="Seule l’administration Sharp Sharp pourra lire votre commentaire.",
        max_length=1000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Décrivez votre expérience…"}),
    )


def afficher_detail(request, livraison, *, auteur, template, actions_course=None):
    cote_client = auteur == EvaluationCommande.Auteur.CLIENT
    contexte = contexte_suivi(livraison, avec_code=cote_client)
    contexte["cote_client"] = cote_client
    contexte["cote_livreur"] = not cote_client
    contexte["actions_course"] = actions_course
    if cote_client and livraison.livreur_id:
        contexte["partenaire"] = livraison.livreur.nom
        contexte["score"] = EvaluationCommande.objects.filter(
            livreur_id=livraison.livreur_id, auteur=EvaluationCommande.Auteur.CLIENT,
        ).aggregate(moyenne=Avg("note"), nombre=Count("pk"))
    elif not cote_client and livraison.client_id:
        contexte["partenaire"] = livraison.client.get_full_name() or "Client Sharp Sharp"
        contexte["score"] = EvaluationCommande.objects.filter(
            client_id=livraison.client_id, auteur=EvaluationCommande.Auteur.LIVREUR,
        ).aggregate(moyenne=Avg("note"), nombre=Count("pk"))

    peut_noter = (
        livraison.statut == Livraison.Statut.LIVREE
        and livraison.livreur_id is not None
        and livraison.client_id is not None
        and livraison.client_id != livraison.livreur.compte_id
    )
    if request.method == "POST" and not peut_noter:
        return HttpResponseForbidden("Cette commande ne peut pas être évaluée.")
    if peut_noter:
        note = livraison.evaluations.filter(auteur=auteur).values_list("note", flat=True).first()
        if note is not None:
            contexte["note_envoyee"] = note
            if request.method == "POST":
                return redirect(request.path)
        else:
            formulaire = EvaluationForm(request.POST if request.method == "POST" else None)
            if request.method == "POST" and formulaire.is_valid():
                EvaluationCommande.objects.get_or_create(
                    commande=livraison, auteur=auteur,
                    defaults={
                        "client_id": livraison.client_id,
                        "livreur_id": livraison.livreur_id,
                        "note": formulaire.cleaned_data["note"],
                        "commentaire": formulaire.cleaned_data["commentaire"],
                    },
                )
                messages.success(request, "Votre évaluation a été enregistrée.")
                return redirect(request.path)
            contexte["formulaire_evaluation"] = formulaire
    return render(request, template, contexte)
