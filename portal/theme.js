(function () {
  "use strict";
  var KEY = "nfcore-theme";
  var media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  /** @returns {string|null} escolha salva pelo usuário */
  function stored() {
    try { var v = window.localStorage.getItem(KEY); return v === "dark" || v === "light" ? v : null; }
    catch { return null; }
  }
  /** Sem escolha salva, segue o tema do sistema (prefers-color-scheme). */
  function read() {
    return stored() || (media && media.matches ? "dark" : "light");
  }
  /** @param {string} theme */
  function apply(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme === "dark" ? "#090d16" : "#f8fafc");
  }
  // Aplicado no <head>, antes do CSS e do corpo: a página nunca pisca no tema errado.
  apply(read());
  if (media && media.addEventListener) {
    media.addEventListener("change", function () { if (!stored()) apply(read()); });
  }
  var ICONS = '<svg class="nf-icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
    + '<svg class="nf-icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/></svg>';
  document.addEventListener("DOMContentLoaded", function () {
    var element = document.getElementById("theme-toggle");
    if (!(element instanceof HTMLButtonElement)) return;
    var button = element;
    button.classList.add("nf-theme-toggle");
    button.innerHTML = ICONS + '<span class="nf-theme-label"></span>'; // marcação estática do portal
    var label = button.querySelector(".nf-theme-label");
    function sync() {
      var dark = document.documentElement.getAttribute("data-theme") === "dark";
      if (label) label.textContent = dark ? "Modo claro" : "Modo escuro";
      button.setAttribute("aria-label", dark ? "Mudar para o modo claro" : "Mudar para o modo escuro");
      button.setAttribute("aria-pressed", dark ? "true" : "false");
    }
    sync();
    button.addEventListener("click", function () {
      var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      apply(next);
      try { window.localStorage.setItem(KEY, next); } catch { /* o tema vale apenas nesta sessão */ }
      sync();
    });
    if (media && media.addEventListener) media.addEventListener("change", sync);
  });
})();
