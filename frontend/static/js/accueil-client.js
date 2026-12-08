// Le carrousel défile en continu, à raison d’une image toutes les quatre secondes.
const diaporama = document.querySelector("[data-diaporama]");

if (diaporama) {
  const diapositives = [...diaporama.querySelectorAll("[data-diapositive]")];
  const points = [...diaporama.querySelectorAll("[data-indicateur-image]")];
  let indexActif = 0;

  window.setInterval(() => {
    indexActif = (indexActif + 1) % diapositives.length;
    diapositives.forEach((diapositive, position) => {
      const active = position === indexActif;
      diapositive.setAttribute("aria-hidden", String(!active));
      diapositive.inert = !active;
      points[position].toggleAttribute("data-image-active", active);
    });
  }, 4000);
}

// Les boutons complètent le défilement natif au clavier et au toucher.
const galerie = document.querySelector("[data-galerie]");

if (galerie) {
  const piste = galerie.querySelector("[data-piste]");
  const controles = galerie.querySelector("[data-controles]");
  const precedent = galerie.querySelector("[data-galerie-precedent]");
  const suivant = galerie.querySelector("[data-galerie-suivant]");

  function actualiser() {
    const maximum = piste.scrollWidth - piste.clientWidth;
    controles.hidden = maximum <= 1;
    precedent.disabled = piste.scrollLeft <= 1;
    suivant.disabled = piste.scrollLeft >= maximum - 1;
  }

  function avancer(sens) {
    const pas = piste.children[1].offsetLeft - piste.children[0].offsetLeft;
    const reduire = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    piste.scrollBy({ left: pas * sens, behavior: reduire ? "auto" : "smooth" });
  }

  precedent.addEventListener("click", () => avancer(-1));
  suivant.addEventListener("click", () => avancer(1));
  piste.addEventListener("scroll", actualiser, { passive: true });
  new ResizeObserver(actualiser).observe(piste);
  actualiser();
}
