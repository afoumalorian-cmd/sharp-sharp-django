from django import template

from ..suivi import formater_prix


register = template.Library()
register.filter("prix_commande", formater_prix)
