/*
 * NFCore — Fase 2 da modernização de UI: módulos centrais.
 * Folha, Motor Fiscal Core, Cognitivo, Sentinela Normativo, Benefícios,
 * Recuperação Tributária e Uso. Apresentação apenas: lê endpoints que já
 * existem (por funções entregues por app.js) e nunca inventa números.
 * Gráficos sem endpoint de agregação ficam em estado vazio.
 */
(function () {
  "use strict";
  const target = /** @type {any} */ (window);
  const GAP = "A API ainda não oferece este total. O gráfico será ligado quando houver uma consulta de leitura para ele.";

  /**
   * @typedef {{
   *   fieldLabel:(key:string)=>string,
   *   displayField:(key:string, value:unknown)=>string,
   *   bootstrap:any,
   *   unit:string,
   *   environment:string,
   *   read:(path:string, params?:Record<string,string>)=>Promise<any>,
   *   economy:(path:string, body:Record<string, unknown>)=>Promise<any>,
   *   isCurrent:()=>boolean,
   *   navigate:(viewId:string)=>void,
   *   legacy:{payroll:(host:HTMLElement)=>void},
   * }} ModuleHelpers
   */

  function ui() { return target.NFUI.ui; }
  function charts() { return target.NFUI.charts; }

  /** @param {unknown} value */
  const list = (value) => Array.isArray(value) ? value : [];

  /** @param {string} className @param {...Node} children */
  function grid(className, ...children) {
    const box = document.createElement("div");
    box.className = className;
    box.append(...children);
    return box;
  }

  /** @param {...Node} children */
  function section(...children) {
    const box = document.createElement("section");
    box.className = "nf-section";
    box.setAttribute("aria-label", "Resumo visual");
    box.append(...children);
    return box;
  }

  /** @param {string} text @param {string} [className] */
  function button(text, className = "ghost") {
    const node = document.createElement("button");
    node.type = "button"; node.className = className; node.textContent = text;
    return node;
  }

  /** Mensagem de erro sem detalhe técnico.
   * @param {unknown} error */
  function errorText(error) {
    return error instanceof Error && error.message ? error.message : "Não foi possível carregar os dados agora.";
  }

  /** Cartão que carrega dados sob demanda e troca o estado vazio pelo conteúdo.
   * @param {HTMLElement} host @param {string} loadingText */
  function loading(host, loadingText) {
    host.replaceChildren(ui().skeleton(3));
    const status = document.createElement("p");
    status.className = "nf-chart-note"; status.setAttribute("role", "status"); status.textContent = loadingText;
    host.append(status);
  }

  /** Centavos inteiros (número ou texto) para número seguro; nulo se inválido.
   * @param {unknown} value */
  function cents(value) {
    const raw = typeof value === "number" ? value : typeof value === "string" && /^-?\d+$/.test(value) ? Number(value) : NaN;
    return Number.isSafeInteger(raw) ? raw : null;
  }

  /** Competência padrão da Central de Economia: mês anterior em America/Sao_Paulo. */
  function previousCompetence() {
    const parts = new Intl.DateTimeFormat("en-CA", {timeZone: "America/Sao_Paulo", year: "numeric", month: "2-digit"}).formatToParts(new Date());
    const year = Number(parts.find((p) => p.type === "year")?.value);
    const month = Number(parts.find((p) => p.type === "month")?.value);
    return new Date(Date.UTC(year, month - 2, 1)).toISOString().slice(0, 10);
  }

  /* ---------------- Uso, quotas e cobrança (tela existente "usage") ---------------- */
  /** @param {{article:HTMLElement, anchor:HTMLElement|null}} host @param {Record<string, unknown>[]} rows @param {ModuleHelpers} helpers */
  function usage(host, rows, helpers) {
    const metered = rows.filter((row) => typeof row.used === "number");
    const limited = metered.filter((row) => typeof row.limit === "number" && row.limit > 0);
    const near = limited.filter((row) => /** @type {number} */ (row.used) / /** @type {number} */ (row.limit) >= 0.8);
    const kpis = grid("nf-kpi-grid",
      ui().kpiCard({label: "Indicadores medidos", value: ui().format.integer(metered.length), hint: "Lidos da autoridade comercial"}),
      ui().kpiCard({label: "Com teto definido", value: ui().format.integer(limited.length), hint: "Plano com limite"}),
      ui().kpiCard({label: "Acima de 80% do teto", value: ui().format.integer(near.length), hint: "Atenção ao consumo", tone: near.length ? "warning" : "success"}),
      ui().kpiCard({label: "Sem teto", value: ui().format.integer(metered.length - limited.length), hint: "Sem limite no plano"}),
    );
    const meters = ui().chartCard({
      title: "Consumo x teto", subtitle: "Emissões, armazenamento e demais indicadores do plano",
      height: Math.max(140, metered.length * 46),
      chart: metered.length ? ui().meters(metered.map((row) => {
        const used = /** @type {number} */ (row.used);
        const limit = typeof row.limit === "number" && row.limit > 0 ? row.limit : null;
        const ratio = limit ? used / limit : 0;
        return {
          label: helpers.displayField("metric_id", row.metric_id),
          value: limit ? `${ui().format.integer(used)} de ${ui().format.integer(limit)}` : `${ui().format.integer(used)} · sem teto`,
          ratio, tone: !limit ? "" : ratio >= 1 ? "danger" : ratio >= 0.8 ? "warning" : "success",
        };
      })) : null,
      empty: {title: "Nenhum indicador medido", reason: "A autoridade comercial não retornou consumo para este escopo."},
    });
    const history = ui().chartCard({
      title: "Histórico mensal", subtitle: "Consumo por mês", height: 160,
      chart: null, empty: {title: "Aguardando dados de agregação da API", reason: GAP},
    });
    insertBefore(host, section(kpis, grid("nf-chart-grid", meters, history)));
  }

  /** @param {{article:HTMLElement, anchor:HTMLElement|null}} host @param {HTMLElement} node */
  function insertBefore(host, node) {
    if (host.anchor && host.anchor.isConnected) {
      const heading = document.createElement("p");
      heading.className = "nf-legacy-heading";
      heading.textContent = "Registros detalhados";
      host.anchor.before(node, heading);
    } else {
      host.article.append(node);
    }
  }

  /* ---------------- Motor Fiscal Core ---------------- */
  /** @param {HTMLElement} article @param {ModuleHelpers} helpers */
  async function core(article, helpers) {
    const body = document.createElement("div");
    article.append(body);
    loading(body, "Lendo a composição do motor fiscal…");
    /** @type {any} */
    let profile;
    try { profile = await helpers.read("/runtime/profile"); } catch (error) {
      if (!helpers.isCurrent()) return;
      body.replaceChildren(ui().emptyState("Composição do motor fiscal indisponível", errorText(error)));
      return;
    }
    if (!helpers.isCurrent()) return;
    const handlers = list(profile?.fiscal_operation_handlers_configured);
    /** @type {{label:string, key:string, ok:boolean, detail:string}[]} */
    const nodes = [
      {label: "API", key: "portal_executor_configured", ok: profile?.portal_executor_configured === true, detail: "Executor do portal configurado"},
      {label: "Validador", key: "fiscal_operation_handlers_configured", ok: handlers.length > 0, detail: `${handlers.length} operação(ões) fiscal(is) composta(s)`},
      {label: "SEFAZ", key: "fiscal_provider_transport_real_configured", ok: profile?.fiscal_provider_transport_real_configured === true, detail: "Transporte fiscal real configurado"},
      {label: "ADN", key: "fiscal_runtime_external_execution_ready", ok: profile?.fiscal_runtime_external_execution_ready === true, detail: "Execução externa completa (NF-e e NFS-e Nacional)"},
      {label: "Cofre", key: "fiscal_external_secret_client_configured", ok: profile?.fiscal_external_secret_client_configured === true, detail: "Cofre A1 configurado"},
    ];
    const pipeline = document.createElement("ol");
    pipeline.className = "nf-pipeline";
    pipeline.setAttribute("aria-label", "Fluxo fiscal");
    for (const node of nodes) {
      const item = document.createElement("li");
      item.className = `nf-pipeline-node ${node.ok ? "success" : "warning"}`;
      const title = document.createElement("strong"); title.textContent = node.label;
      const detail = document.createElement("span"); detail.textContent = node.detail;
      item.append(title, ui().statusBadge(node.ok ? "Configurado" : "Não configurado", node.ok ? "success" : "warning"), detail);
      item.title = "Informação técnica: " + node.key;
      pipeline.append(item);
    }
    const kpis = grid("nf-kpi-grid",
      ui().kpiCard({label: "Nós configurados", value: `${nodes.filter((n) => n.ok).length} de ${nodes.length}`, hint: "Composição do motor fiscal"}),
      ui().kpiCard({label: "Operações fiscais ativas", value: ui().format.integer(handlers.length), hint: "Operações que o servidor executa"}),
      ui().kpiCard({label: "Latência p50 / p95", value: "—", hint: "Aguardando métricas da API"}),
      ui().kpiCard({label: "Taxa de sucesso", value: "—", hint: "Aguardando métricas da API"}),
    );
    const pipelineCard = ui().chartCard({title: "Fluxo fiscal", subtitle: "API → Validador → SEFAZ → ADN → Cofre", height: 150, chart: pipeline,
      note: "Mostra a configuração do servidor, não a homologação de documentos de nenhum cliente."});
    const throughput = ui().chartCard({title: "Volume processado", subtitle: "Documentos processados por período", height: 200,
      chart: null, empty: {title: "Aguardando métricas da API", reason: GAP}});
    const events = ui().chartCard({title: "Eventos recentes", subtitle: "Ver Documentos, Emissões e Conciliação para os eventos por unidade", height: 200,
      chart: null, empty: {title: "Sem lista consolidada de eventos", reason: "Os eventos continuam nas telas de Documentos, Emissões e Conciliação, por unidade."}});
    body.replaceChildren(section(kpis, pipelineCard, grid("nf-chart-grid nf-even", throughput, events)));
  }

  /* ---------------- Cognitivo ---------------- */
  /** @param {HTMLElement} article @param {ModuleHelpers} helpers */
  function cognitive(article, helpers) {
    const gauges = ["Confiança da pré-auditoria", "Confiança da classificação"].map((title) => ui().chartCard({
      title, subtitle: "Medidor radial", height: 180,
      chart: null, empty: {title: "Aguardando métricas da API", reason: "As métricas do cognitivo existem só na API do FM Command; o portal ainda não as expõe."},
    }));
    const anomalies = ui().chartCard({title: "Anomalias detectadas x resolvidas", subtitle: "Por período", height: 200,
      chart: null, empty: {title: "Aguardando dados de agregação da API", reason: GAP}});
    const precision = ui().chartCard({title: "Precisão por categoria tributária", subtitle: "ICMS · ISS · PIS/Cofins · IBS/CBS", height: 200,
      chart: null, empty: {title: "Aguardando dados de agregação da API", reason: GAP}});
    const actions = document.createElement("div");
    actions.className = "nf-alerts";
    const recommendation = ui().alertList([
      {title: "Assistente fiscal consultivo em Erros", text: "Explica rejeições e falhas com base nos registros da unidade. Só orienta; qualquer ação exige decisão humana.", tone: "warning"},
      {title: "Assistente fiscal consultivo em Conciliação", text: "Explica divergências entre o estado interno e o provedor.", tone: "primary"},
    ]);
    const toErrors = button("Abrir Erros");
    toErrors.addEventListener("click", () => helpers.navigate("errors"));
    const toReconciliation = button("Abrir Conciliação");
    toReconciliation.addEventListener("click", () => helpers.navigate("reconciliation"));
    const buttons = grid("dialog-actions", toErrors, toReconciliation);
    actions.append(recommendation, buttons);
    const recommendations = ui().chartCard({title: "Recomendações", subtitle: "Onde o cognitivo já atende hoje", height: 220, chart: actions});
    article.append(section(grid("nf-chart-grid nf-even", ...gauges), grid("nf-chart-grid nf-even", anomalies, precision), recommendations));
  }

  /* ---------------- Sentinela Normativo ---------------- */
  /** @param {HTMLElement} article @param {ModuleHelpers} helpers */
  async function sentinel(article, helpers) {
    const body = document.createElement("div");
    article.append(body);
    if (!helpers.unit) { body.append(ui().emptyState("Nenhuma unidade autorizada", "Selecione uma unidade para ler o radar normativo.")); return; }
    loading(body, "Lendo o radar normativo e o índice das UFs…");
    const [radar, states] = await Promise.allSettled([
      helpers.read("/v1/portal/cognitive/economy/normative-alerts", {unit_id: helpers.unit, environment: helpers.environment}),
      helpers.read("/v1/portal/cognitive/economy/state-jurisdictions", {unit_id: helpers.unit}),
    ]);
    if (!helpers.isCurrent()) return;
    const data = radar.status === "fulfilled" ? radar.value : null;
    const index = states.status === "fulfilled" ? states.value : null;
    const alerts = list(data?.alerts).slice().sort((a, b) => String(b.observed_at || "").localeCompare(String(a.observed_at || "")));
    const sources = list(data?.sources);
    const observed = sources.filter((s) => s.status === "observed").length;
    const kpis = grid("nf-kpi-grid",
      ui().kpiCard({label: "Alertas para revisão", value: data ? ui().format.integer(alerts.length) : "—", hint: "Sinais de portais públicos"}),
      ui().kpiCard({label: "Fontes observadas", value: data ? `${observed} de ${sources.length}` : "—", hint: "Atualizadas em até 48 h"}),
      ui().kpiCard({label: "Categorias", value: data ? ui().format.integer(new Set(alerts.map((a) => a.category)).size) : "—", hint: "Legislação, anistia, Refis…"}),
      ui().kpiCard({label: "UFs com atos revisados", value: index ? `${list(index.uf).filter((u) => u.state_acts_reviewed === true).length} de ${list(index.uf).length}` : "—", hint: "Índice estadual do ICMS"}),
    );
    const heatmap = ui().chartCard({title: "Mapa regulatório por UF", subtitle: "Atos estaduais revisados no índice do ICMS", height: 330,
      render: index ? (/** @type {number} */ width) => charts().tileMap({width, label: "Atos estaduais revisados por UF", values: Object.fromEntries(list(index.uf).map((u) => [u.uf, {
        tone: u.benefits_homologated === true ? "success" : u.state_acts_reviewed === true ? "primary" : "warning",
        title: `${u.name}: ${u.benefits_homologated === true ? "benefícios homologados" : u.state_acts_reviewed === true ? "atos revisados" : "atos ainda não revisados"}`,
      }]))}) : undefined,
      legend: [{label: "Ainda não revisado", tone: "warning"}, {label: "Atos revisados", tone: "primary"}, {label: "Homologado", tone: "success"}],
      empty: {title: "Índice das UFs indisponível", reason: states.status === "rejected" ? errorText(states.reason) : undefined}});
    const timeline = ui().chartCard({title: "Linha do tempo", subtitle: "Sinais mais recentes primeiro", height: 330,
      chart: alerts.length ? ui().alertList(alerts.slice(0, 8).map((a) => ({
        title: `${ui().format.date(a.observed_at)} · ${helpers.displayField("category", a.category)}`,
        text: `Fonte: ${String(a.source || "—")}. Revisão contábil obrigatória; não comprova vigência.`,
        tone: a.source_current === true ? "warning" : "primary",
      }))) : null,
      empty: data ? {title: "Nenhum sinal no radar", reason: "As fontes monitoradas não registraram sinais para revisão."}
        : {title: "Radar normativo indisponível", reason: radar.status === "rejected" ? errorText(radar.reason) : undefined}});
    const availability = ui().chartCard({title: "Disponibilidade das fontes", subtitle: "Portais públicos monitorados", height: Math.max(140, sources.length * 46),
      chart: sources.length ? ui().meters(sources.map((s) => ({
        label: String(s.source), value: s.status === "observed" ? `Observada em ${ui().format.date(s.checked_at)}` : "Indisponível ou desatualizada",
        ratio: s.status === "observed" ? 1 : 0.15, tone: s.status === "observed" ? "success" : "warning",
      }))) : null,
      empty: {title: "Sem fontes para mostrar"}});
    const note = document.createElement("p");
    note.className = "nf-chart-note";
    note.textContent = typeof data?.disclaimer === "string" ? data.disclaimer : "Sinais públicos para revisão contábil; não são aprovação fiscal.";
    body.replaceChildren(section(kpis, grid("nf-chart-grid nf-even", heatmap, timeline), availability, note));
  }

  /* ---------------- Benefícios e Isenções ---------------- */
  /** @param {HTMLElement} article @param {ModuleHelpers} helpers */
  async function benefits(article, helpers) {
    const body = document.createElement("div");
    article.append(body);
    if (!helpers.unit) { body.append(ui().emptyState("Nenhuma unidade autorizada", "Selecione uma unidade para consultar os catálogos.")); return; }
    loading(body, "Lendo os catálogos federal e estadual…");
    const [programs, states] = await Promise.allSettled([
      helpers.read("/v1/portal/cognitive/economy/federal-programs", {unit_id: helpers.unit}),
      helpers.read("/v1/portal/cognitive/economy/state-jurisdictions", {unit_id: helpers.unit}),
    ]);
    if (!helpers.isCurrent()) return;
    const federal = programs.status === "fulfilled" ? list(programs.value?.programs) : null;
    const ufs = states.status === "fulfilled" ? list(states.value?.uf) : null;
    const reviewed = ufs ? ufs.filter((u) => u.state_acts_reviewed === true).length : 0;
    const homologated = ufs ? ufs.filter((u) => u.benefits_homologated === true).length : 0;
    const kpis = grid("nf-kpi-grid",
      ui().kpiCard({label: "Programas federais no índice", value: federal ? ui().format.integer(federal.length) : "—", hint: "Fonte oficial por programa"}),
      ui().kpiCard({label: "UFs no índice estadual", value: ufs ? ui().format.integer(ufs.length) : "—", hint: "Índice geográfico completo"}),
      ui().kpiCard({label: "UFs com atos revisados", value: ufs ? ui().format.integer(reviewed) : "—", hint: "Legislação estadual primária"}),
      ui().kpiCard({label: "UFs com benefícios homologados", value: ufs ? ui().format.integer(homologated) : "—", hint: "Homologação estadual", tone: homologated ? "success" : "warning"}),
    );
    const coverage = ui().chartCard({title: "Cobertura e homologação por UF", subtitle: "Quantidade de UFs em cada situação", height: 130,
      render: ufs ? (/** @type {number} */ width) => charts().hbar({width, items: [
        {label: "Atos revisados", value: reviewed, tone: "primary"},
        {label: "Benefícios homologados", value: homologated, tone: "success"},
        {label: "Ainda não revisadas", value: ufs.length - reviewed, tone: "warning"},
      ]}) : undefined,
      empty: {title: "Índice estadual indisponível", reason: states.status === "rejected" ? errorText(states.reason) : undefined}});
    const map = ui().chartCard({title: "Situação por UF", subtitle: "Índice estadual do ICMS", height: 330,
      render: ufs ? (/** @type {number} */ width) => charts().tileMap({width, label: "Situação dos benefícios estaduais por UF", values: Object.fromEntries(ufs.map((u) => [u.uf, {
        tone: u.benefits_homologated === true ? "success" : u.state_acts_reviewed === true ? "primary" : "warning",
        title: `${u.name}: ${u.benefits_homologated === true ? "benefícios homologados" : u.state_acts_reviewed === true ? "atos revisados" : "atos ainda não revisados"}`,
      }]))}) : undefined,
      legend: [{label: "Ainda não revisado", tone: "warning"}, {label: "Atos revisados", tone: "primary"}, {label: "Homologado", tone: "success"}],
      empty: {title: "Índice estadual indisponível"}});
    const catalog = document.createElement("article");
    catalog.className = "nf-card";
    const title = document.createElement("h3");
    title.className = "nf-card-title"; title.textContent = "Catálogo federal (T08)";
    const subtitle = document.createElement("p");
    subtitle.className = "nf-card-subtitle";
    subtitle.textContent = "Índice de fontes oficiais. Não é incentivo concedido; exige política revisada antes de qualquer uso.";
    catalog.append(title, subtitle);
    if (federal) {
      const taxes = Array.from(new Set(federal.map((p) => String(p.tax_code)))).sort().map((value) => ({value, label: value}));
      catalog.append(ui().dataTable({
        ariaLabel: "Catálogo federal de benefícios",
        rows: federal,
        pageSize: 12,
        filters: [{key: "tax_code", label: "Tributo", options: taxes, value: (/** @type {Record<string, unknown>} */ row) => String(row.tax_code)}],
        columns: [
          {key: "program_code", label: "Programa"},
          {key: "tax_code", label: "Tributo"},
          {key: "operation", label: "Operação"},
          {key: "legal_act", label: "Ato legal"},
        ],
        rowLabel: (/** @type {Record<string, unknown>} */ row) => `programa ${String(row.program_code)}`,
        onRowClick: (/** @type {Record<string, unknown>} */ row) => ui().drawer.open({
          eyebrow: "Benefício federal", title: String(row.program_code),
          sections: [{title: "Dados do programa", entries: [
            ["Tributo", String(row.tax_code)], ["Operação", String(row.operation)], ["Ato legal", String(row.legal_act)],
            ["Exige política revisada", row.requires_reviewed_policy === true ? "Sim" : "Não"],
          ]}],
          actions: typeof row.official_source === "string" && /^https:\/\//.test(row.official_source)
            ? [{label: "Abrir fonte oficial", href: row.official_source, external: true}] : [],
        }),
        emptyText: "Nenhum programa neste filtro.",
      }));
    } else {
      catalog.append(ui().emptyState("Catálogo federal indisponível", programs.status === "rejected" ? errorText(programs.reason) : undefined));
    }
    body.replaceChildren(section(kpis, grid("nf-chart-grid nf-even", map, coverage), catalog));
  }

  /* ---------------- Recuperação Tributária ---------------- */
  /** @param {HTMLElement} article @param {ModuleHelpers} helpers */
  function recovery(article, helpers) {
    const body = document.createElement("div");
    article.append(body);
    if (!helpers.unit) { body.append(ui().emptyState("Nenhuma unidade autorizada", "Selecione uma unidade para consultar a recuperação.")); return; }
    const competence = previousCompetence();
    const host = document.createElement("div");
    const load = button("Consultar recuperação e controle de créditos", "primary");
    const intro = ui().emptyState("Recuperação ainda não consultada",
      `Competência ${competence.slice(5, 7)}/${competence.slice(0, 4)}. Valores de simulação; nenhum crédito é reconhecido.`);
    host.append(intro, load);
    const history = ui().chartCard({title: "Evolução mensal do saldo recuperável", subtitle: "Por competência", height: 180,
      chart: null, empty: {title: "Aguardando dados de agregação da API", reason: GAP}});
    const toCenter = button("Abrir a Central de Economia Fiscal");
    toCenter.addEventListener("click", () => helpers.navigate("fiscal-economy"));
    body.append(section(host, history, toCenter));
    load.addEventListener("click", async () => {
      load.disabled = true;
      loading(host, "Revalidando históricos, saldos e vínculos fiscais…");
      try {
        const data = await helpers.economy("recovery", {unit_id: helpers.unit, environment: helpers.environment, competence});
        if (!helpers.isCurrent()) return;
        if (data?.simulation_only !== true || data?.credit_recognized !== false) throw new Error("Projeção fiscal incompatível.");
        renderRecovery(host, data, helpers);
      } catch (error) {
        if (!helpers.isCurrent()) return;
        host.replaceChildren(ui().emptyState("Não foi possível consultar a recuperação", errorText(error)), load);
      } finally { load.disabled = false; }
    });
  }

  const STAGES = /** @type {[string,string,string][]} */ ([
    ["identified", "Identificado", "primary"], ["available", "Disponível no controle de créditos", "primary"],
    ["reserved", "Reservado", "warning"], ["compensated", "Compensado", "success"], ["restituted", "Restituído", "success"],
  ]);

  /** @param {HTMLElement} host @param {any} data @param {ModuleHelpers} _helpers */
  function renderRecovery(host, data, _helpers) {
    /** @type {Record<string, number>} */
    const totals = {};
    let valid = true;
    for (const accounts of Object.values(data?.by_tax || {})) {
      for (const [account, amount] of Object.entries(/** @type {Record<string, any>} */ (accounts))) {
        const principal = cents(amount?.principal_cents);
        if (principal === null) { valid = false; continue; }
        totals[account] = (totals[account] || 0) + principal;
      }
    }
    const findings = list(data?.findings);
    const kpis = grid("nf-kpi-grid",
      ui().kpiCard({label: "Achados revisados", value: data?.findings_status === "reviewed" ? ui().format.integer(findings.length) : "—", hint: data?.findings_status === "reviewed" ? "Fonte revisada" : "Fonte indisponível; não equivale a zero"}),
      ui().kpiCard({label: "Disponível no controle de créditos", value: totals.available !== undefined ? ui().format.money(totals.available / 100) : "—", hint: "Principal, simulação"}),
      ui().kpiCard({label: "Compensado", value: totals.compensated !== undefined ? ui().format.money(totals.compensated / 100) : "—", hint: "Principal, simulação"}),
      ui().kpiCard({label: "Alertas de capacidade", value: ui().format.integer(list(data?.capacity?.alerts).length), hint: "Escopo completo", tone: list(data?.capacity?.alerts).length ? "warning" : "success"}),
    );
    const funnelItems = STAGES.filter(([key]) => totals[key] !== undefined).map(([key, label, tone]) => ({label, value: Math.max(0, totals[key] / 100), tone}));
    const funnel = ui().chartCard({title: "Ciclo de vida do crédito", subtitle: "Principal por etapa do controle de créditos (simulação)", height: 190,
      render: funnelItems.length ? (/** @type {number} */ width) => charts().hbar({width, items: funnelItems, format: (/** @type {number} */ n) => ui().format.money(n)}) : undefined,
      note: valid ? "Somatório dos tributos da competência. Nenhum crédito reconhecido." : "Algum valor do controle de créditos veio fora do formato esperado e foi deixado de fora.",
      empty: {title: "Nenhum lote registrado no recorte", reason: "O controle de créditos não tem saldos para esta competência."}});
    host.replaceChildren(section(kpis, funnel));
  }

  /* ---------------- Folha de Pagamento ---------------- */
  /** @param {HTMLElement} article @param {ModuleHelpers} helpers */
  function payroll(article, helpers) {
    const units = list(helpers.bootstrap?.projection?.authorized_units).filter((u) => list(u.environments).includes("homologation"));
    const kpis = grid("nf-kpi-grid",
      ui().kpiCard({label: "Unidades com folha", value: ui().format.integer(units.length), hint: "Habilitadas em homologação"}),
      ui().kpiCard({label: "Custo total da folha", value: "—", hint: "Aguardando dados de agregação da API"}),
      ui().kpiCard({label: "Encargos", value: "—", hint: "Aguardando dados de agregação da API"}),
      ui().kpiCard({label: "Transmissão eSocial", value: "Simulada", hint: "Sem transmissão real"}),
    );
    const byRegime = ui().chartCard({title: "Custo e encargos por regime tributário", subtitle: "Barras agrupadas por regime", height: 200,
      chart: null, empty: {title: "Aguardando dados de agregação da API", reason: GAP}});
    const checks = ui().chartCard({title: "Conformidade", subtitle: "Estado da folha no NFCore", height: 200, chart: ui().checklist([
      {title: "Dados sintéticos em homologação", text: "Sem transmissão ao eSocial ou pagamento real.", state: "warning"},
      {title: "Leiaute eSocial S-1.3", text: "Homologação externa com o eSocial ainda pendente.", state: "neutral"},
      {title: "Cadastros e cálculos", text: "Consulte e grave os cadastros no painel abaixo.", state: "neutral"},
    ])});
    article.append(section(kpis, grid("nf-chart-grid", byRegime, checks)));
    helpers.legacy.payroll(article);
  }

  /**
   * Abre um módulo da Fase 2 dentro do painel já criado por app.js.
   * @param {string} viewId @param {{article:HTMLElement, helpers:ModuleHelpers}} context
   */
  async function screen(viewId, context) {
    try {
      if (viewId === "core") await core(context.article, context.helpers);
      else if (viewId === "cognitive") cognitive(context.article, context.helpers);
      else if (viewId === "sentinel") await sentinel(context.article, context.helpers);
      else if (viewId === "benefits") await benefits(context.article, context.helpers);
      else if (viewId === "recovery") recovery(context.article, context.helpers);
      else if (viewId === "payroll") payroll(context.article, context.helpers);
      else if (viewId === "ops") await target.NFUI.operations?.screen(context.article, context.helpers);
    } catch {
      if (context.helpers.isCurrent()) context.article.append(ui().emptyState("Não foi possível montar esta tela", "Tente novamente em instantes."));
    }
  }

  /** @param {string} viewId @param {{article:HTMLElement, anchor:HTMLElement|null, rows:Record<string, unknown>[], helpers:ModuleHelpers}} context */
  function enhance(viewId, context) {
    try {
      if (viewId === "usage") usage({article: context.article, anchor: context.anchor}, context.rows, context.helpers);
    } catch { /* a tela original permanece completa */ }
  }

  target.NFUI = target.NFUI || {};
  target.NFUI.modules = {screen, enhance};
})();
