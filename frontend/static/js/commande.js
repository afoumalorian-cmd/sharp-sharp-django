// Les choix restent validés côté Django lorsque JavaScript est désactivé.
const formulaire = document.querySelector("[data-commande]");

if (formulaire) {
  const contexte = {
    colis: ["D’un quartier à l’autre, confiez-nous vos colis et documents.", "Note pour le livreur (facultative)"],
    achats: ["Indiquez le magasin au départ et votre adresse pour la livraison.", "Liste des articles à acheter"],
    moto: ["Choisissez votre point de rendez-vous et votre destination.", "Note pour le pilote (facultative)"],
  };
  const champs = formulaire.elements;
  const description = formulaire.querySelector("[data-service-description]");
  const categorie = formulaire.querySelector("[data-categorie]");
  const planification = formulaire.querySelector("[data-planification]");
  const tarif = formulaire.querySelector("[data-tarif-affiche]");
  const serviceAffiche = formulaire.querySelector("[data-service-affiche]");
  const contact = formulaire.querySelector("[data-contact]");
  const inverser = formulaire.querySelector("[data-inverser]");
  const messageTrajet = formulaire.querySelector("[data-message-trajet]");
  const envoyer = formulaire.querySelector("button[type=submit]");
  const positions = [...formulaire.querySelectorAll("[data-position]")].map((bloc) => ({
    bouton: bloc.querySelector("[data-localiser]"),
    retirer: bloc.querySelector("[data-retirer-position]"),
    etat: bloc.querySelector("[data-etat-position]"),
    latitude: bloc.querySelector('input[name^="latitude_"]'),
    longitude: bloc.querySelector('input[name^="longitude_"]'),
  }));

  function majPosition(position, message) {
    const { latitude, longitude, etat, retirer } = position;
    const valide = latitude.value.trim() && longitude.value.trim()
      && Math.abs(Number(latitude.value)) <= 90 && Math.abs(Number(longitude.value)) <= 180;
    retirer.hidden = !valide;
    etat.textContent = message ?? (valide ? "Position GPS ajoutée." : "");
  }

  function actualiserActions() {
    const attente = positions.some(({ bouton }) => bouton.disabled);
    inverser.disabled = attente;
    envoyer.disabled = attente;
  }

  function demanderPosition(position) {
    if (!window.isSecureContext || !navigator.geolocation) {
      majPosition(position, "Le GPS exige un navigateur compatible et une connexion sécurisée. Vous pouvez saisir l’adresse.");
      return;
    }
    position.bouton.disabled = true;
    position.retirer.disabled = true;
    actualiserActions();
    majPosition(position, "Recherche de votre position…");
    const terminer = (message) => {
      position.bouton.disabled = false;
      position.retirer.disabled = false;
      actualiserActions();
      majPosition(position, message);
    };
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      position.latitude.value = coords.latitude.toFixed(6);
      position.longitude.value = coords.longitude.toFixed(6);
      terminer();
    }, (erreur) => {
      const raisons = {
        1: "Accès à la position refusé.",
        2: "Position indisponible.",
        3: "La recherche a expiré.",
      };
      terminer(`${raisons[erreur.code] ?? "Position introuvable."} Vous pouvez saisir l’adresse.`);
    }, { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 });
  }

  for (const position of positions) {
    position.bouton.parentElement.hidden = false;
    position.bouton.addEventListener("click", () => demanderPosition(position));
    position.retirer.addEventListener("click", () => {
      position.latitude.value = "";
      position.longitude.value = "";
      majPosition(position, "Position retirée.");
    });
    majPosition(position);
  }

  function afficherService() {
    const service = formulaire.querySelector("input[name=service]:checked");
    if (!service) return;
    const choix = contexte[service.value];
    description.textContent = choix[0];
    champs.instructions.labels[0].textContent = choix[1];
    champs.instructions.required = service.value === "achats";
    categorie.hidden = service.value !== "colis";
    champs.categorie_colis.disabled = categorie.hidden;
    contact.hidden = service.value === "moto";
    champs.nom_contact.disabled = contact.hidden;
    champs.telephone.disabled = contact.hidden;
    champs.telephone.required = !contact.hidden;
    serviceAffiche.textContent = service.dataset.libelle;
    tarif.textContent = service.dataset.tarif;
  }

  function afficherDate() {
    const planifier = champs.moment.value === "plus_tard";
    planification.hidden = !planifier && !planification.querySelector(".errorlist");
    champs.prevue_pour.required = planifier;
    champs.prevue_pour.disabled = planification.hidden;
  }

  formulaire.addEventListener("change", (event) => {
    if (event.target.name === "service") afficherService();
    if (event.target.name === "moment") afficherDate();
  });

  inverser.hidden = false;
  inverser.addEventListener("click", () => {
    for (const [depart, arrivee] of [
      ["depart", "arrivee"], ["quartier_depart", "quartier_arrivee"], ["repere_depart", "repere_arrivee"],
      ["latitude_depart", "latitude_arrivee"], ["longitude_depart", "longitude_arrivee"],
    ]) {
      [champs[depart].value, champs[arrivee].value] = [champs[arrivee].value, champs[depart].value];
    }
    positions.forEach((position) => majPosition(position));
    messageTrajet.textContent = "Les adresses de départ et d’arrivée ont été inversées.";
  });

  afficherService();
  afficherDate();
}
