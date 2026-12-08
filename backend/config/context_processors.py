from urllib.parse import urlencode

from django.conf import settings


TELEPHONE_CONTACT = "+242 06 597 31 68"


def coordonnees_site(request):
    numero = TELEPHONE_CONTACT.replace(" ", "")
    whatsapp = f"https://wa.me/{numero[1:]}"
    message_recrutement = urlencode({
        "text": "Bonjour, je souhaite devenir livreur chez Sharp Sharp.",
    })
    return {
        "contact_site": {
            "telephone": TELEPHONE_CONTACT,
            "appel": f"tel:{numero}",
            "email": settings.SHARP_SHARP_SUPPORT_EMAIL,
            "whatsapp": whatsapp,
            "recrutement": f"{whatsapp}?{message_recrutement}",
        },
    }
