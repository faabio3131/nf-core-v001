/*
 * NFCore — biblioteca de componentes visuais (Fase 1 da modernização de UI).
 * KpiCard, StatusBadge, ChartCard, DataTable, EmptyState, Skeleton e DetailDrawer.
 * Todo texto é inserido com textContent; nenhum componente chama a API.
 */
(function () {
  "use strict";

  const money = new Intl.NumberFormat("pt-BR", {style: "currency", currency: "BRL"});
  const integer = new Intl.NumberFormat("pt-BR", {maximumFractionDigits: 0});
  const percent = new Intl.NumberFormat("pt-BR", {style: "percent", maximumFractionDigits: 1});
  const dateOnly = new Intl.DateTimeFormat("pt-BR", {day: "2-digit", month: "2-digit", year: "numeric"});

  const format = {
    /** @param {number} value */
    money: (value) => money.format(value),
    /** @param {number} value */
    integer: (value) => integer.format(value),
    /** @param {number} value ratio 0..1 */
    percent: (value) => percent.format(value),
    /** @param {unknown} value @returns {string} dd/MM/yyyy ou "—" */
    date(value) {
      if (typeof value !== "string" && !(value instanceof Date)) return "—";
      const parsed = value instanceof Date ? value : new Date(value);
      return Number.isNaN(parsed.getTime()) ? "—" : dateOnly.format(parsed);
    },
  };

  /**
   * @param {string} tag
   * @param {string} [className]
   * @param {string} [text]
   */
  function h(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  /** Tom semântico a partir de um estado técnico, sem alterar o estado.
   * @param {unknown} value @returns {"success"|"danger"|"warning"|"primary"|"neutral"} */
  function toneOf(value) {
    const key = String(value ?? "").toLowerCase();
    if (!key) return "neutral";
    if (/(reject|denied|deny|error|fail|invalid|blocked|cancel|expired|revoked|danger|critical|unavailable)/.test(key)) return "danger";
    if (/(pending|processing|queued|review|warning|transition|unknown|uncertain|required|draft|not_|partial|awaiting)/.test(key)) return "warning";
    if (/(authoriz|approved|ready|success|active|enabled|valid|certified|configured|ok|done|complete|healthy|true)/.test(key)) return "success";
    return "primary";
  }

  /** @param {string} label @param {string} [tone] */
  function statusBadge(label, tone = "neutral") {
    const badge = h("span", `nf-badge ${tone}`, label);
    return badge;
  }

  /**
   * @param {{label:string, value:string, hint?:string, trend?:number[], tone?:string}} spec
   */
  function kpiCard(spec) {
    const card = h("article", "nf-card nf-kpi");
    card.append(h("span", "nf-kpi-label", spec.label), h("strong", "nf-kpi-value", spec.value));
    const foot = h("div", "nf-kpi-foot");
    foot.append(h("span", "nf-kpi-hint", spec.hint || ""));
    const charts = /** @type {any} */ (window).NFUI?.charts;
    const spark = spec.trend && charts ? charts.sparkline(spec.trend, spec.tone || "primary") : null;
    if (spark) foot.append(spark);
    card.append(foot);
    return card;
  }

  const emptyIcon = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 3v18h18"/><path d="M7 15l3-3 3 2 5-6"/></svg>';

  /** @param {string} title @param {string} [reason] */
  function emptyState(title, reason) {
    const box = h("div", "nf-empty");
    box.setAttribute("role", "status");
    const icon = h("span");
    icon.innerHTML = emptyIcon; // ícone estático do próprio portal, sem dado externo
    box.append(icon, h("strong", "", title));
    if (reason) box.append(h("span", "", reason));
    return box;
  }

  /** @param {number} [lines] */
  function skeleton(lines = 3) {
    const box = h("div");
    box.setAttribute("aria-hidden", "true");
    box.className = "nf-meter-list";
    for (let index = 0; index < lines; index += 1) box.append(h("div", "nf-skeleton"));
    return box;
  }

  /** Tabela acessível com os mesmos dados do gráfico ("Ver dados em tabela").
   * @param {{headers:string[], rows:string[][]}} data */
  function dataDetails(data) {
    const details = h("details", "nf-data-details");
    details.append(h("summary", "", "Ver dados em tabela"));
    const scroll = h("div", "nf-table-scroll");
    const table = document.createElement("table");
    table.className = "nf-table nf-table-static";
    const head = table.createTHead().insertRow();
    for (const header of data.headers) {
      const th = document.createElement("th");
      th.scope = "col"; th.textContent = header;
      head.append(th);
    }
    const body = table.createTBody();
    for (const row of data.rows) {
      const tr = body.insertRow();
      for (const cell of row) tr.insertCell().textContent = cell;
    }
    scroll.append(table);
    details.append(scroll);
    return details;
  }

  /**
   * Cartão de gráfico com altura mínima fixa. Sem dados, mostra estado vazio limpo.
   * Com `render`, o gráfico é desenhado na largura real do cartão e redesenhado
   * quando ela muda, para o texto não encolher no celular.
   * @param {{title:string, subtitle?:string, height?:number, chart?:Element|null,
   *   render?:(width:number)=>Element|null,
   *   empty?:{title:string, reason?:string}, legend?:{label:string,tone:string}[], note?:string, actions?:Element}} spec
   */
  function chartCard(spec) {
    const card = h("article", "nf-card");
    const head = h("div", "nf-card-head");
    const heading = h("div");
    heading.append(h("h3", "nf-card-title", spec.title));
    if (spec.subtitle) heading.append(h("p", "nf-card-subtitle", spec.subtitle));
    head.append(heading);
    if (spec.actions) head.append(spec.actions);
    const body = h("div", "nf-chart-body");
    body.style.minHeight = `${spec.height || 240}px`;
    const initial = spec.render ? spec.render(640) : spec.chart || null;
    /** @type {HTMLElement|null} */
    let details = null;
    /** @param {Element} chart */
    const place = (chart) => {
      body.replaceChildren(chart);
      const data = /** @type {any} */ (chart).nfTable;
      const next = data ? dataDetails(data) : null;
      if (details && next) { details.replaceWith(next); }
      else if (details && !next) { details.remove(); }
      else if (!details && next) { body.after(next); }
      details = next;
    };
    card.append(head, body);
    if (initial) {
      place(initial);
    } else {
      const empty = spec.empty || {title: "Sem dados para exibir"};
      body.append(emptyState(empty.title, empty.reason));
    }
    if (initial && spec.render && typeof ResizeObserver === "function") {
      const render = spec.render;
      let drawn = 640;
      const observer = new ResizeObserver((entries) => {
        if (!body.isConnected) { observer.disconnect(); return; }
        const width = Math.round(entries[0]?.contentRect.width || 0);
        if (width > 0 && Math.abs(width - drawn) > 8) {
          drawn = width;
          const chart = render(width);
          if (chart) place(chart);
        }
      });
      observer.observe(body);
    }
    if (initial && spec.legend?.length) {
      const legend = h("div", "nf-chart-legend");
      for (const item of spec.legend) {
        const entry = h("span");
        entry.append(h("i", `nf-key-${item.tone}`), document.createTextNode(item.label));
        legend.append(entry);
      }
      card.append(legend);
    }
    if (spec.note) card.append(h("p", "nf-chart-note", spec.note));
    if (details) card.append(details);
    return card;
  }

  /**
   * Barras de saúde/vencimento.
   * @param {{label:string, value:string, ratio:number, tone?:string}[]} items
   */
  function meters(items) {
    const list = h("div", "nf-meter-list");
    for (const item of items) {
      const meter = h("div", "nf-meter");
      const head = h("div", "nf-meter-head");
      head.append(h("strong", "", item.label), h("span", "nf-num", item.value));
      const track = h("div", "nf-meter-track");
      track.setAttribute("role", "meter");
      track.setAttribute("aria-label", item.label);
      track.setAttribute("aria-valuemin", "0");
      track.setAttribute("aria-valuemax", "100");
      const ratio = Math.max(0, Math.min(1, item.ratio));
      track.setAttribute("aria-valuenow", String(Math.round(ratio * 100)));
      const fill = h("div", `nf-meter-fill ${item.tone || ""}`);
      fill.style.width = `${ratio * 100}%`;
      track.append(fill);
      meter.append(head, track);
      list.append(meter);
    }
    return list;
  }

  /** @param {{title:string, text?:string, tone?:string}[]} items */
  function alertList(items) {
    const list = h("ul", "nf-alerts");
    for (const item of items) {
      const entry = h("li", `nf-alert ${item.tone || ""}`);
      const copy = h("div");
      copy.append(h("strong", "", item.title));
      if (item.text) copy.append(h("p", "", item.text));
      entry.append(h("span", "nf-alert-dot"), copy);
      list.append(entry);
    }
    return list;
  }

  /** @param {{title:string, text?:string, state:"success"|"warning"|"neutral"}[]} items */
  function checklist(items) {
    const list = h("ul", "nf-checklist");
    for (const item of items) {
      const entry = h("li");
      const mark = h("span", `nf-check ${item.state}`, item.state === "success" ? "✓" : item.state === "warning" ? "!" : "•");
      mark.setAttribute("aria-hidden", "true");
      const copy = h("div");
      copy.append(h("strong", "", item.title));
      if (item.text) copy.append(h("p", "", item.text));
      entry.append(mark, copy);
      list.append(entry);
    }
    return list;
  }

  /**
   * Tabela paginada no navegador sobre linhas já carregadas.
   * @typedef {{key:string, label:string, render?:(row:Record<string, unknown>)=>string|Node}} Column
   * @typedef {{key:string, label:string, options:{value:string,label:string}[], value:(row:Record<string, unknown>)=>string}} Filter
   * @param {{columns:Column[], rows:Record<string, unknown>[], pageSize?:number, ariaLabel:string,
   *   onRowClick?:(row:Record<string, unknown>)=>void, rowLabel?:(row:Record<string, unknown>)=>string,
   *   filters?:Filter[], scopeNote?:string, emptyText?:string}} spec
   */
  function dataTable(spec) {
    const wrapper = h("div", "nf-data-table");
    const pageSize = spec.pageSize || 20;
    let page = 0;
    /** @type {Record<string,string>} */
    const active = {};
    const toolbar = h("div", "nf-table-toolbar");
    for (const filter of spec.filters || []) {
      const label = h("label", "", filter.label);
      const select = document.createElement("select");
      const all = document.createElement("option");
      all.value = ""; all.textContent = "Todos";
      select.append(all);
      for (const option of filter.options) {
        const item = document.createElement("option");
        item.value = option.value; item.textContent = option.label;
        select.append(item);
      }
      select.addEventListener("change", () => { active[filter.key] = select.value; page = 0; draw(); });
      label.append(select);
      toolbar.append(label);
    }
    if ((spec.filters || []).length) wrapper.append(toolbar);
    const scroll = h("div", "nf-table-scroll");
    const table = document.createElement("table");
    table.className = "nf-table";
    table.setAttribute("aria-label", spec.ariaLabel);
    const headRow = table.createTHead().insertRow();
    for (const column of spec.columns) {
      const th = document.createElement("th");
      th.scope = "col"; th.textContent = column.label;
      headRow.append(th);
    }
    if (spec.onRowClick) {
      const th = document.createElement("th");
      th.scope = "col"; th.textContent = "Ações";
      headRow.append(th);
    }
    const body = table.createTBody();
    scroll.append(table);
    const foot = h("div", "nf-table-foot");
    const summary = h("span", "nf-num");
    const pager = h("div", "nf-pager");
    const previous = h("button", "ghost", "Anterior");
    const next = h("button", "ghost", "Próxima");
    previous.setAttribute("type", "button"); next.setAttribute("type", "button");
    previous.addEventListener("click", () => { page = Math.max(0, page - 1); draw(); });
    next.addEventListener("click", () => { page += 1; draw(); });
    pager.append(previous, next);
    foot.append(summary, pager);
    wrapper.append(scroll, foot);

    function filtered() {
      return spec.rows.filter((row) => (spec.filters || []).every((filter) =>
        !active[filter.key] || filter.value(row) === active[filter.key]));
    }

    function draw() {
      const rows = filtered();
      const pages = Math.max(1, Math.ceil(rows.length / pageSize));
      page = Math.min(page, pages - 1);
      body.replaceChildren();
      if (!rows.length) {
        const tr = body.insertRow();
        const td = tr.insertCell();
        td.colSpan = spec.columns.length + (spec.onRowClick ? 1 : 0);
        td.append(emptyState(spec.emptyText || "Nenhum registro neste filtro"));
      }
      for (const row of rows.slice(page * pageSize, (page + 1) * pageSize)) {
        const tr = body.insertRow();
        for (const column of spec.columns) {
          const td = tr.insertCell();
          const content = column.render ? column.render(row) : row[column.key];
          if (content instanceof Node) td.append(content);
          else td.textContent = content === null || content === undefined || content === "" ? "—" : String(content);
        }
        if (spec.onRowClick) {
          // O mouse pode clicar em qualquer ponto da linha; teclado e leitor de tela usam o botão.
          const open = () => spec.onRowClick?.(row);
          tr.addEventListener("click", open);
          const action = h("button", "nf-row-action", "Detalhes");
          action.setAttribute("type", "button");
          const name = spec.rowLabel ? spec.rowLabel(row) : "";
          if (name) action.setAttribute("aria-label", `Ver detalhes de ${name}`);
          action.addEventListener("click", (event) => { event.stopPropagation(); open(); });
          tr.insertCell().append(action);
        }
      }
      const shownFrom = rows.length ? page * pageSize + 1 : 0;
      const shownTo = Math.min(rows.length, (page + 1) * pageSize);
      summary.textContent = `${integer.format(shownFrom)}–${integer.format(shownTo)} de ${integer.format(rows.length)}`
        + (spec.scopeNote ? ` · ${spec.scopeNote}` : "");
      previous.toggleAttribute("disabled", page === 0);
      next.toggleAttribute("disabled", page >= pages - 1);
    }
    draw();
    return wrapper;
  }

  /* ---------------- Gaveta lateral (DetailDrawer) ---------------- */
  /** @type {{overlay:HTMLElement, drawer:HTMLElement, eyebrow:HTMLElement, title:HTMLElement, body:HTMLElement, foot:HTMLElement}|null} */
  let drawerParts = null;
  /** @type {Element|null} */
  let lastFocus = null;

  function ensureDrawer() {
    if (drawerParts) return drawerParts;
    const overlay = h("div", "nf-drawer-overlay");
    overlay.hidden = true;
    const drawer = h("aside", "nf-drawer");
    drawer.hidden = true;
    drawer.setAttribute("role", "dialog");
    drawer.setAttribute("aria-modal", "true");
    drawer.setAttribute("aria-labelledby", "nf-drawer-title");
    drawer.tabIndex = -1;
    const head = h("header", "nf-drawer-head");
    const heading = h("div");
    const eyebrow = h("p", "eyebrow");
    const title = h("h2");
    title.id = "nf-drawer-title";
    heading.append(eyebrow, title);
    const close = h("button", "nf-drawer-close", "×");
    close.setAttribute("type", "button");
    close.setAttribute("aria-label", "Fechar detalhes");
    close.addEventListener("click", closeDrawer);
    head.append(heading, close);
    const body = h("div", "nf-drawer-body");
    const foot = h("footer", "nf-drawer-foot");
    drawer.append(head, body, foot);
    overlay.addEventListener("click", closeDrawer);
    drawer.addEventListener("keydown", (event) => {
      if (event.key === "Escape") { event.preventDefault(); closeDrawer(); return; }
      if (event.key !== "Tab") return;
      // Gaveta modal: o foco circula dentro dela e não escapa para a página atrás.
      const focusable = Array.from(drawer.querySelectorAll('button, a[href], input, select, textarea, summary, [tabindex]:not([tabindex="-1"])'))
        .filter((node) => node instanceof HTMLElement && !node.hasAttribute("disabled") && node.offsetParent !== null);
      if (!focusable.length) { event.preventDefault(); drawer.focus(); return; }
      const first = /** @type {HTMLElement} */ (focusable[0]);
      const last = /** @type {HTMLElement} */ (focusable[focusable.length - 1]);
      if (event.shiftKey && (document.activeElement === first || document.activeElement === drawer)) {
        event.preventDefault(); last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault(); first.focus();
      }
    });
    document.body.append(overlay, drawer);
    drawerParts = {overlay, drawer, eyebrow, title, body, foot};
    return drawerParts;
  }

  /**
   * @param {{eyebrow?:string, title:string, sections:{title:string, entries?:[string,string][], node?:Node}[],
   *   actions?:{label:string, tone?:string, onClick?:()=>void, href?:string, download?:string, external?:boolean}[]}} spec
   */
  function openDrawer(spec) {
    const parts = ensureDrawer();
    lastFocus = document.activeElement;
    parts.eyebrow.textContent = spec.eyebrow || "Detalhes";
    parts.title.textContent = spec.title;
    parts.body.replaceChildren();
    for (const section of spec.sections) {
      const block = h("section", "nf-drawer-section");
      block.append(h("h3", "", section.title));
      if (section.entries) {
        const list = h("dl", "nf-dl");
        for (const [term, value] of section.entries) list.append(h("dt", "", term), h("dd", "", value));
        block.append(list);
      }
      if (section.node) block.append(section.node);
      parts.body.append(block);
    }
    parts.foot.replaceChildren();
    for (const action of spec.actions || []) {
      if (action.href) {
        const link = /** @type {HTMLAnchorElement} */ (h("a", "ghost", action.label));
        link.href = action.href;
        if (action.download) link.download = action.download;
        if (action.external) { link.target = "_blank"; link.rel = "noopener noreferrer"; }
        parts.foot.append(link);
      } else {
        const button = h("button", action.tone || "ghost", action.label);
        button.setAttribute("type", "button");
        button.addEventListener("click", () => { closeDrawer(); action.onClick?.(); });
        parts.foot.append(button);
      }
    }
    parts.foot.hidden = !(spec.actions || []).length;
    parts.overlay.hidden = false;
    parts.drawer.hidden = false;
    setBackgroundInert(parts, true);
    parts.drawer.focus();
  }

  /** @type {Element[]} */
  let inertElements = [];
  /** O conteúdo atrás da gaveta não recebe foco nem clique enquanto ela está aberta.
   * @param {{overlay:HTMLElement, drawer:HTMLElement}} parts @param {boolean} on */
  function setBackgroundInert(parts, on) {
    if (!on) {
      for (const element of inertElements) element.removeAttribute("inert");
      inertElements = [];
      return;
    }
    for (const element of Array.from(document.body.children)) {
      if (element === parts.overlay || element === parts.drawer || element.hasAttribute("inert")) continue;
      if (element.tagName === "SCRIPT" || element.tagName === "DIALOG") continue;
      element.setAttribute("inert", "");
      inertElements.push(element);
    }
  }

  function closeDrawer() {
    if (!drawerParts || drawerParts.drawer.hidden) return;
    drawerParts.drawer.hidden = true;
    drawerParts.overlay.hidden = true;
    setBackgroundInert(drawerParts, false);
    if (lastFocus instanceof HTMLElement && lastFocus.isConnected) lastFocus.focus();
  }

  const target = /** @type {any} */ (window);
  target.NFUI = target.NFUI || {};
  target.NFUI.ui = {
    h, format, toneOf, statusBadge, kpiCard, emptyState, skeleton, chartCard, dataDetails, meters, alertList, checklist, dataTable,
    drawer: {open: openDrawer, close: closeDrawer},
  };
})();
