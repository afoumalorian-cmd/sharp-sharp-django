// Rend la pression visible au tactile dès le contact, sans intercepter le clic ni le défilement.
const enteteFixe = document.querySelector(".entete-fixe");
if (enteteFixe) {
  // Garder les ancres et les éléments ciblés visibles sous l’en-tête, même sur mobile.
  const ajusterDefilement = () => {
    const hauteur = Math.ceil(enteteFixe.getBoundingClientRect().height);
    document.documentElement.style.setProperty("--hauteur-entete", (hauteur + 8) + "px");
  };
  ajusterDefilement();
  new ResizeObserver(ajusterDefilement).observe(enteteFixe);
}

let carteTactile = null;

document.addEventListener("pointerdown", (evenement) => {
  if (evenement.pointerType !== "touch" || !evenement.isPrimary) return;

  const cible = evenement.target.closest("a[href], button:enabled, input:enabled, select:enabled, textarea:enabled, label");
  carteTactile = cible?.closest(".element-interactif:not(.element-attente)") ?? null;
  carteTactile?.classList.add("est-presse");
}, { passive: true });

function relacherCarte(evenement) {
  if (evenement.pointerType !== "touch" || !evenement.isPrimary) return;
  carteTactile?.classList.remove("est-presse");
  carteTactile = null;
}

document.addEventListener("pointerup", relacherCarte, { passive: true });
document.addEventListener("pointercancel", relacherCarte, { passive: true });
