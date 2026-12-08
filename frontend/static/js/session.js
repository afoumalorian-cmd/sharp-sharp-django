const surveillance = document.querySelector("#surveillance-session");
let controle;
let signalActivite;

// Le serveur fournit le temps restant, y compris si un autre onglet a été utilisé.
async function verifierSession(methode = "GET") {
  try {
    const options = { method: methode, cache: "no-store" };
    if (methode === "POST") {
      options.headers = { "X-CSRFToken": surveillance.dataset.jeton };
    }
    const reponse = await fetch(surveillance.dataset.etat, options);
    if (reponse.status === 401) {
      const connexion = new URL(surveillance.dataset.connexion, window.location.origin);
      connexion.searchParams.set("session", "expiree");
      connexion.searchParams.set("next", window.location.pathname + window.location.search);
      window.location.replace(connexion);
      return;
    }
    if (!reponse.ok) {
      throw new Error("État de session indisponible");
    }
    const { secondes } = await reponse.json();
    programmerControle(secondes);
  } catch {
    // Une coupure réseau n’empêche pas le serveur d’appliquer l’expiration.
    programmerControle(30);
  }
}

function programmerControle(secondes) {
  window.clearTimeout(controle);
  controle = window.setTimeout(verifierSession, Math.max(1, secondes) * 1000);
}

verifierSession();
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    verifierSession();
  }
});

// Signaler les interactions réelles, y compris durant la saisie d’un formulaire.
for (const evenement of ["pointerdown", "keydown", "input", "wheel"]) {
  document.addEventListener(evenement, (interaction) => {
    if (!interaction.isTrusted || signalActivite) {
      return;
    }
    signalActivite = window.setTimeout(() => {
      signalActivite = undefined;
      verifierSession("POST");
    }, 1000);
  }, { passive: true });
}
