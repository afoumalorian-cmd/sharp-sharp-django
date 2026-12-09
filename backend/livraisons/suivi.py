from .code_remise import code_pour_livraison
from .models import Livraison


def formater_prix(montant):
    return f"{montant:,}".replace(",", "\u202f")


def contexte_suivi(livraison, *, avec_code=True):
    """Prépare le suivi après vérification de l’accès à la livraison."""
    return {
        "livraison": livraison,
        "prix_fcfa": formater_prix(livraison.prix_fcfa),
        "code_remise": (
            code_pour_livraison(livraison.reference)
            if avec_code and livraison.statut == Livraison.Statut.EN_LIVRAISON
            else ""
        ),
    }
