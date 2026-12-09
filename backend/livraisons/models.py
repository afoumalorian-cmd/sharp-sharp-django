import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.conf import settings
from django.utils import timezone


class Livreur(models.Model):
    nom = models.CharField("Nom complet", max_length=120)
    photo = models.ImageField("Photo de profil", upload_to="portraits/", blank=True)
    photo_modifiee_le = models.DateTimeField("Dernier changement de photo", null=True, blank=True, editable=False)
    telephone = models.CharField("téléphone", max_length=13, blank=True)
    date_entree = models.DateField("Date d’entrée", default=timezone.localdate, null=True, blank=True)
    compte = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="Compte de connexion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="profil_livreur",
    )

    class Meta:
        ordering = ["nom"]

    @property
    def numero_equipement(self):
        """Le numéro imprimé dérive de l’identifiant permanent du livreur."""
        if self.pk is None:
            return None
        return f"LIV-{self.pk:06d}"

    def __str__(self):
        return self.nom


class Livraison(models.Model):
    class Service(models.TextChoices):
        COLIS = "colis", "Colis"
        DOCUMENTS = "documents", "Documents (colis)"
        ACHATS = "achats", "Achats express"
        MOTO = "moto", "Course à moto"

    class Statut(models.TextChoices):
        RECUE = "recue", "Commande reçue"
        AFFECTEE = "affectee", "Livreur affecté"
        RECUPEREE = "recuperee", "Colis récupéré"
        EN_LIVRAISON = "en_livraison", "En livraison"
        LIVREE = "livree", "Livrée"
        ANNULEE = "annulee", "Annulée"
        INCIDENT = "incident", "Incident signalé"
        RETOUR = "retour", "Retour à effectuer"
        RETOURNEE = "retournee", "Retournée"

    class Paiement(models.TextChoices):
        ESPECES = "especes", "Espèces"
        MOBILE = "mobile", "Mobile Money"

    class CategorieColis(models.TextChoices):
        DOCUMENTS = "documents", "Documents"
        VETEMENTS = "vetements", "Vêtements"
        NOURRITURE = "nourriture", "Nourriture"
        AUTRE = "autre", "Autre colis"

    class MotifIncident(models.TextChoices):
        ABSENT = "destinataire_absent", "Destinataire absent"
        ADRESSE = "adresse_introuvable", "Adresse introuvable"
        CODE_INCORRECT = "code_incorrect", "Code de livraison incorrect"

    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    service = models.CharField(max_length=12, choices=Service.choices)
    depart = models.CharField("Quartier et repère de départ", max_length=180)
    arrivee = models.CharField("Quartier et repère d’arrivée", max_length=180)
    quartier_depart = models.CharField("quartier de départ", max_length=80, blank=True)
    quartier_arrivee = models.CharField("quartier d’arrivée", max_length=80, blank=True)
    repere_depart = models.CharField("repère de départ", max_length=140, blank=True)
    repere_arrivee = models.CharField("repère d’arrivée", max_length=140, blank=True)
    latitude_depart = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude_depart = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    latitude_arrivee = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude_arrivee = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    nom_contact = models.CharField("nom du contact", max_length=120, blank=True)
    categorie_colis = models.CharField(
        "catégorie du colis", max_length=12, choices=CategorieColis.choices, blank=True,
    )
    prevue_pour = models.DateTimeField("prise en charge souhaitée", null=True, blank=True)
    telephone = models.CharField(
        "Téléphone du destinataire",
        max_length=24,
        blank=True,
        validators=[
            RegexValidator(
                r"\A(?:\+242[ .-]*)?(?:[0-9][ .-]*){8}[0-9]\Z",
                "Saisissez 9 chiffres, précédés de +242 si nécessaire.",
            )
        ],
    )
    instructions = models.TextField("Précisions", blank=True, max_length=1000)
    prix_fcfa = models.PositiveIntegerField("Prix en FCFA")
    mode_paiement = models.CharField("Mode de paiement", max_length=12, choices=Paiement.choices, blank=True)
    creee_le = models.DateTimeField("Créée le", auto_now_add=True)
    prise_en_charge_le = models.DateTimeField("Prise en charge réelle", null=True, blank=True, editable=False)
    remise_le = models.DateTimeField("Remise ou fin réelle", null=True, blank=True, editable=False)
    statut = models.CharField(
        max_length=16,
        choices=Statut.choices,
        default=Statut.RECUE,
    )
    tentatives_code_remise = models.PositiveSmallIntegerField(
    "Tentatives de code de remise",
    default=0,
    editable=False,
    )

    motif_incident = models.CharField(
        max_length=50,
        choices=MotifIncident.choices,
        blank=True,
        editable=False,
    )
    incident_signale_le = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    # Une commande peut être enregistrée avant qu’un livreur soit disponible.
    # PROTECT conserve le lien avec le livreur dans les commandes existantes.
    livreur = models.ForeignKey(
        Livreur,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="livraisons",
    )
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="livraisons_client",
        verbose_name="client",
    )

    class Meta:
        verbose_name = "livraison"
        verbose_name_plural = "livraisons"

    def __str__(self):
        return str(self.reference)

    @property
    def adresse_depart(self):
        return ", ".join(partie for partie in (self.depart, self.quartier_depart, self.repere_depart) if partie)

    @property
    def adresse_arrivee(self):
        return ", ".join(partie for partie in (self.arrivee, self.quartier_arrivee, self.repere_arrivee) if partie)

    @property
    def carte_depart(self):
        return self._lien_carte(self.latitude_depart, self.longitude_depart)

    @property
    def carte_arrivee(self):
        return self._lien_carte(self.latitude_arrivee, self.longitude_arrivee)

    @staticmethod
    def _lien_carte(latitude, longitude):
        if latitude is None or longitude is None:
            return ""
        return (
            f"https://www.openstreetmap.org/?mlat={latitude}&mlon={longitude}"
            f"#map=18/{latitude}/{longitude}"
        )

    @property
    def numero_reference(self):
        return f"SS-{self.pk:06d}" if self.pk is not None else ""

    @property
    def libelle_statut(self):
        if self.service == self.Service.MOTO:
            return {
                self.Statut.AFFECTEE: "Pilote affecté",
                self.Statut.RECUPEREE: "Passager pris en charge",
                self.Statut.EN_LIVRAISON: "Course en cours",
                self.Statut.LIVREE: "Course terminée",
            }.get(self.statut, self.get_statut_display())
        return self.get_statut_display()

    def clean(self):
        super().clean()

        statuts_avec_incident = {
            self.Statut.INCIDENT,
            self.Statut.RETOUR,
            self.Statut.RETOURNEE,
        }
        if self.statut in statuts_avec_incident and not self.motif_incident:
            raise ValidationError({
                "statut": "Cette course doit d’abord faire l’objet d’un signalement."
            })

        # L’administration appelle cette validation avant l’enregistrement.
        if self.statut == self.Statut.RECUE and self.livreur_id:
            raise ValidationError({
                "statut": "Passez la commande à « Livreur affecté » pour enregistrer l’affectation."
            })

        if self.statut and self.statut not in (self.Statut.RECUE, self.Statut.ANNULEE) and not self.livreur_id:
            raise ValidationError({
                "livreur": "Sélectionnez un livreur pour ce statut."
            })


class EvaluationCommande(models.Model):
    class Auteur(models.TextChoices):
        CLIENT = "client", "Client"
        LIVREUR = "livreur", "Livreur"

    commande = models.ForeignKey(Livraison, on_delete=models.CASCADE, related_name="evaluations")
    # Conserver les personnes effectivement évaluées si une affectation est corrigée.
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    livreur = models.ForeignKey(Livreur, on_delete=models.CASCADE)
    auteur = models.CharField(max_length=8, choices=Auteur.choices)
    note = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    commentaire = models.TextField("Commentaire privé", max_length=1000, blank=True)
    creee_le = models.DateTimeField("Créée le", auto_now_add=True)

    class Meta:
        verbose_name = "évaluation de commande"
        verbose_name_plural = "évaluations de commandes"
        constraints = [
            models.UniqueConstraint(fields=["commande", "auteur"], name="note_unique_par_commande_et_role"),
            models.CheckConstraint(condition=models.Q(note__gte=1, note__lte=5), name="note_commande_entre_1_et_5"),
        ]

    def __str__(self):
        return f"{self.commande.numero_reference} — {self.get_auteur_display()} — {self.note}/5"