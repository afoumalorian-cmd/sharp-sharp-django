// Rend la pression visible au tactile dès le contact, sans intercepter le clic ni le défilement.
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
