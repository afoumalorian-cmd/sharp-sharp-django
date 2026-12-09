import re
from hmac import compare_digest

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q
from django.db.models.functions import Coalesce
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.timesince import timesince
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .code_remise import code_pour_livraison
from .detail import afficher_detail
from .forms import (
    FiltresHistoriqueLivreurForm, InscriptionLivreurForm, PortraitLivreurForm, ProfilLivreurForm,
)
from .models import EvaluationCommande, Livraison, Livreur
from .portraits import prochaine_modification, remplacer_portrait, reponse_portrait


MAX_TENTATIVES = 5

ETAPES_SUIVANTES = {
    Livraison.Statut.AFFECTEE: (
        Livraison.Statut.RECUPEREE,
        "Confirmer la récupération",
    ),
    Livraison.Statut.RECUPEREE: (
        Livraison.Statut.EN_LIVRAISON,
        "Démarrer la livraison",
    ),
    Livraison.Statut.EN_LIVRAISON: (
        Livraison.Statut.LIVREE,
        "Confirmer la remise",
    ),
    Livraison.Statut.RETOUR: (
        Livraison.Statut.RETOURNEE,
        "Confirmer le retour du colis",
    ),
}


@never_cache
@require_http_methods(["GET", "POST"])
def inscription(request):
    if hasattr(request.user, "profil_livreur"):
        return redirect("mes_courses")
    compte_existant = hasattr(request.user, "profil_client")
    classe_formulaire = ProfilLivreurForm if compte_existant else InscriptionLivreurForm
    form = classe_formulaire(request.POST, request.FILES) if request.method == "POST" else classe_formulaire()
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            compte = request.user if compte_existant else form.save()
            Livreur.objects.get_or_create(
                compte=compte, defaults={
                    "nom": form.cleaned_data["nom"],
                    "telephone": form.cleaned_data["telephone"],
                    "photo": form.cleaned_data["photo"] or "",
                    "photo_modifiee_le": timezone.now() if form.cleaned_data["photo"] else None,
                },
            )
        if not compte_existant:
            login(request, compte)
        return redirect("mes_courses")
    return render(request, "clients/authentification.html", {
        "form": form, "livreur": True, "compte_existant": compte_existant,
    })


LIBELLES_MOTO = {
    Livraison.Statut.AFFECTEE: "Confirmer la prise en charge du passager",
    Livraison.Statut.RECUPEREE: "Démarrer la course",
    Livraison.Statut.EN_LIVRAISON: "Terminer la course",
}


def livreur_du_compte(utilisateur):
    livreur = getattr(utilisateur, "profil_livreur", None)
    if livreur is None:
        raise PermissionDenied("Ce compte n’est associé à aucun livreur.")
    return livreur


def courses_du_livreur(utilisateur):
    return Livraison.objects.filter(livreur=livreur_du_compte(utilisateur))


@never_cache
@login_required(login_url="connexion_livreur")
@require_safe
def profil_livreur(request):
    livreur = livreur_du_compte(request.user)
    aujourd_hui = timezone.localdate()
    anciennete = None
    if livreur.date_entree is not None:
        if livreur.date_entree < aujourd_hui:
            anciennete = timesince(livreur.date_entree, aujourd_hui)
        elif livreur.date_entree == aujourd_hui:
            anciennete = "Moins d’un jour"
    renouvelable_le = prochaine_modification(livreur)
    photo_bloquee = renouvelable_le is not None and renouvelable_le > timezone.now()
    return render(request, "profil_livreur.html", {
        "livreur": livreur,
        "anciennete": anciennete,
        "renouvelable_le": renouvelable_le if photo_bloquee else None,
        "formulaire_photo": None if photo_bloquee else PortraitLivreurForm(),
    })


@never_cache
@login_required(login_url="connexion_livreur")
@require_safe
def mon_portrait(request):
    return reponse_portrait(livreur_du_compte(request.user))


@never_cache
@login_required(login_url="connexion_livreur")
@require_POST
def modifier_portrait(request):
    livreur = livreur_du_compte(request.user)
    renouvelable_le = prochaine_modification(livreur)
    if renouvelable_le and renouvelable_le > timezone.now():
        messages.error(request, "Vous pourrez changer votre photo à la date indiquée sur votre profil.")
        return redirect("profil_livreur")

    formulaire = PortraitLivreurForm(request.POST, request.FILES)
    if not formulaire.is_valid():
        for erreur in formulaire.errors.get("photo", ()):
            messages.error(request, erreur)
    elif remplacer_portrait(livreur, formulaire.cleaned_data["photo"]):
        messages.success(request, "Votre photo de profil a été enregistrée.")
    else:
        messages.error(request, "Un changement de photo est déjà enregistré pour cette période.")
    return redirect("profil_livreur")


@never_cache
@login_required(login_url="connexion_livreur")
@require_safe
def mes_courses(request):
    livraisons = courses_du_livreur(request.user).order_by("-creee_le", "-pk")
    page = Paginator(livraisons, 10).get_page(request.GET.get("page"))
    return render(request, "espace_livreur.html", {"page": page})


def actions_de_la_course(livraison):
    remise = livraison.statut == Livraison.Statut.EN_LIVRAISON
    remise_bloquee = remise and livraison.tentatives_code_remise >= MAX_TENTATIVES
    planifiee = (
        livraison.statut == Livraison.Statut.AFFECTEE
        and livraison.prevue_pour
        and livraison.prevue_pour > timezone.now()
    )
    etape = ETAPES_SUIVANTES.get(livraison.statut)
    action = None
    if etape and not planifiee and not remise_bloquee:
        action = etape[1]
        if livraison.service == Livraison.Service.MOTO:
            action = LIBELLES_MOTO.get(livraison.statut, action)
    incident = livraison.statut == Livraison.Statut.INCIDENT
    if not (action or remise or planifiee or incident):
        return None
    return {
        "action": action,
        "planifiee": planifiee,
        "remise": remise,
        "remise_bloquee": remise_bloquee,
        "incident": incident,
        "motifs_incident": Livraison.MotifIncident.choices,
    }


@never_cache
@login_required(login_url="connexion_livreur")
@require_safe
def historique_livreur(request):
    courses = courses_du_livreur(request.user).order_by("-creee_le", "-pk")
    filtres = FiltresHistoriqueLivreurForm(request.GET)
    if filtres.is_valid():
        service = filtres.cleaned_data["service"]
        prise_en_charge = filtres.cleaned_data["prise_en_charge"]
        if service:
            courses = courses.filter(service=service)
        if prise_en_charge:
            courses = courses.filter(prevue_pour__isnull=prise_en_charge == "maintenant")

    page = Paginator(courses, 10).get_page(request.GET.get("page"))
    return render(request, "historique_livreur.html", {
        "page": page, "filtres": filtres,
    })


@never_cache
@login_required(login_url="connexion_livreur")
@require_http_methods(["GET", "HEAD", "POST"])
def detail_course(request, reference):
    livraison = get_object_or_404(
        courses_du_livreur(request.user).select_related("client", "livreur"), reference=reference,
    )
    return afficher_detail(
        request, livraison, auteur=EvaluationCommande.Auteur.LIVREUR, template="detail_course_livreur.html",
        actions_course=actions_de_la_course(livraison),
    )


def retour_action_livreur(request, reference):
    if request.POST.get("depuis_detail") == "1":
        return redirect("detail_course_livreur", reference=reference)
    return redirect("mes_courses")


@never_cache
@login_required(login_url="connexion_livreur")
@require_POST
def avancer_course(request, reference):
    courses = courses_du_livreur(request.user).filter(reference=reference)
    if not courses.exists():
        raise Http404("Course introuvable.")

    statut_attendu = request.POST.get("statut_attendu")
    etape = ETAPES_SUIVANTES.get(statut_attendu)
    if etape is None:
        messages.warning(request, "Cette action n’est plus disponible.")
        return retour_action_livreur(request, reference)

    # Vérifie le statut et l’affectation au moment de l’écriture.
    course = courses.filter(statut=statut_attendu)
    if statut_attendu == Livraison.Statut.AFFECTEE:
        course = course.filter(Q(prevue_pour__isnull=True) | Q(prevue_pour__lte=timezone.now()))

    if statut_attendu == Livraison.Statut.EN_LIVRAISON:
        code_saisi = request.POST.get("code_remise", "").strip()
        if not re.fullmatch(r"[0-9]{6}", code_saisi):
            messages.warning(request, "Saisis le code de remise à six chiffres.")
            return retour_action_livreur(request, reference)

        course = course.filter(tentatives_code_remise__lt=MAX_TENTATIVES)

        if not compare_digest(code_saisi, code_pour_livraison(reference)):
            # Les quatre premières erreurs incrémentent le compteur.
            tentative_comptee = course.filter(
                tentatives_code_remise__lt=MAX_TENTATIVES - 1,
            ).update(
                tentatives_code_remise=F("tentatives_code_remise") + 1,
            )

            if tentative_comptee:
                messages.error(request, "Code de remise incorrect.")
                return retour_action_livreur(request, reference)

            # La cinquième erreur déclenche automatiquement un incident.
            incident_declenche = course.filter(
                tentatives_code_remise=MAX_TENTATIVES - 1,
            ).update(
                tentatives_code_remise=MAX_TENTATIVES,
                statut=Livraison.Statut.INCIDENT,
                motif_incident=Livraison.MotifIncident.CODE_INCORRECT,
                incident_signale_le=timezone.now(),
            )

            if incident_declenche:
                messages.error(
                    request,
                    "Cinq codes incorrects. Un incident a été signalé "
                    "automatiquement à l’équipe Sharp Sharp.",
                )
            else:
                messages.warning(
                    request,
                    "La course a changé ou la validation est bloquée.",
                )

            return retour_action_livreur(request, reference)

    # Enregistrer l’heure réelle dans la même écriture que la transition.
    changements = {"statut": etape[0]}
    if etape[0] == Livraison.Statut.RECUPEREE:
        changements["prise_en_charge_le"] = Coalesce("prise_en_charge_le", timezone.now())
    elif etape[0] == Livraison.Statut.LIVREE:
        changements["remise_le"] = Coalesce("remise_le", timezone.now())

    if course.update(**changements):
        messages.success(request, "Le statut de la course a été mis à jour.")
    else:
        messages.warning(request, "La course a changé ou la validation est bloquée.")

    return retour_action_livreur(request, reference)


@never_cache
@login_required(login_url="connexion_livreur")
@require_POST
def signaler_incident(request, reference):
    courses = courses_du_livreur(request.user).filter(reference=reference)
    if not courses.exists():
        raise Http404("Course introuvable.")

    motif = request.POST.get("motif")
    if motif not in Livraison.MotifIncident.values:
        messages.error(request, "Sélectionne un motif d’incident.")
        return retour_action_livreur(request, reference)

    # L’affectation et le statut sont vérifiés au moment de l’écriture.
    if courses.filter(statut=Livraison.Statut.EN_LIVRAISON).update(
        statut=Livraison.Statut.INCIDENT,
        motif_incident=motif,
        incident_signale_le=timezone.now(),
    ):
        messages.success(
            request,
            "Incident signalé. L’équipe Sharp Sharp va traiter la course.",
        )
    else:
        messages.warning(request, "La course a changé. Vérifie son statut actuel.")

    return retour_action_livreur(request, reference)