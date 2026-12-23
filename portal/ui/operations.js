/*
 * NFCore — Fase 3 da modernização de UI: Emissão assistida, Operações e Auditoria.
 * Usa só leituras que o portal já faz (superfícies "issuances", "inutilizations" e "audit")
 * e o formulário governado existente. Nada é calculado como total do período:
 * contagens são sempre "nesta página", e o que depende de agregação fica em estado vazio.
 */
(function () {
  "use strict";
  const target = /** @type {any} */ (window);

  /**
   * @typedef {{
   *   fieldLabel:(key:string)=>string,
   *   displayField:(key:string, value:unknown)=>string,
   *   bootstrap:any,
   *   unit:string,
   *   environment:string,
   *   canOperate:(operation:string)=>boolean,
   *   openOperation:(operation:string, row:Record<string, unknown>)=>boolean,
   *   read?:(path:string, params?:Record<string,string>)=>Promise<any>,
   *   isCurrent?:()=>boolean,
   *   navigate?:(viewId:string)=>void,
   * }} Helpers
   */

  function ui() { return target.NFUI.ui; }
  function charts() { return target.NFUI.charts; }
  function kit() { return target.NFUI.views.kit; }

  /** @param {unknown} value */
  const list = (value) => Array.isArray(value) ? value : [];

  /** @param {Record<string, unknown>[]} rows @param {(row:Record<string, unknown>)=>unknown} pick @returns {[string, number][]} */
  function countBy(rows, pick) { return kit().countBy(rows, pick); }

  /* ---------- Rótulos de apresentação (os valores técnicos não mudam) ---------- */
  const OUTBOX_STATUS = /** @type {Record<string, {label:string, tone:string}>} */ ({
    pending: {label: "Na fila", tone: "warning"},
    in_flight: {label: "Em processamento", tone: "primary"},
    retry_wait: {label: "Aguardando nova tentativa", tone: "warning"},
    succeeded: {label: "Concluída", tone: "success"},
    dead_letter: {label: "Falha definitiva", tone: "danger"},
  });

  const OPERATION_LABELS = /** @type {Record<string, string>} */ ({
    issue: "Emissão", issuefiscaldocument: "Emissão",
    cancel: "Cancelamento", cancelfiscaldocument: "Cancelamento",
    inutilize: "Inutilização", inutilizefiscalrange: "Inutilização",
    query: "Consulta", queryfiscaldocument: "Consulta",
    reconcile: "Conciliação", reconcilefiscaloperation: "Conciliação",
  });

  const AUDIT_ACTIONS = /** @type {Record<string, {label:string, tone:string}>} */ ({
    "certificate.withdrawal_requested": {label: "Retirada de certificado solicitada", tone: "danger"},
    "fiscal_intent.prepared": {label: "Operação fiscal preparada", tone: "primary"},
    "fiscal_intent.recovered": {label: "Operação fiscal recuperada", tone: "warning"},
    "fiscal_intent.resumed": {label: "Operação fiscal retomada", tone: "primary"},
    "fiscal_intent.blocked": {label: "Operação fiscal bloqueada", tone: "danger"},
    "customer_configuration.changed": {label: "Configuração alterada", tone: "warning"},
    "webhook_egress.decided": {label: "Envio de notificação decidido", tone: "warning"},
    "human_account.created": {label: "Usuário criado", tone: "primary"},
    "human_account.updated": {label: "Usuário atualizado", tone: "warning"},
    "organization.onboarded": {label: "Organização cadastrada", tone: "success"},
    "unit.onboarded": {label: "Unidade cadastrada", tone: "success"},
    "secret_reference.bound": {label: "Referência de segredo vinculada", tone: "warning"},
    "fiscal_profile.added": {label: "Perfil fiscal adicionado", tone: "success"},
    "fiscal_profile.superseded": {label: "Perfil fiscal substituído", tone: "warning"},
    "pilot.activated": {label: "Piloto ativado", tone: "warning"},
    "pilot.deactivated": {label: "Piloto desativado", tone: "warning"},
    "pilot.scope_changed": {label: "Escopo do piloto alterado", tone: "warning"},
    "pilot.decision_recorded": {label: "Decisão do piloto registrada", tone: "primary"},
    "cognitive_advice.recorded": {label: "Recomendação da IA registrada", tone: "primary"},
  });

  /** @param {unknown} value @param {Helpers} helpers */
  function operationLabel(value, helpers) {
    const key = String(value ?? "").toLowerCase();
    return OPERATION_LABELS[key] || (key ? helpers.displayField("operation", value) : "—");
  }
  /** @param {unknown} value @param {Helpers} helpers */
  function outboxStatus(value, helpers) {
    const known = OUTBOX_STATUS[String(value ?? "")];
    return known || {label: value ? helpers.displayField("status", value) : "Sem situação", tone: ui().toneOf(value)};
  }
  /** @param {unknown} value @param {Helpers} helpers */
  function auditAction(value, helpers) {
    const known = AUDIT_ACTIONS[String(value ?? "")];
    return known || {label: value ? helpers.displayField("action", value) : "Ação não informada", tone: "neutral"};
  }
  /** @param {unknown} value */
  function shortId(value) {
    const textValue = String(value ?? "");
    return textValue.length > 14 ? `${textValue.slice(0, 8)}…${textValue.slice(-4)}` : textValue || "—";
  }

  /** Contagem por situação da fila, sempre com os rótulos acima.
   * @param {Record<string, unknown>[]} outbox */
  function queueCounts(outbox) {
    /** @type {Record<string, number>} */
    const counts = {pending: 0, in_flight: 0, retry_wait: 0, succeeded: 0, dead_letter: 0};
    for (const row of outbox) {
      const key = String(row.status ?? "");
      if (Object.hasOwn(counts, key)) counts[key] += 1;
    }
    return counts;
  }

  /** @param {Record<string, unknown>[]} outbox @param {Helpers} helpers @param {string} title */
  function queueChart(outbox, helpers, title) {
    const counts = queueCounts(outbox);
    const items = Object.entries(counts).filter(([, value]) => value > 0)
      .map(([key, value]) => ({label: OUTBOX_STATUS[key].label, value, tone: OUTBOX_STATUS[key].tone}));
    return ui().chartCard({
      title, subtitle: kit().PAGE_NOTE, height: Math.max(120, items.length * 30 + 10),
      render: items.length ? (/** @type {number} */ width) => charts().hbar({width, items}) : undefined,
      empty: {title: "Nada na fila nesta página", reason: "A API não retornou operações enfileiradas para este escopo."},
    });
  }

  /** Gaveta estruturada de um item da fila. @param {Record<string, unknown>} row @param {Helpers} helpers */
  function openQueueDrawer(row, helpers) {
    const status = outboxStatus(row.status, helpers);
    /** @type {[string,string][]} */
    const facts = [
      ["Operação", operationLabel(row.operation, helpers)],
      ["Tentativas", typeof row.attempt_count === "number" ? ui().format.integer(row.attempt_count) : "—"],
      ["Criada em", helpers.displayField("created_at", row.created_at)],
      ["Próxima tentativa a partir de", helpers.displayField("available_at", row.available_at)],
      ["Unidade", helpers.displayField("unit_id", row.unit_id)],
      ["Ambiente", helpers.displayField("environment", row.environment)],
    ];
    if (row.correlation_id) facts.push(["Correlação", String(row.correlation_id)]);
    if (row.fiscal_confirmation) facts.push(["Confirmação fiscal", helpers.displayField("fiscal_confirmation", row.fiscal_confirmation)]);
    const guidance = row.status === "dead_letter"
      ? "Esta operação parou depois das tentativas permitidas. Revise a causa em Erros antes de qualquer nova tentativa."
      : row.status === "retry_wait"
        ? "O sistema vai tentar de novo a partir da data indicada. Nenhuma ação é necessária agora."
        : "A fila não confirma autorização fiscal. Confira o estado do documento em Emissões.";
    ui().drawer.open({
      eyebrow: "Fila de operações fiscais",
      title: String(row.entry_id ?? "Item da fila"),
      sections: [
        {title: "Situação", node: ui().statusBadge(status.label, status.tone)},
        {title: "Dados do item", entries: facts},
        {title: "O que significa", node: ui().h("p", "nf-chart-note", guidance)},
      ],
      actions: [kit().technicalLog(row)],
    });
  }

  /** Tabela da fila (itens de outbox). @param {Record<string, unknown>[]} outbox @param {Helpers} helpers */
  function queueTable(outbox, helpers) {
    const card = ui().h("article", "nf-card");
    const head = ui().h("div", "nf-card-head");
    const heading = ui().h("div");
    heading.append(ui().h("h3", "nf-card-title", "Fila de operações fiscais"), ui().h("p", "nf-card-subtitle", "Use Detalhes para ver tentativas, datas e correlação."));
    head.append(heading);
    const statuses = Object.keys(OUTBOX_STATUS).filter((key) => outbox.some((row) => row.status === key))
      .map((key) => ({value: key, label: OUTBOX_STATUS[key].label}));
    const operations = Array.from(new Set(outbox.map((row) => String(row.operation ?? "")).filter(Boolean)))
      .map((value) => ({value, label: operationLabel(value, helpers)}));
    card.append(head, ui().dataTable({
      ariaLabel: "Fila de operações fiscais",
      rows: outbox,
      pageSize: 15,
      scopeNote: "página atual",
      filters: [
        {key: "status", label: "Situação", options: statuses, value: (/** @type {Record<string, unknown>} */ row) => String(row.status ?? "")},
        {key: "operation", label: "Operação", options: operations, value: (/** @type {Record<string, unknown>} */ row) => String(row.operation ?? "")},
      ],
      columns: [
        {key: "operation", label: "Operação", render: (/** @type {Record<string, unknown>} */ row) => operationLabel(row.operation, helpers)},
        {key: "status", label: "Situação", render: (/** @type {Record<string, unknown>} */ row) => {
          const status = outboxStatus(row.status, helpers);
          return ui().statusBadge(status.label, status.tone);
        }},
        {key: "attempt_count", label: "Tentativas", render: (/** @type {Record<string, unknown>} */ row) => typeof row.attempt_count === "number" ? ui().format.integer(row.attempt_count) : "—"},
        {key: "created_at", label: "Criada em", render: (/** @type {Record<string, unknown>} */ row) => ui().format.date(row.created_at)},
        {key: "entry_id", label: "Item", render: (/** @type {Record<string, unknown>} */ row) => shortId(row.entry_id)},
      ],
      onRowClick: (/** @type {Record<string, unknown>} */ row) => openQueueDrawer(row, helpers),
      rowLabel: (/** @type {Record<string, unknown>} */ row) => `${operationLabel(row.operation, helpers)} ${shortId(row.entry_id)}`,
      emptyText: "Nenhuma operação na fila nesta página.",
    }));
    return card;
  }

  /* ---------------- Emissão assistida (tela Emissões) ---------------- */
  const ASSISTED_STEPS = /** @type {[string, string, string][]} */ ([
    ["issueFiscalDocument", "Emitir documento preparado", "Envia um documento que já foi preparado no sistema, pela referência dele."],
    ["reconcileFiscalOperation", "Conciliar resultado", "Consulta o resultado de um envio sem reenviar a emissão."],
    ["queryFiscalDocument", "Consultar pela chave", "Lê a situação de um documento pela chave de acesso de 44 dígitos."],
    ["cancelFiscalDocument", "Cancelar documento", "Pede o cancelamento com protocolo de autorização e justificativa."],
    ["inutilizeFiscalRange", "Inutilizar numeração", "Registra uma faixa de números que não será usada."],
  ]);

  /** @param {Helpers} helpers */
  function assistedCard(helpers) {
    const allowed = ASSISTED_STEPS.filter(([operation]) => helpers.canOperate(operation));
    const units = list(helpers.bootstrap?.projection?.authorized_units);
    const unit = units.find((/** @type {any} */ item) => item.unit_id === helpers.unit);
    const scopeText = helpers.unit
      ? `${String(unit?.display_name || helpers.unit)} · ${helpers.displayField("environment", helpers.environment)}`
      : "Selecione uma unidade no filtro acima.";
    const card = ui().h("article", "nf-card nf-assisted");
    const head = ui().h("div", "nf-card-head");
    const heading = ui().h("div");
    heading.append(ui().h("h3", "nf-card-title", "Emissão assistida"), ui().h("p", "nf-card-subtitle", "Três passos, usando o formulário governado de sempre."));
    head.append(heading);
    const steps = ui().h("ol", "nf-steps");
    const scope = ui().h("li", `nf-step ${helpers.unit ? "success" : "warning"}`);
    scope.append(ui().h("strong", "", "1. Confira o escopo"), ui().h("p", "", scopeText));
    const choose = ui().h("li", `nf-step ${allowed.length ? "primary" : "warning"}`);
    choose.append(ui().h("strong", "", "2. Escolha a operação"));
    if (allowed.length) {
      const choices = ui().h("div", "nf-step-choices");
      for (const [operation, label, hint] of allowed) {
        const button = /** @type {HTMLButtonElement} */ (ui().h("button", operation === "cancelFiscalDocument" ? "ghost nf-choice danger" : "ghost nf-choice"));
        button.type = "button";
        button.append(ui().h("span", "nf-choice-title", label), ui().h("span", "nf-choice-hint", hint));
        button.addEventListener("click", () => { helpers.openOperation(operation, {}); });
        choices.append(button);
      }
      choose.append(choices);
    } else {
      choose.append(ui().h("p", "", "Nenhuma operação fiscal está liberada para este escopo. Nenhuma emissão foi feita."));
    }
    const review = ui().h("li", "nf-step neutral");
    review.append(ui().h("strong", "", "3. Confira o resultado"),
      ui().h("p", "", "O formulário valida a referência e evita envio duplicado. O recibo do pedido não confirma autorização fiscal: o estado aparece na tabela abaixo."));
    steps.append(scope, choose, review);
    card.append(head, steps);
    return card;
  }

  /** @param {{article:HTMLElement, anchor:HTMLElement|null}} host @param {Record<string, unknown>[]} rows @param {Helpers} helpers */
  function issuances(host, rows, helpers) {
    const lifecycle = rows.filter((row) => row.record_type === "lifecycle");
    const outbox = rows.filter((row) => row.record_type === "outbox");
    const counts = queueCounts(outbox);
    const kpis = kit().grid("nf-kpi-grid",
      ui().kpiCard({label: "Documentos nesta página", value: ui().format.integer(lifecycle.length), hint: "Ciclo de vida do documento"}),
      ui().kpiCard({label: "Na fila de envio", value: ui().format.integer(counts.pending + counts.in_flight), hint: "Na fila ou em processamento"}),
      ui().kpiCard({label: "Aguardando nova tentativa", value: ui().format.integer(counts.retry_wait), hint: "Nesta página", tone: counts.retry_wait ? "warning" : undefined}),
      ui().kpiCard({label: "Falha definitiva", value: ui().format.integer(counts.dead_letter), hint: "Nesta página", tone: counts.dead_letter ? "danger" : undefined}),
    );
    const states = countBy(lifecycle, (row) => row.state);
    const byState = ui().chartCard({
      title: "Documentos por estado", subtitle: kit().PAGE_NOTE, height: Math.max(120, states.length * 30 + 10),
      render: states.length ? (/** @type {number} */ width) => charts().hbar({width, items: states.map(([key, value]) => ({label: helpers.displayField("state", key), value, tone: ui().toneOf(key)}))}) : undefined,
      empty: {title: "Nenhum documento nesta página"},
    });
    const period = ui().chartCard({
      title: "Emissões por período", subtitle: "Autorizadas, rejeitadas e em fila", height: 160,
      chart: null, empty: {title: "Aguardando dados de agregação da API", reason: kit().AGGREGATION_GAP},
    });
    const table = kit().tableCard("Emissões", rows, helpers, ["queryFiscalDocument", "reconcileFiscalOperation"]);
    kit().insert(host, kit().section(kpis, assistedCard(helpers),
      kit().grid("nf-chart-grid nf-even", byState, queueChart(outbox, helpers, "Fila de envio por situação")), period, table), table);
  }

  /* ---------------- Auditoria ---------------- */
  /** @param {Record<string, unknown>} row @param {Record<string, unknown>[]} rows @param {Helpers} helpers */
  function openAuditDrawer(row, rows, helpers) {
    const action = auditAction(row.action, helpers);
    /** @type {[string,string][]} */
    const facts = [
      ["Ação", action.label],
      ["Data e hora", helpers.displayField("occurred_at", row.occurred_at)],
      ["Tipo do alvo", row.target_type ? helpers.displayField("target_type", row.target_type) : "—"],
      ["Alvo", row.target_id ? String(row.target_id) : "—"],
      ["Unidade", row.unit_id ? helpers.displayField("unit_id", row.unit_id) : "Toda a organização"],
      ["Correlação", row.correlation_id ? String(row.correlation_id) : "—"],
      ["Identificador do evento", String(row.event_id ?? "—")],
    ];
    const related = row.correlation_id
      ? rows.filter((other) => other !== row && other.correlation_id === row.correlation_id)
      : [];
    const relatedNode = related.length
      ? ui().alertList(related.slice(0, 6).map((other) => {
        const otherAction = auditAction(other.action, helpers);
        return {title: otherAction.label, text: helpers.displayField("occurred_at", other.occurred_at), tone: otherAction.tone};
      }))
      : ui().h("p", "nf-chart-note", "Nenhum outro evento desta página tem a mesma correlação.");
    ui().drawer.open({
      eyebrow: "Trilha de auditoria",
      title: action.label,
      sections: [
        {title: "Situação", node: ui().statusBadge(action.label, action.tone)},
        {title: "Dados do evento", entries: facts},
        {title: "Mesma correlação nesta página", node: relatedNode},
      ],
      actions: [kit().technicalLog(row)],
    });
  }

  /** @param {{article:HTMLElement, anchor:HTMLElement|null}} host @param {Record<string, unknown>[]} rows @param {Helpers} helpers */
  function audit(host, rows, helpers) {
    const actions = countBy(rows, (row) => row.action);
    const units = new Set(rows.map((row) => row.unit_id).filter((value) => value !== null && value !== undefined && value !== ""));
    const latest = rows.map((row) => String(row.occurred_at ?? "")).filter(Boolean).sort().pop();
    const kpis = kit().grid("nf-kpi-grid",
      ui().kpiCard({label: "Eventos nesta página", value: ui().format.integer(rows.length), hint: "Até 100 por página"}),
      ui().kpiCard({label: "Tipos de ação", value: ui().format.integer(actions.length), hint: "Nesta página"}),
      ui().kpiCard({label: "Unidades citadas", value: ui().format.integer(units.size), hint: "Eventos sem unidade valem para a organização"}),
      ui().kpiCard({label: "Evento mais recente", value: latest ? ui().format.date(latest) : "—", hint: "Data do registro"}),
    );
    const byAction = ui().chartCard({
      title: "Ações nesta página", subtitle: kit().PAGE_NOTE, height: Math.max(120, Math.min(actions.length, 10) * 30 + 10),
      render: actions.length ? (/** @type {number} */ width) => charts().hbar({width, items: actions.slice(0, 10).map(([key, value]) => {
        const known = auditAction(key, helpers);
        return {label: known.label, value, tone: known.tone === "neutral" ? "muted" : known.tone};
      })}) : undefined,
      empty: {title: "Nenhum evento nesta página", reason: "A API não retornou eventos de auditoria para este escopo."},
    });
    const critical = ui().chartCard({
      title: "Ações críticas por período", subtitle: "Bloqueios, retiradas de certificado e mudanças de acesso", height: 160,
      chart: null, empty: {title: "Aguardando dados de agregação da API", reason: kit().AGGREGATION_GAP},
    });
    const card = ui().h("article", "nf-card");
    const head = ui().h("div", "nf-card-head");
    const heading = ui().h("div");
    heading.append(ui().h("h3", "nf-card-title", "Trilha de auditoria"), ui().h("p", "nf-card-subtitle", "Use Detalhes para ver o evento completo e os eventos ligados a ele."));
    head.append(heading);
    const actionOptions = actions.map(([key]) => ({value: key, label: auditAction(key, helpers).label}));
    const targetOptions = countBy(rows, (row) => row.target_type).map(([key]) => ({value: key, label: helpers.displayField("target_type", key)}));
    card.append(head, ui().dataTable({
      ariaLabel: "Trilha de auditoria",
      rows,
      pageSize: 15,
      scopeNote: "página atual",
      filters: [
        {key: "action", label: "Ação", options: actionOptions, value: (/** @type {Record<string, unknown>} */ row) => String(row.action ?? "")},
        {key: "target_type", label: "Tipo do alvo", options: targetOptions, value: (/** @type {Record<string, unknown>} */ row) => String(row.target_type ?? "")},
      ],
      columns: [
        {key: "occurred_at", label: "Data e hora", render: (/** @type {Record<string, unknown>} */ row) => helpers.displayField("occurred_at", row.occurred_at)},
        {key: "action", label: "Ação", render: (/** @type {Record<string, unknown>} */ row) => {
          const known = auditAction(row.action, helpers);
          return ui().statusBadge(known.label, known.tone);
        }},
        {key: "target", label: "Alvo", render: (/** @type {Record<string, unknown>} */ row) =>
          `${row.target_type ? helpers.displayField("target_type", row.target_type) : "—"} · ${shortId(row.target_id)}`},
        {key: "unit_id", label: "Unidade", render: (/** @type {Record<string, unknown>} */ row) => row.unit_id ? helpers.displayField("unit_id", row.unit_id) : "Organização"},
      ],
      onRowClick: (/** @type {Record<string, unknown>} */ row) => openAuditDrawer(row, rows, helpers),
      rowLabel: (/** @type {Record<string, unknown>} */ row) => `${auditAction(row.action, helpers).label} ${shortId(row.event_id)}`,
      emptyText: "Nenhum evento de auditoria nesta página.",
    }));
    // A lista detalhada original continua visível abaixo (ela já mostra cada evento por extenso).
    kit().insert(host, kit().section(kpis, kit().grid("nf-chart-grid", byAction, critical), card));
  }

  /* ---------------- Operações (tela nova, só leituras existentes) ---------------- */
  /** @param {unknown} reason */
  function errorText(reason) {
    return reason instanceof Error && reason.message ? reason.message : "A leitura não foi autorizada ou falhou.";
  }

  /** @param {HTMLElement} article @param {Helpers} helpers */
  async function screen(article, helpers) {
    const body = ui().h("div");
    article.append(body);
    if (!helpers.unit) { body.append(ui().emptyState("Nenhuma unidade autorizada", "Selecione uma unidade para ver a fila de operações.")); return; }
    if (!helpers.read) return;
    body.append(ui().skeleton(4));
    const params = {unit_id: helpers.unit, environment: helpers.environment, limit: "100", offset: "0"};
    const surfaces = new Set(list(helpers.bootstrap?.projection?.available_surfaces));
    const [issued, inutilized] = await Promise.allSettled([
      surfaces.has("issuances") ? helpers.read("/v1/portal/surfaces/issuances", params) : Promise.resolve({rows: []}),
      surfaces.has("inutilizations") ? helpers.read("/v1/portal/surfaces/inutilizations", params) : Promise.resolve({rows: []}),
    ]);
    if (helpers.isCurrent && !helpers.isCurrent()) return;
    if (issued.status === "rejected" && inutilized.status === "rejected") {
      body.replaceChildren(ui().emptyState("Fila de operações indisponível", errorText(issued.reason)));
      return;
    }
    const rows = [
      ...(issued.status === "fulfilled" ? list(issued.value?.rows) : []),
      ...(inutilized.status === "fulfilled" ? list(inutilized.value?.rows) : []),
    ];
    /** @type {Map<string, Record<string, unknown>>} */
    const unique = new Map();
    for (const row of rows) if (row.record_type === "outbox" && row.entry_id) unique.set(String(row.entry_id), row);
    const outbox = Array.from(unique.values());
    const events = rows.filter((row) => row.record_type === "fiscal_event");
    const counts = queueCounts(outbox);
    const kpis = kit().grid("nf-kpi-grid",
      ui().kpiCard({label: "Na fila", value: ui().format.integer(counts.pending), hint: "Nesta página"}),
      ui().kpiCard({label: "Em processamento", value: ui().format.integer(counts.in_flight), hint: "Nesta página"}),
      ui().kpiCard({label: "Aguardando nova tentativa", value: ui().format.integer(counts.retry_wait), hint: "Nesta página", tone: counts.retry_wait ? "warning" : undefined}),
      ui().kpiCard({label: "Falha definitiva", value: ui().format.integer(counts.dead_letter), hint: "Nesta página", tone: counts.dead_letter ? "danger" : undefined}),
    );
    /** @type {{title:string, text?:string, tone?:string}[]} */
    const alerts = [];
    if (counts.dead_letter) alerts.push({title: "Há operações em falha definitiva", text: "Revise as causas em Erros antes de qualquer nova tentativa.", tone: "danger"});
    if (counts.retry_wait) alerts.push({title: "Há operações aguardando nova tentativa", text: "O sistema tenta de novo sozinho a partir da data de cada item.", tone: "warning"});
    if (issued.status === "rejected") alerts.push({title: "Emissões não lidas", text: errorText(issued.reason), tone: "warning"});
    if (inutilized.status === "rejected") alerts.push({title: "Inutilizações não lidas", text: errorText(inutilized.reason), tone: "warning"});
    const alertCard = ui().chartCard({
      title: "Alertas da fila", subtitle: "A partir dos itens desta página", height: 160,
      chart: alerts.length ? ui().alertList(alerts) : null,
      empty: {title: "Nenhum alerta nesta página", reason: "Nenhum item em falha definitiva ou aguardando nova tentativa."},
    });
    const byOperation = countBy(outbox, (row) => String(row.operation ?? "").toLowerCase() ? operationLabel(row.operation, helpers) : null);
    const operationsCard = ui().chartCard({
      title: "Fila por operação", subtitle: kit().PAGE_NOTE, height: Math.max(120, byOperation.length * 30 + 10),
      render: byOperation.length ? (/** @type {number} */ width) => charts().hbar({width, items: byOperation.map(([label, value]) => ({label, value, tone: "primary"}))}) : undefined,
      empty: {title: "Nada na fila nesta página"},
    });
    const latency = ui().chartCard({
      title: "Latência p50/p95 e vazão", subtitle: "Por conector e por período", height: 160,
      chart: null, empty: {title: "Aguardando dados de agregação da API", reason: kit().AGGREGATION_GAP},
    });
    const eventsCard = ui().chartCard({
      title: "Eventos de inutilização", subtitle: kit().PAGE_NOTE, height: 140,
      chart: events.length ? ui().alertList(events.slice(0, 6).map((event) => ({
        title: `${operationLabel(event.operation, helpers)} · ${helpers.displayField("status", event.status)}`,
        text: helpers.displayField("archived_at", event.archived_at), tone: ui().toneOf(event.status),
      }))) : null,
      empty: {title: "Nenhum evento de inutilização nesta página"},
    });
    const shortcuts = ui().h("div", "nf-view-links");
    for (const [viewId, label] of [["issuances", "Abrir Emissões"], ["errors", "Abrir Erros e rejeições"], ["inutilizations", "Abrir Inutilização"]]) {
      if (!surfaces.has(viewId) || !helpers.navigate) continue;
      const link = /** @type {HTMLButtonElement} */ (ui().h("button", "ghost", label));
      link.type = "button";
      link.addEventListener("click", () => helpers.navigate?.(viewId));
      shortcuts.append(link);
    }
    body.replaceChildren(kit().section(kpis, kit().grid("nf-chart-grid nf-even", alertCard, queueChart(outbox, helpers, "Fila por situação")),
      kit().grid("nf-chart-grid nf-even", operationsCard, eventsCard), latency, queueTable(outbox, helpers), shortcuts));
  }

  /** @param {string} viewId @param {{article:HTMLElement, anchor:HTMLElement|null}} host @param {Record<string, unknown>[]} rows @param {Helpers} helpers */
  function enhance(viewId, host, rows, helpers) {
    if (viewId === "issuances") issuances(host, rows, helpers);
    else if (viewId === "audit") audit(host, rows, helpers);
  }

  target.NFUI = target.NFUI || {};
  target.NFUI.operations = {enhance, screen: (/** @type {HTMLElement} */ article, /** @type {Helpers} */ helpers) => screen(article, helpers)};
})();
