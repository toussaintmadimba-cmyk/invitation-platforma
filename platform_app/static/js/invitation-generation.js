(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.InvitationGeneration = api;
  }
  if (typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", () => api.initAll(document));
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const BATCH_SIZE = 1;

  const progressPercent = (processed, total) => {
    if (!total) { return 0; }
    return Math.round((Math.min(processed, total) / total) * 100);
  };

  const resultSummary = ({ generated, skipped, errors }) =>
    `${generated} générée(s), ${skipped} déjà disponible(s), ${errors} erreur(s).`;

  const updateProgress = (elements, state) => {
    const percent = progressPercent(state.processed, state.total);
    elements.progressText.textContent = `${Math.min(state.processed, state.total)} / ${state.total} traité(s)`;
    elements.progressBar.style.width = `${percent}%`;
    elements.progressBar.textContent = `${percent}%`;
    elements.summary.textContent = resultSummary(state);
  };

  const run = async (container, force) => {
    const buttons = Array.from(container.querySelectorAll("[data-generation-force]"));
    const elements = {
      box: container.querySelector("[data-generation-progress]"),
      title: container.querySelector("[data-generation-title]"),
      progressText: container.querySelector("[data-generation-progress-text]"),
      progressBar: container.querySelector("[data-generation-progress-bar]"),
      summary: container.querySelector("[data-generation-summary]"),
    };
    const knownTotal = Number.parseInt(container.dataset.totalGuests || "0", 10);
    const state = {
      processed: 0,
      total: Number.isNaN(knownTotal) ? 0 : knownTotal,
      generated: 0,
      skipped: 0,
      errors: 0,
    };
    let offset = 0;

    buttons.forEach((button) => { button.disabled = true; });
    elements.box.classList.remove("d-none", "alert-success", "alert-danger");
    elements.box.classList.add("alert-info");
    elements.title.textContent = force ? "Régénération en cours…" : "Génération en cours…";
    updateProgress(elements, state);

    try {
      while (offset !== null) {
        const response = await fetch(container.dataset.generateUrl, {
          method: "POST",
          headers: {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-CSRFToken": container.dataset.csrfToken,
          },
          body: JSON.stringify({ offset, limit: BATCH_SIZE, force }),
        });
        const result = await response.json().catch(() => ({}));
        if (!response.ok) {
          throw new Error(result.error || `HTTP ${response.status}`);
        }

        state.total = result.total_guests;
        state.processed += result.processed_guests;
        state.generated += result.files_generated;
        state.skipped += result.files_skipped;
        state.errors += result.errors;
        offset = result.next_offset;
        updateProgress(elements, state);
      }

      elements.box.classList.remove("alert-info");
      elements.box.classList.add(state.errors ? "alert-danger" : "alert-success");
      if (!state.total) {
        elements.title.textContent = "Aucun invité à traiter";
      } else if (state.errors) {
        elements.title.textContent = "Génération terminée avec des erreurs";
      } else {
        elements.title.textContent = "Génération terminée";
      }
      elements.summary.textContent = resultSummary(state);
    } catch (error) {
      elements.box.classList.remove("alert-info");
      elements.box.classList.add("alert-danger");
      elements.title.textContent = "Génération interrompue";
      elements.summary.textContent = `Erreur : ${error.message}`;
    } finally {
      buttons.forEach((button) => { button.disabled = false; });
    }
  };

  const initAll = (scope) => {
    scope.querySelectorAll("[data-invitation-generator]").forEach((container) => {
      container.querySelectorAll("[data-generation-force]").forEach((button) => {
        button.addEventListener("click", () => {
          const force = button.dataset.generationForce === "true";
          const question = force
            ? "Régénérer les PDF et QR de tous les invités ?"
            : "Générer les PDF et QR manquants ?";
          if (confirm(question)) {
            run(container, force);
          }
        });
      });
    });
  };

  return { BATCH_SIZE, initAll, progressPercent, resultSummary, run };
});
