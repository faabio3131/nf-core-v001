/*
 * NFCore — camada visual das telas P0 (Fase 1 da modernização de UI).
 * Recebe as linhas que app.js já leu dos endpoints existentes e acrescenta
 * KPIs, gráficos, tabela e gaveta. Não faz chamadas novas à API, exceto quando
 * app.js entrega uma função de leitura existente (ex.: linha do tempo RTC).
 * Gráficos sem endpoint de agregação ficam em estado vazio, sem números inventados.
 */
(function () {
  "use strict";
  const target = /** @type {any} */ (window);

  /**
   * @typedef {{
   *   fieldLabel:(key:string)=>string,
   *   displayField:(key:string, value:unknown)=>string,
   *   productionStateLabel:(value:unknown)=>string,
   *   productionState?:string,
   *   productionStateFromApi?:boolean,
   *   productionReleasedUnits?:string[]|null,
   *   menuScreenCount?:number,
   *   bootstrap:any,
   *   unit:string,
   *   environment:string,
   *   canOperate:(operation:string)=>boolean,
   *   openOperation:(operation:string, row:Record<string, unknown>)=>boolean,
   *   rtcTimeline?:(competence:string)=>Promise<any>,
   * }} Helpers
   */

  const AGGREGATION_GAP = "A API ainda não oferece este total. O gráfico será ligado quando houver uma consulta de leitura para ele.";
  const PAGE_NOTE = "Somente os registros desta página (até 100). Não é o total do período.";

  function ui() { return target.NFUI.ui; }
  function charts() { return target.NFUI.charts; }

  /** @param {...Node} children */
  function section(...children) {
    const box = document.createElement("section");
    box.className = "nf-section";
    box.setAttribute("aria-label", "Resumo visual");
    box.append(...children);
    return box;
  }

  /** @param {string} className @param {...Node} children */
  function grid(className, ...children) {
    const box = document.createElement("div");
    box.className = className;
    box.append(...children);
    return box;
  }

  /** @param {unknown} value */
  const list = (value) => Array.isArray(value) ? value : [];

  /** Contagem por chave, preservando os valores técnicos para rotular depois.
   * @param {Record<string, unknown>[]} rows @param {(row:Record<string, unknown>)=>unknown} pick */
  function countBy(rows, pick) {
    /** @type {Map<string, number>} */
    const counts = new Map();
    for (const row of rows) {
      const raw = pick(row);
      if (raw === null || raw === undefined || raw === "") continue;
      const key = String(raw);
      counts.set(key, (counts.get(key) || 0) + 1);
    }
    return Array.from(counts.entries()).sort((a, b) => b[1] - a[1]);
  }

  /** @param {Record<string, unknown>} row */
  const rowState = (/** @type {Record<string, unknown>} */ row) => row.state ?? row.status ?? row.kind ?? null;
  /** @param {Record<string, unknown>} row */
  const rowDate = (/** @type {Record<string, unknown>} */ row) => row.updated_at ?? row.archived_at ?? row.occurred_at ?? row.created_at ?? null;
  /** @param {Record<string, unknown>} row */
  const rowIdentity = (/** @type {Record<string, unknown>} */ row) => String(row.document_id ?? row.document_reference ?? row.source_id ?? row.entry_id ?? "Registro");

  /** Links de artefato com a mesma regra de app.js (somente arquivo imutável autorizado).
   * @param {Record<string, unknown>} row */
  function artifactActions(row) {
    const kind = String(row.kind || ""), reference = String(row.document_reference || "");
    const unit = String(row.unit_id || ""), environment = String(row.environment || "");
    if (row.record_type !== "archive" || !reference || !unit || !["homologation", "production"].includes(environment)
        || !["authorized_xml", "danfe"].includes(kind)) return [];
    const query = new URLSearchParams({unit_id: unit, environment}).toString();
    const base = `/v1/portal/documents/${encodeURIComponent(reference)}/artifacts/`;
    /** @type {{label:string, href:string, download?:string, external?:boolean}[]} */
    const actions = kind === "authorized_xml"
      ? [{label: "Baixar XML autorizado", href: `${base}${kind}?${query}`, download: "nfcore-documento.xml"}]
      : [{label: "Visualizar DANFE/PDF", href: `${base}${kind}?${query}`, external: true}];
    if (kind === "authorized_xml" && row.auxiliary_pdf_available === true) {
      actions.push({label: "Documento auxiliar (PDF)", href: `${base}auxiliary_pdf?${query}`, external: true});
    }
    return actions;
  }

  /** Arquivo técnico para suporte/auditoria: opcional, nunca exibido em tela.
   * @param {Record<string, unknown>} row */
  function technicalLog(row) {
    return {label: "Baixar registro técnico", onClick: () => {
      const blob = new Blob([JSON.stringify(row, null, 2)], {type: "application/json"});
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `nfcore-log-${rowIdentity(row).replace(/[^A-Za-z0-9._-]/g, "_").slice(0, 40)}.json`;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }};
  }

  /** @param {Record<string, unknown>} row @param {Helpers} helpers */
  function entries(row, helpers) {
    return Object.entries(row).map(([key, value]) => /** @type {[string,string]} */ ([helpers.fieldLabel(key), helpers.displayField(key, value)]));
  }

  /** @param {Record<string, unknown>} row @param {Helpers} helpers @param {string[]} operations @param {string} eyebrow */
  function openRowDrawer(row, helpers, operations, eyebrow) {
    const state = rowState(row);
    const badge = ui().statusBadge(state === null ? "Sem estado" : helpers.displayField(row.state !== undefined ? "state" : "status", state), ui().toneOf(state));
    const labels = /** @type {Record<string,string>} */ ({
      queryFiscalDocument: "Consultar na SEFAZ", cancelFiscalDocument: "Cancelar documento",
      reconcileFiscalOperation: "Conciliar", issueFiscalDocument: "Emitir documento preparado",
    });
    const actions = operations.filter((operation) => helpers.canOperate(operation)).map((operation) => ({
      label: labels[operation] || operation,
      tone: operation === "cancelFiscalDocument" ? "danger" : "ghost",
      onClick: () => { helpers.openOperation(operation, row); },
    }));
    ui().drawer.open({
      eyebrow,
      title: rowIdentity(row),
      sections: [
        {title: "Situação", node: badge},
        {title: "Dados do registro", entries: entries(row, helpers)},
      ],
      actions: [...actions, ...artifactActions(row), technicalLog(row)],
    });
  }

  /* ---------------- Visão geral (Cockpit) ---------------- */
  /** @param {HTMLElement} workspace @param {Helpers} helpers */
  function overview(workspace, helpers) {
    const projection = helpers.bootstrap?.projection || {};
    const units = list(projection.authorized_units);
    const operations = list(projection.configured_fiscal_operations);
    // Mesmo estado do aviso do topo: sem estado na API, a produção segue aguardando aprovação humana.
    const production = helpers.productionState || projection.production_state || projection.readiness || "HUMAN_APPROVAL_REQUIRED";
    const productionTone = /^(READY|APPROVED)$/i.test(String(production || "")) ? "success" : "warning";
    // Valor curto e legível; o detalhe é o mesmo texto do aviso no topo. Sem estado na API, a produção segue bloqueada.
    const productionValue = productionTone === "success" ? "Liberada" : "Bloqueada";
    const released = Array.isArray(helpers.productionReleasedUnits) ? helpers.productionReleasedUnits : null;
    const productionHint = productionTone === "success" && released
      ? `Liberada pelo servidor em ${released.length} unidade(s): ${released.join(", ")}`
      : `${helpers.productionStateLabel(production)}${helpers.productionStateFromApi ? "" : " (a API não informa liberação)"}`;
    // Mesma contagem do menu lateral desta sessão (inclui as telas visuais derivadas de permissões já concedidas).
    const menuScreens = typeof helpers.menuScreenCount === "number" && helpers.menuScreenCount > 0
      ? helpers.menuScreenCount : document.querySelectorAll("#nav .nav-button[data-view]").length;
    const productionCard = ui().kpiCard({label: "Estado da produção", value: productionValue, hint: productionHint, tone: productionTone});
    productionCard.id = "kpi-production-state";
    const screensCard = ui().kpiCard({label: "Telas disponíveis", value: menuScreens ? ui().format.integer(menuScreens) : "—", hint: "As mesmas do menu lateral desta sessão"});
    screensCard.id = "kpi-available-screens";
    const kpis = grid("nf-kpi-grid",
      productionCard,
      ui().kpiCard({label: "Unidades autorizadas", value: units.length ? ui().format.integer(units.length) : "—", hint: "No escopo da sua sessão"}),
      ui().kpiCard({label: "Operações fiscais configuradas", value: ui().format.integer(operations.length), hint: "Operações que o servidor aceita executar"}),
      screensCard,
    );
    const emissions = ui().chartCard({
      title: "Emissões autorizadas x rejeitadas",
      subtitle: "Série por período",
      height: 150,
      chart: null,
      empty: {title: "Aguardando dados de agregação da API", reason: AGGREGATION_GAP},
    });
    const mix = ui().chartCard({
      title: "Composição por modelo",
      subtitle: "NF-e · NFC-e · NFS-e",
      height: 150,
      chart: null,
      empty: {title: "Aguardando dados de agregação da API", reason: "A API ainda não informa o total por modelo de documento."},
    });
    /** @type {{title:string, text?:string, tone?:string}[]} */
    const alerts = [];
    if (productionTone !== "success") {
      alerts.push({title: "Produção bloqueada", text: "A emissão real só é liberada depois que o sistema comprovar as condições e houver aprovação humana.", tone: "warning"});
    }
    // Só pendências reais da configuração. Indicadores de recurso por perfil (ex.: dossiê do contador,
    // Central de Economia Fiscal) não são alerta: dizem apenas se aquela tela existe para esta sessão.
    if (projection.organization_onboarded === false) alerts.push({title: "Organização ainda não cadastrada", text: "Conclua a configuração inicial para usar o portal.", tone: "warning"});
    else if (projection.basic_onboarding_complete === false) alerts.push({title: "Configuração inicial incompleta", text: "Cadastre ao menos uma unidade para operar.", tone: "warning"});
    if (projection.capability_readiness_configured === false) alerts.push({title: "Autoridade de capacidades não configurada", text: "A tela Capacidades fica bloqueada até essa configuração.", tone: "warning"});
    if (projection.fiscal_operation_executor_configured === false) alerts.push({title: "Executor fiscal não configurado", text: "Nenhuma operação fiscal pode ser executada neste servidor.", tone: "danger"});
    if (!operations.length) alerts.push({title: "Nenhuma operação fiscal configurada", text: "Configure certificado e provedor para habilitar a emissão.", tone: "danger"});
    const alertCard = ui().chartCard({
      title: "Alertas operacionais", subtitle: "Estado comprovado pela API", height: 240,
      chart: alerts.length ? ui().alertList(alerts.slice(0, 6)) : null,
      empty: {title: "Nenhum alerta", reason: "O sistema não retornou pendências para este escopo."},
    });
    const health = ui().chartCard({
      title: "Ambientes por unidade", subtitle: "Homologação e produção habilitadas em cada unidade", height: 240,
      chart: units.length ? ui().meters(units.slice(0, 6).map((/** @type {any} */ unit) => {
        const environments = list(unit.environments);
        const production = environments.includes("production"), homologation = environments.includes("homologation");
        const value = production && homologation ? "Homologação e produção" : production ? "Só produção" : homologation ? "Só homologação" : "Nenhum ambiente";
        return {label: String(unit.display_name || unit.unit_id), value, ratio: environments.length / 2, tone: production ? "success" : "primary"};
      })) : null,
      empty: {title: "Sem unidades no escopo", reason: "A API não retornou unidades autorizadas para esta sessão."},
    });
    workspace.prepend(section(kpis, grid("nf-chart-grid nf-even", alertCard, health), grid("nf-chart-grid nf-even", emissions, mix)));
  }

  /* ---------------- Documentos ---------------- */
  /** @param {{article:HTMLElement, anchor:HTMLElement|null}} host @param {Record<string, unknown>[]} rows @param {Helpers} helpers */
  function documents(host, rows, helpers) {
    const states = countBy(rows, rowState);
    const lifecycle = rows.filter((/** @type {Record<string, unknown>} */ row) => row.record_type === "lifecycle").length;
    const archived = rows.filter((/** @type {Record<string, unknown>} */ row) => row.record_type === "archive").length;
    const kpis = grid("nf-kpi-grid",
      ui().kpiCard({label: "Registros nesta página", value: ui().format.integer(rows.length), hint: "Até 100 por página"}),
      ui().kpiCard({label: "Ciclos de vida", value: ui().format.integer(lifecycle), hint: "Estado do documento"}),
      ui().kpiCard({label: "Arquivos imutáveis", value: ui().format.integer(archived), hint: "XML e PDF arquivados"}),
      ui().kpiCard({label: "Estados distintos", value: ui().format.integer(states.length), hint: "Nesta página"}),
    );
    const byState = ui().chartCard({
      title: "Volume por estado", subtitle: PAGE_NOTE, height: Math.max(120, states.length * 30 + 10),
      render: (/** @type {number} */ width) => charts().hbar({width, items: states.map(([key, value]) => ({label: helpers.displayField("state", key), value, tone: ui().toneOf(key)}))}),
      empty: {title: "Sem registros nesta página"},
    });
    const totals = ui().chartCard({
      title: "Total por modelo e situação no período", subtitle: "NF-e · NFC-e · NFS-e", height: 160,
      chart: null, empty: {title: "Aguardando dados de agregação da API", reason: AGGREGATION_GAP},
    });
    const table = tableCard("Documentos", rows, helpers, ["queryFiscalDocument", "cancelFiscalDocument", "reconcileFiscalOperation"]);
    insert(host, section(kpis, grid("nf-chart-grid", byState, totals), table), table);
  }

  /** @param {string} title @param {Record<string, unknown>[]} rows @param {Helpers} helpers @param {string[]} operations */
  function tableCard(title, rows, helpers, operations) {
    const recordTypes = countBy(rows, (/** @type {Record<string, unknown>} */ row) => row.record_type).map(([key]) => ({value: key, label: helpers.displayField("record_type", key)}));
    const states = countBy(rows, rowState).map(([key]) => ({value: key, label: helpers.displayField("state", key)}));
    const card = document.createElement("article");
    card.className = "nf-card";
    const head = document.createElement("div");
    head.className = "nf-card-head";
    const heading = document.createElement("div");
    const h3 = document.createElement("h3");
    h3.className = "nf-card-title"; h3.textContent = title;
    const sub = document.createElement("p");
    sub.className = "nf-card-subtitle";
    sub.textContent = "Clique em uma linha para ver os detalhes e as ações permitidas.";
    heading.append(h3, sub);
    head.append(heading);
    card.append(head, ui().dataTable({
      ariaLabel: title,
      rows,
      pageSize: 15,
      scopeNote: "página atual",
      filters: [
        {key: "record_type", label: "Tipo de registro", options: recordTypes, value: (/** @type {Record<string, unknown>} */ row) => String(row.record_type ?? "")},
        {key: "state", label: "Estado", options: states, value: (/** @type {Record<string, unknown>} */ row) => String(rowState(row) ?? "")},
      ],
      columns: [
        {key: "id", label: "Registro", render: (/** @type {Record<string, unknown>} */ row) => rowIdentity(row)},
        {key: "record_type", label: "Tipo", render: (/** @type {Record<string, unknown>} */ row) => helpers.displayField("record_type", row.record_type)},
        {key: "state", label: "Estado", render: (/** @type {Record<string, unknown>} */ row) => {
          const state = rowState(row);
          return state === null ? "—" : ui().statusBadge(helpers.displayField(row.state !== undefined ? "state" : "status", state), ui().toneOf(state));
        }},
        {key: "unit_id", label: "Unidade", render: (/** @type {Record<string, unknown>} */ row) => helpers.displayField("unit_id", row.unit_id)},
        {key: "environment", label: "Ambiente", render: (/** @type {Record<string, unknown>} */ row) => helpers.displayField("environment", row.environment)},
        {key: "date", label: "Data", render: (/** @type {Record<string, unknown>} */ row) => ui().format.date(rowDate(row))},
      ],
      onRowClick: (/** @type {Record<string, unknown>} */ row) => openRowDrawer(row, helpers, operations, title),
      rowLabel: (/** @type {Record<string, unknown>} */ row) => rowIdentity(row),
      emptyText: "Nenhum registro nesta página do escopo autorizado.",
    }));
    return card;
  }

  /** Insere a camada visual antes da lista detalhada existente.
   * Com `table`, a lista antiga vira a visão "Cartões" e a tabela é a visão padrão.
   * @param {{article:HTMLElement, anchor:HTMLElement|null}} host @param {HTMLElement} node @param {HTMLElement} [table] */
  function insert(host, node, table) {
    if (!host.anchor || !host.anchor.isConnected) { host.article.append(node); return; }
    const heading = document.createElement("p");
    heading.className = "nf-legacy-heading";
    heading.textContent = "Registros detalhados";
    host.anchor.before(node, heading);
    if (!table) return;
    const legacy = host.anchor;
    const tableBody = table.querySelector(".nf-data-table");
    const head = table.querySelector(".nf-card-head");
    if (!(tableBody instanceof HTMLElement) || !head) return;
    const switcher = document.createElement("div");
    switcher.className = "nf-view-switch";
    switcher.setAttribute("role", "group");
    switcher.setAttribute("aria-label", "Forma de exibição");
    const asTable = document.createElement("button");
    const asCards = document.createElement("button");
    asTable.type = asCards.type = "button";
    asTable.textContent = "Tabela"; asCards.textContent = "Cartões";
    /** @param {boolean} cards */
    const show = (cards) => {
      asTable.setAttribute("aria-pressed", String(!cards));
      asCards.setAttribute("aria-pressed", String(cards));
      tableBody.hidden = cards;
      legacy.hidden = !cards;
      heading.hidden = !cards;
      legacy.classList.add("nf-legacy-list");
    };
    asTable.addEventListener("click", () => show(false));
    asCards.addEventListener("click", () => show(true));
    switcher.append(asTable, asCards);
    head.append(switcher);
    show(false);
  }

  /* ---------------- Conciliação e Erros ---------------- */
  /** @param {any} host @param {Record<string, unknown>[]} rows @param {Helpers} helpers @param {string} viewId */
  function reconciliation(host, rows, helpers, viewId) {
    /** @type {Map<string, number>} */
    const causes = new Map();
    for (const row of rows) {
      const codes = [...list(row.issue_codes), ...(row.rejection_code ? [row.rejection_code] : [])];
      for (const code of codes) causes.set(String(code), (causes.get(String(code)) || 0) + 1);
    }
    const items = Array.from(causes.entries()).map(([label, value]) => ({label: helpers.displayField("issue_codes", label), value}));
    const states = countBy(rows, rowState);
    const severity = {danger: 0, warning: 0, other: 0};
    for (const [key, value] of states) {
      const tone = ui().toneOf(key);
      if (tone === "danger") severity.danger += value; else if (tone === "warning") severity.warning += value; else severity.other += value;
    }
    const kpis = grid("nf-kpi-grid",
      ui().kpiCard({label: "Registros nesta página", value: ui().format.integer(rows.length), hint: "Até 100 por página"}),
      ui().kpiCard({label: "Críticos", value: ui().format.integer(severity.danger), hint: "Rejeição ou erro", tone: "danger"}),
      ui().kpiCard({label: "Em atenção", value: ui().format.integer(severity.warning), hint: "Pendente ou em revisão", tone: "warning"}),
      ui().kpiCard({label: "Causas distintas", value: ui().format.integer(items.length), hint: "Códigos informados pela API"}),
    );
    const paretoCard = ui().chartCard({
      title: "Pareto das causas", subtitle: PAGE_NOTE, height: 250,
      render: (/** @type {number} */ width) => charts().pareto({width, items}),
      legend: [{label: "Ocorrências", tone: "danger"}, {label: "% acumulado", tone: "warning"}],
      empty: {title: "Nenhuma causa informada nesta página", reason: "A API não retornou códigos de rejeição ou de divergência para estes registros."},
    });
    const period = ui().chartCard({
      title: "Causas no período", subtitle: "Por código cStat e erro municipal", height: 160,
      chart: null, empty: {title: "Aguardando dados de agregação da API", reason: AGGREGATION_GAP},
    });
    const title = viewId === "errors" ? "Erros e rejeições" : "Conciliação";
    const table = tableCard(title, rows, helpers, viewId === "errors" ? ["queryFiscalDocument"] : ["reconcileFiscalOperation", "queryFiscalDocument"]);
    insert(host, section(kpis, grid("nf-chart-grid", paretoCard, period), table), table);
  }

  /* ---------------- Empresas & Certificados ---------------- */
  /** @param {any} host @param {Record<string, unknown>[]} rows @param {Helpers} helpers */
  function companies(host, rows, helpers) {
    const units = list(helpers.bootstrap?.projection?.authorized_units);
    const environments = units.reduce((sum, unit) => sum + list(unit.environments).length, 0);
    const kpis = grid("nf-kpi-grid",
      ui().kpiCard({label: "Empresas", value: ui().format.integer(rows.length), hint: "No escopo autorizado"}),
      ui().kpiCard({label: "Unidades", value: ui().format.integer(units.length), hint: "Autorizadas na sessão"}),
      ui().kpiCard({label: "Ambientes habilitados", value: ui().format.integer(environments), hint: "Homologação e produção"}),
      ui().kpiCard({label: "Certificados A1", value: "Ver Certificados", hint: "Segredos nunca são exibidos"}),
    );
    const unitTable = document.createElement("article");
    unitTable.className = "nf-card";
    const h3 = document.createElement("h3");
    h3.className = "nf-card-title"; h3.textContent = "Unidades autorizadas";
    unitTable.append(h3, ui().dataTable({
      ariaLabel: "Unidades autorizadas",
      rows: units,
      pageSize: 10,
      columns: [
        {key: "unit_id", label: "Unidade"},
        {key: "display_name", label: "Nome"},
        {key: "environments", label: "Ambientes", render: (/** @type {any} */ unit) => {
          const box = document.createElement("span");
          for (const environment of list(unit.environments)) {
            box.append(ui().statusBadge(helpers.displayField("environment", environment), environment === "production" ? "success" : "primary"), document.createTextNode(" "));
          }
          return box;
        }},
      ],
      emptyText: "A API não retornou unidades autorizadas.",
    }));
    insert(host, section(kpis, unitTable));
  }

  /** Barra de validade do A1, a partir da data lida no cofre.
   * @param {HTMLElement} after @param {unknown} expiresAt */
  function a1Validity(after, expiresAt) {
    const next = after.nextElementSibling;
    if (next && next.classList.contains("nf-a1-validity")) next.remove();
    const expiry = typeof expiresAt === "string" ? new Date(expiresAt) : null;
    if (!expiry || Number.isNaN(expiry.getTime())) return;
    const days = Math.floor((expiry.getTime() - Date.now()) / 86400000);
    const tone = days < 0 ? "danger" : days <= 30 ? "warning" : "success";
    const label = days < 0 ? "Vencido" : `${ui().format.integer(days)} dias restantes`;
    const box = document.createElement("div");
    box.className = "nf-a1-validity";
    box.append(ui().meters([{label: `Validade do A1 até ${ui().format.date(expiry)}`, value: label, ratio: Math.max(0, Math.min(1, days / 365)), tone}]));
    after.after(box);
  }

  /* ---------------- Reforma Tributária ---------------- */
  /** @param {any} host @param {Record<string, unknown>[]} rows @param {Helpers} helpers */
  function taxReform(host, rows, helpers) {
    const issuer = rows.find((/** @type {Record<string, unknown>} */ row) => row.record_type === "rtc_issuer");
    if (!issuer) return;
    const profile = issuer.status === "profile_effective";
    const regime = String(issuer.federal_regime_status ?? "");
    const regimeDeclared = /declared|effective|vigente/i.test(regime) && !/not_|missing|required/i.test(regime);
    const checks = ui().checklist([
      {title: "Perfil fiscal vigente", text: profile ? "Encontrado na unidade e no ambiente selecionados." : "Ainda não configurado.", state: profile ? "success" : "warning"},
      {title: "Regime federal declarado", text: helpers.displayField("federal_regime_status", issuer.federal_regime_status ?? "declaration_not_configured"), state: regimeDeclared ? "success" : "warning"},
      {title: "Cálculo RTC certificado", text: helpers.displayField("calculation_status", issuer.calculation_status), state: issuer.calculation_status === "certified" ? "success" : "warning"},
      {title: "Base legal", text: "EC 132/2023 e LC 214/2025; datas e fatores fixados na Constituição (ADCT 125 a 129).", state: "neutral"},
    ]);
    const checklistCard = ui().chartCard({title: "Checklist normativo", subtitle: "Estado lido da fonte fiscal canônica", height: 220, chart: checks});
    const chartHost = document.createElement("div");
    const transition = ui().chartCard({
      title: "Transição 2026 → 2033", subtitle: "Alíquotas de CBS e IBS por ano, quando publicadas", height: 250,
      chart: chartHost,
    });
    if (helpers.rtcTimeline && profile) {
      const load = document.createElement("button");
      load.type = "button"; load.className = "ghost"; load.textContent = "Montar a transição da empresa";
      const feedback = document.createElement("p");
      feedback.className = "nf-chart-note"; feedback.setAttribute("role", "status");
      chartHost.append(ui().emptyState("Transição ainda não carregada", "Use o botão para ler a linha do tempo da empresa na API (projeção informativa)."), load, feedback);
      load.addEventListener("click", async () => {
        load.disabled = true; feedback.textContent = "Montando a linha do tempo…";
        try {
          const now = new Date();
          const competence = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-01`;
          const data = await helpers.rtcTimeline?.(competence);
          if (!chartHost.isConnected) return;
          chartHost.replaceChildren();
          renderTransition(chartHost, data);
        } catch (error) {
          feedback.textContent = error instanceof Error ? error.message : "Não foi possível montar a linha do tempo.";
        } finally { load.disabled = false; }
      });
    } else {
      chartHost.append(ui().emptyState("Transição indisponível", profile
        ? "A linha do tempo exige permissão de auditoria e uma unidade selecionada."
        : "Configure o perfil fiscal vigente para ver a transição da empresa."));
    }
    insert(host, section(grid("nf-chart-grid", transition, checklistCard)));
  }

  /** @param {HTMLElement} chartHost @param {any} data */
  function renderTransition(chartHost, data) {
    const years = list(data?.years);
    /** @param {unknown} value */
    const rate = (value) => { const number = Number(value); return value === null || value === undefined || value === "" || !Number.isFinite(number) ? null : number; };
    const chart = charts().stackedColumns({
      width: chartHost.clientWidth || 640,
      labels: years.map((/** @type {any} */ row) => String(row.year)),
      series: [
        {name: "CBS (%)", tone: "primary", values: years.map((/** @type {any} */ row) => rate(row?.cbs?.rate))},
        {name: "IBS UF (%)", tone: "success", values: years.map((/** @type {any} */ row) => rate(row?.ibs?.state))},
        {name: "IBS município (%)", tone: "violet", values: years.map((/** @type {any} */ row) => rate(row?.ibs?.municipal))},
      ],
      format: (/** @type {number} */ n) => `${n.toLocaleString("pt-BR", {maximumFractionDigits: 2})}%`,
      pendingLabel: "pendente",
    });
    if (!chart) {
      chartHost.append(ui().emptyState("Alíquotas ainda não publicadas", "A API não retornou alíquotas numéricas para a transição; os anos aparecem como pendentes."));
      return;
    }
    chartHost.append(chart);
    const legend = document.createElement("div");
    legend.className = "nf-chart-legend";
    for (const [label, tone] of [["CBS", "primary"], ["IBS UF", "success"], ["IBS município", "violet"]]) {
      const entry = document.createElement("span");
      const key = document.createElement("i"); key.className = `nf-key-${tone}`;
      entry.append(key, document.createTextNode(label));
      legend.append(entry);
    }
    const note = document.createElement("p");
    note.className = "nf-chart-note";
    note.textContent = "PIS/Cofins, ICMS e ISS aparecem como situação na Central de Economia Fiscal; a API não envia alíquota numérica para eles. Projeção informativa, revisão humana obrigatória.";
    chartHost.append(legend, note);
    const tableData = /** @type {any} */ (chart).nfTable;
    if (tableData) chartHost.append(ui().dataDetails(tableData));
  }

  /* ---------------- Cobertura Municipal 2026 ---------------- */
  /** @param {HTMLElement} workspace */
  function coverage(workspace) {
    const article = document.createElement("article");
    article.className = "panel full";
    const header = document.createElement("div");
    header.className = "panel-header";
    const heading = document.createElement("div");
    const eyebrow = document.createElement("p");
    eyebrow.className = "eyebrow"; eyebrow.textContent = "Cobertura Municipal 2026";
    const h2 = document.createElement("h2");
    h2.textContent = "Cobertura por UF e município";
    heading.append(eyebrow, h2);
    header.append(heading);
    const reason = "A API ainda não oferece a consulta da matriz de cobertura municipal. Nenhum dado é mostrado até que ela exista.";
    const map = ui().chartCard({title: "Mapa das 27 UFs", subtitle: "Municípios cobertos por UF", height: 330,
      render: (/** @type {number} */ width) => charts().tileMap({width, label: "Mapa das 27 UFs sem dados de cobertura"}),
      note: "Todas as UFs aparecem neutras: sem dados da API."});
    const regions = ui().chartCard({title: "Municípios por região", subtitle: "Norte · Nordeste · Centro-Oeste · Sudeste · Sul", height: 330,
      chart: null, empty: {title: "Aguardando dados de cobertura da API", reason}});
    const table = ui().chartCard({title: "Municípios", subtitle: "Busca por nome ou código IBGE, regime, data de corte, alíquota e retenção", height: 160,
      chart: null, empty: {title: "Aguardando dados de cobertura da API", reason}});
    article.append(header, section(grid("nf-chart-grid", map, regions), table));
    workspace.replaceChildren(article);
  }

  /**
   * Ponto de entrada chamado por app.js depois de renderizar uma tela.
   * Falhas na camada visual nunca interrompem a tela original.
   * @param {string} viewId @param {{article:HTMLElement, anchor:HTMLElement|null, rows:Record<string, unknown>[], helpers:Helpers}} context
   */
  function enhance(viewId, context) {
    try {
      const host = {article: context.article, anchor: context.anchor};
      if (viewId === "documents") documents(host, context.rows, context.helpers);
      else if (viewId === "reconciliation" || viewId === "errors") reconciliation(host, context.rows, context.helpers, viewId);
      else if (viewId === "companies") companies(host, context.rows, context.helpers);
      else if (viewId === "tax-reform") taxReform(host, context.rows, context.helpers);
      else target.NFUI.operations?.enhance(viewId, host, context.rows, context.helpers);
    } catch {
      // A tela original continua completa mesmo que a camada visual falhe.
    }
  }

  /** @param {HTMLElement} workspace @param {Helpers} helpers */
  function safeOverview(workspace, helpers) {
    try { overview(workspace, helpers); } catch { /* a visão original permanece */ }
  }

  target.NFUI = target.NFUI || {};
  target.NFUI.views = {enhance, overview: safeOverview, coverage, a1Validity,
    // Peças compartilhadas com a Fase 3 (Emissão, Operações e Auditoria), sem duplicar código.
    kit: {section, grid, countBy, list, insert, tableCard, technicalLog, AGGREGATION_GAP, PAGE_NOTE}};
})();
