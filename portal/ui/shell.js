/*
 * NFCore — shell global (Fase 1): busca de telas no menu, breadcrumbs e
 * endereço por tela (#/visao). Apresentação apenas: a lista de telas continua
 * sendo a navegação autorizada pelo backend, montada em app.js.
 */
(function () {
  "use strict";
  const ROUTE = /^#\/([a-z0-9-]+)$/;
  /** @type {((viewId:string)=>void)|null} */
  let navigate = null;
  let listening = false;

  const searchIcon = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>';

  /** Lê a tela pedida no endereço; ignora outros fragmentos (ex.: recuperação de senha). */
  function routeFromHash() {
    const match = ROUTE.exec(window.location.hash);
    return match ? match[1] : null;
  }

  /** @param {HTMLElement} nav @param {string} viewId */
  function isAllowed(nav, viewId) {
    return Array.from(nav.querySelectorAll(".nav-button")).some((button) =>
      button instanceof HTMLElement && button.dataset.view === viewId);
  }

  /** Busca local apenas entre as telas já autorizadas no menu.
   * @param {HTMLElement} nav */
  function mountSearch(nav) {
    const sidebar = nav.parentElement;
    if (!sidebar) return;
    let box = sidebar.querySelector(".nf-nav-search");
    if (!box) {
      box = document.createElement("div");
      box.className = "nf-nav-search";
      box.setAttribute("role", "search");
      const icon = document.createElement("span");
      icon.innerHTML = searchIcon; // ícone estático do portal
      const input = document.createElement("input");
      input.type = "search";
      input.id = "nf-nav-search";
      input.placeholder = "Buscar tela";
      input.autocomplete = "off";
      input.setAttribute("aria-label", "Buscar tela no menu");
      const hint = document.createElement("kbd");
      hint.textContent = "/";
      hint.setAttribute("aria-hidden", "true");
      box.append(icon.firstElementChild || icon, input, hint);
      const empty = document.createElement("p");
      empty.className = "nf-nav-empty";
      empty.hidden = true;
      empty.setAttribute("role", "status");
      empty.textContent = "Nenhuma tela encontrada.";
      nav.before(box, empty);
      input.addEventListener("input", () => filter(nav, input.value));
      input.addEventListener("keydown", (event) => {
        if (event.key === "Escape") { input.value = ""; filter(nav, ""); input.blur(); }
        if (event.key === "Enter") {
          const first = Array.from(nav.querySelectorAll(".nav-button")).find((button) =>
            button instanceof HTMLElement && !button.hidden);
          if (first instanceof HTMLElement) first.click();
        }
      });
      document.addEventListener("keydown", (event) => {
        const typing = event.target instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName);
        if (event.key === "/" && !typing && !event.ctrlKey && !event.metaKey && input.offsetParent !== null) {
          event.preventDefault();
          input.focus();
        }
      });
    }
    const input = /** @type {HTMLInputElement|null} */ (box.querySelector("input"));
    if (input) filter(nav, input.value);
  }

  /** @param {string} value */
  const normalize = (value) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();

  /** @param {HTMLElement} nav @param {string} query */
  function filter(nav, query) {
    const needle = normalize(query);
    let visible = 0;
    for (const group of Array.from(nav.querySelectorAll(".nav-group"))) {
      let groupVisible = 0;
      const groupLabel = normalize(group.querySelector(".nav-group-label")?.textContent || "");
      for (const button of Array.from(group.querySelectorAll(".nav-button"))) {
        if (!(button instanceof HTMLElement)) continue;
        const match = !needle || normalize(button.textContent || "").includes(needle) || groupLabel.includes(needle);
        button.hidden = !match;
        if (match) groupVisible += 1;
      }
      group.classList.toggle("nf-filtered-out", groupVisible === 0);
      visible += groupVisible;
    }
    const empty = nav.parentElement?.querySelector(".nf-nav-empty");
    if (empty instanceof HTMLElement) empty.hidden = visible > 0;
  }

  /** Breadcrumbs dentro do sobretítulo existente (sem aumentar o cabeçalho).
   * @param {string} groupLabel @param {string} viewLabel */
  function setBreadcrumbs(groupLabel, viewLabel) {
    const eyebrow = document.querySelector(".topbar .eyebrow");
    if (!(eyebrow instanceof HTMLElement)) return;
    eyebrow.classList.add("nf-breadcrumbs");
    eyebrow.setAttribute("aria-label", "Você está em");
    eyebrow.replaceChildren();
    const parts = ["NFCore", groupLabel, viewLabel].filter(Boolean);
    parts.forEach((part, index) => {
      if (index) {
        const separator = document.createElement("span");
        separator.setAttribute("aria-hidden", "true");
        separator.textContent = "›";
        eyebrow.append(separator);
      }
      const item = document.createElement("span");
      item.textContent = part;
      if (index === parts.length - 1) item.setAttribute("aria-current", "page");
      eyebrow.append(item);
    });
  }

  /**
   * Chamado por app.js ao abrir uma tela: atualiza breadcrumbs e endereço.
   * @param {string} viewId @param {string} groupLabel @param {string} viewLabel
   */
  function setRoute(viewId, groupLabel, viewLabel) {
    setBreadcrumbs(groupLabel, viewLabel);
    if (routeFromHash() === viewId) return;
    const fragment = window.location.hash;
    // Fragmentos que não são rota (ex.: token de recuperação) nunca são sobrescritos.
    if (fragment && !ROUTE.test(fragment)) return;
    // Sem fragmento já é a Visão geral; não empilhar outra entrada (o Voltar continua funcionando).
    if (!fragment && viewId === "overview") return;
    try {
      window.history.pushState(null, "", `${window.location.pathname}${window.location.search}#/${viewId}`);
    } catch { /* o endereço por tela é opcional */ }
  }

  /**
   * @param {{nav:HTMLElement, navigate:(viewId:string)=>void}} options
   */
  function afterNavigation(options) {
    navigate = options.navigate;
    mountSearch(options.nav);
    if (!listening) {
      listening = true;
      window.addEventListener("popstate", () => {
        // A entrada sem fragmento é a Visão geral que o portal abre ao entrar.
        const viewId = window.location.hash === "" ? "overview" : routeFromHash();
        if (viewId && navigate && isAllowed(options.nav, viewId)) navigate(viewId);
      });
    }
  }

  /** Tela pedida no endereço, se existir no menu autorizado.
   * @param {HTMLElement} nav */
  function initialRoute(nav) {
    const viewId = routeFromHash();
    return viewId && viewId !== "overview" && isAllowed(nav, viewId) ? viewId : null;
  }

  const target = /** @type {any} */ (window);
  target.NFUI = target.NFUI || {};
  target.NFUI.shell = {afterNavigation, setRoute, initialRoute, routeFromHash};
})();
