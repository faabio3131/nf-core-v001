"use strict";

/** @typedef {{tenant_id:string, role:string, unit_ids:string[]|null, platform_admin:boolean, permissions:string[], supported_documents:string[], projection:Record<string, unknown>}} BootstrapState */
/** @typedef {{method?:string, headers?:Record<string,string>, body?:string, stepUpRetried?:boolean, isCurrent?:()=>boolean}} ApiOptions */

const navigation = [
  { label: "Operação", items: [["overview", "Visão geral"], ["documents", "Documentos"], ["issuances", "Emissões"], ["inutilizations", "Inutilização"], ["errors", "Erros"], ["reconciliation", "Conciliação"], ["coverage", "Cobertura Municipal"], ["tax-reform", "Reforma Tributária"], ["fiscal-economy", "Central de Economia Fiscal"], ["core", "Motor Fiscal"], ["cognitive", "Cognitivo"], ["ops", "Operações"]] },
  { label: "Inteligência fiscal", items: [["sentinel", "Sentinela Normativo"], ["benefits", "Benefícios e Isenções"], ["recovery", "Recuperação Tributária"]] },
  { label: "Configuração", items: [["onboarding", "Configuração inicial"], ["companies", "Empresas"], ["units", "Unidades"], ["environments", "Ambientes"], ["capabilities", "Capacidades"], ["fiscal-registry", "Cadastros fiscais"], ["payroll", "Folha de Pagamento"], ["certificates", "Certificados"], ["providers", "Provedores"], ["users", "Usuários"]] },
  { label: "Plataforma", items: [["webhooks", "Webhooks"], ["webhook-egress", "Aprovação de saída"], ["integrations", "Integrações"], ["usage", "Uso"], ["billing", "Cobrança"], ["plans", "Planos"], ["pricing-admin", "Catálogo comercial"], ["commercial-release", "Liberação comercial"], ["checkout-admin", "Canais de venda e pagamento"], ["audit", "Auditoria"], ["support", "Suporte"], ["settings", "Configurações"]] },
];

const supportedDocumentLabels = ["NF-e", "NFC-e", "NFS-e"];
const safetyStates = {
  blocked: "PROD BLOQUEADA",
  external: "BLOCKED_EXTERNAL",
  approval: "HUMAN_APPROVAL_REQUIRED",
};

/** @type {Record<string,string>} */
const descriptions = {
  overview: "Visão governada da operação fiscal e da prontidão comprovada da organização.",
  documents: "Ciclo de vida documental, consulta, arquivo e correlação.",
  issuances: "Emissões idempotentes e rastreáveis. Para transmitir, configure o certificado A1 do CNPJ emitente e o provedor fiscal autorizado.",
  inutilizations: "Solicitação governada de inutilização de faixa e acompanhamento do processamento interno.",
  errors: "Falhas operacionais sem exposição de segredo.",
  reconciliation: "Convergência segura entre estado interno e provedor.",
  coverage: "Cobertura municipal 2026 por UF e município.",
  core: "Composição do motor fiscal: API, validador, SEFAZ, ADN e cofre.",
  ops: "Fila de operações fiscais: situação, novas tentativas e falhas definitivas.",
  cognitive: "Pré-auditoria e classificação assistidas, sempre consultivas.",
  sentinel: "Sinais normativos de portais públicos e situação por UF, para revisão contábil.",
  benefits: "Catálogos de benefícios e isenções federais e estaduais (T08/T09).",
  recovery: "Ciclo de vida dos créditos e controle de créditos recuperáveis (T15–T19 + SELIC), em simulação.",
  payroll: "Folha de pagamento em homologação, com dados sintéticos.",
  "tax-reform": "Enquadramento do emitente e estado de adequação à Reforma Tributária, lidos da fonte fiscal canônica.",
  "fiscal-economy": "Oportunidades, recuperação, regimes, pareceres e dossiês em um único escopo fiscal autorizado.",
  onboarding: "Configuração inicial por organização e unidade.",
  companies: "Empresas visíveis no escopo autorizado da sessão.",
  units: "Unidades permitidas para o usuário autenticado.",
  environments: "Homologação e produção com autoridade segregada.",
  capabilities: "Capacidades e prontidão fiscal baseadas em evidência.",
  "fiscal-registry": "Destinatários, vínculos de produtos, perfis de serviços e revisões fiscais por unidade.",
  certificates: "Configuração de certificados do emitente; material secreto nunca é exibido. O cadastro de referência não substitui o provisionamento seguro do arquivo A1 (.pfx).",
  providers: "Vínculos de provedores por documento, operação e jurisdição.",
  users: "Usuários, papéis e permissões da organização.",
  webhooks: "Destinos e estado de entrega governada.",
  "webhook-egress": "Aprovação e revogação de destinos pela autoridade da plataforma.",
  integrations: "Integrações da organização via contratos versionados.",
  usage: "Uso medido sem interferir na autoridade fiscal.",
  billing: "Cobrança separada da autoridade fiscal.",
  plans: "Plano e direitos comerciais configurados.",
  "pricing-admin": "Catálogo comercial versionado, durável e restrito à administração da plataforma.",
  "commercial-release": "Decisão humana versionada que governa a disponibilidade comercial pública do NFCore.",
  "checkout-admin": "Canais de venda governados por adaptadores. O provedor configurado traduz o pagamento e os eventos sem virar autoridade comercial do NFCore.",
  audit: "Auditoria administrativa e operacional.",
  support: "Configuração autorizada e limites do suporte operacional.",
  settings: "Políticas e configurações autorizadas.",
};

const loginView = /** @type {HTMLElement} */ (document.getElementById("login-view"));
const appShell = /** @type {HTMLElement} */ (document.getElementById("app-shell"));
const loginForm = /** @type {HTMLFormElement} */ (document.getElementById("login-form"));
const loginEmail = /** @type {HTMLInputElement} */ (document.getElementById("login-email"));
const loginPassword = /** @type {HTMLInputElement} */ (document.getElementById("login-password"));
const loginError = /** @type {HTMLElement} */ (document.getElementById("login-error"));
const forgotPasswordAction = /** @type {HTMLButtonElement} */ (document.getElementById("forgot-password-action"));
const passwordResetRequestForm = /** @type {HTMLFormElement} */ (document.getElementById("password-reset-request-form"));
const passwordResetEmail = /** @type {HTMLInputElement} */ (document.getElementById("password-reset-email"));
const passwordResetRequestCancel = /** @type {HTMLButtonElement} */ (document.getElementById("password-reset-request-cancel"));
const passwordResetRequestStatus = /** @type {HTMLElement} */ (document.getElementById("password-reset-request-status"));
const passwordResetCompleteForm = /** @type {HTMLFormElement} */ (document.getElementById("password-reset-complete-form"));
const passwordResetNewPassword = /** @type {HTMLInputElement} */ (document.getElementById("password-reset-new-password"));
const passwordResetCompleteStatus = /** @type {HTMLElement} */ (document.getElementById("password-reset-complete-status"));
const nav = /** @type {HTMLElement} */ (document.getElementById("nav"));
const workspace = /** @type {HTMLElement} */ (document.getElementById("workspace"));
const title = /** @type {HTMLElement} */ (document.getElementById("view-title"));
const authorityContext = /** @type {HTMLElement} */ (document.getElementById("authority-context"));
const runtimeState = /** @type {HTMLElement} */ (document.getElementById("runtime-state"));
const criticalTitle = /** @type {HTMLElement} */ (document.getElementById("critical-state-title"));
const criticalCopy = /** @type {HTMLElement} */ (document.getElementById("critical-state-copy"));
const logoutAction = /** @type {HTMLButtonElement} */ (document.getElementById("logout-action"));
const operationDialog = /** @type {HTMLDialogElement} */ (document.getElementById("operation-dialog"));
const operationForm = /** @type {HTMLFormElement} */ (document.getElementById("operation-form"));
const operationId = /** @type {HTMLSelectElement} */ (document.getElementById("operation-id"));
const operationUnit = /** @type {HTMLInputElement} */ (document.getElementById("operation-unit"));
const operationDocument = /** @type {HTMLInputElement} */ (document.getElementById("operation-document-id"));
const operationDocumentField = /** @type {HTMLElement} */ (document.getElementById("operation-document-field"));
const operationDocumentHelp = /** @type {HTMLElement} */ (document.getElementById("operation-document-help"));
const operationAccessKeyField = /** @type {HTMLFieldSetElement} */ (document.getElementById("operation-access-key-field"));
const operationAccessKey = /** @type {HTMLInputElement} */ (document.getElementById("operation-access-key"));
const operationCancelField = /** @type {HTMLFieldSetElement} */ (document.getElementById("operation-cancel-field"));
const operationAuthorizationProtocol = /** @type {HTMLInputElement} */ (document.getElementById("operation-authorization-protocol"));
const operationCancelJustification = /** @type {HTMLTextAreaElement} */ (document.getElementById("operation-cancel-justification"));
const operationInutilizationField = /** @type {HTMLFieldSetElement} */ (document.getElementById("operation-inutilization-field"));
const operationInutilizationModel = /** @type {HTMLSelectElement} */ (document.getElementById("operation-inutilization-model"));
const operationInutilizationSeries = /** @type {HTMLInputElement} */ (document.getElementById("operation-inutilization-series"));
const operationInutilizationFirst = /** @type {HTMLInputElement} */ (document.getElementById("operation-inutilization-first"));
const operationInutilizationLast = /** @type {HTMLInputElement} */ (document.getElementById("operation-inutilization-last"));
const operationInutilizationJustification = /** @type {HTMLTextAreaElement} */ (document.getElementById("operation-inutilization-justification"));

function usesPreparedReference() {
  return ["issueFiscalDocument", "reconcileFiscalOperation"].includes(operationId.value);
}

function configureOperationForm() {
  const prepared = usesPreparedReference();
  const accessKey = ["queryFiscalDocument", "cancelFiscalDocument"].includes(operationId.value);
  const cancellation = operationId.value === "cancelFiscalDocument";
  const inutilization = operationId.value === "inutilizeFiscalRange";
  operationDocumentField.hidden = !(prepared || cancellation);
  operationDocumentHelp.hidden = !(prepared || cancellation);
  operationDocument.disabled = !(prepared || cancellation);
  operationDocument.required = prepared || cancellation;
  operationAccessKeyField.hidden = !accessKey;
  operationAccessKeyField.disabled = !accessKey;
  operationAccessKey.required = accessKey;
  operationCancelField.hidden = !cancellation;
  operationCancelField.disabled = !cancellation;
  operationAuthorizationProtocol.required = cancellation;
  operationCancelJustification.required = cancellation;
  operationInutilizationField.hidden = !inutilization;
  operationInutilizationField.disabled = !inutilization;
  for (const input of [operationInutilizationSeries, operationInutilizationFirst,
    operationInutilizationLast, operationInutilizationJustification]) input.required = inutilization;
}

/** @returns {Record<string, string|number>} */
function operationPayloadForSelection() {
  if (usesPreparedReference()) return {document_id: operationDocument.value.trim()};
  if (operationId.value === "queryFiscalDocument") return {access_key: operationAccessKey.value.trim()};
  if (operationId.value === "cancelFiscalDocument") return {
    document_id: operationDocument.value.trim(),
    access_key: operationAccessKey.value.trim(),
    authorization_protocol: operationAuthorizationProtocol.value.trim(),
    justification: operationCancelJustification.value.trim(),
  };
  if (operationId.value === "inutilizeFiscalRange") {
    const payload = {
      model: Number(operationInutilizationModel.value),
      series: Number(operationInutilizationSeries.value),
      first_number: Number(operationInutilizationFirst.value),
      last_number: Number(operationInutilizationLast.value),
      justification: operationInutilizationJustification.value.trim(),
    };
    if (![payload.series, payload.first_number, payload.last_number].every(Number.isSafeInteger)
      || payload.last_number < payload.first_number) {
      throw new Error("Informe números inteiros válidos e uma faixa crescente.");
    }
    return payload;
  }
  throw new Error("Operação fiscal não reconhecida.");
}

const mfaForm = /** @type {HTMLFormElement} */ (document.getElementById("mfa-form"));
const mfaIntro = /** @type {HTMLElement} */ (document.getElementById("mfa-intro"));
const mfaEnroll = /** @type {HTMLElement} */ (document.getElementById("mfa-enroll"));
const mfaQr = /** @type {HTMLImageElement} */ (document.getElementById("mfa-qr"));
const mfaSecret = /** @type {HTMLElement} */ (document.getElementById("mfa-secret"));
const mfaCode = /** @type {HTMLInputElement} */ (document.getElementById("mfa-code"));
const mfaRecoveryHint = /** @type {HTMLElement} */ (document.getElementById("mfa-recovery-hint"));
const mfaRemember = /** @type {HTMLInputElement} */ (document.getElementById("mfa-remember"));
const mfaCancel = /** @type {HTMLButtonElement} */ (document.getElementById("mfa-cancel"));
const mfaStatus = /** @type {HTMLElement} */ (document.getElementById("mfa-status"));
const mfaRecovery = /** @type {HTMLElement} */ (document.getElementById("mfa-recovery"));
const mfaRecoveryList = /** @type {HTMLElement} */ (document.getElementById("mfa-recovery-list"));
const mfaRecoveryDone = /** @type {HTMLButtonElement} */ (document.getElementById("mfa-recovery-done"));
const stepUpDialog = /** @type {HTMLDialogElement} */ (document.getElementById("step-up-dialog"));
const stepUpForm = /** @type {HTMLFormElement} */ (document.getElementById("step-up-form"));
const stepUpCode = /** @type {HTMLInputElement} */ (document.getElementById("step-up-code"));
const stepUpStatus = /** @type {HTMLElement} */ (document.getElementById("step-up-status"));
const stepUpCancel = /** @type {HTMLButtonElement} */ (document.getElementById("step-up-cancel"));
const securityAction = /** @type {HTMLButtonElement} */ (document.getElementById("security-action"));
const securityDialog = /** @type {HTMLDialogElement} */ (document.getElementById("security-dialog"));
const securitySummary = /** @type {HTMLElement} */ (document.getElementById("security-summary"));
const securityEnroll = /** @type {HTMLButtonElement} */ (document.getElementById("security-enroll"));
const securityCodes = /** @type {HTMLButtonElement} */ (document.getElementById("security-codes"));
const securityDevices = /** @type {HTMLButtonElement} */ (document.getElementById("security-devices"));
const securityPolicy = /** @type {HTMLButtonElement} */ (document.getElementById("security-policy"));
const securityCodesList = /** @type {HTMLElement} */ (document.getElementById("security-codes-list"));
const securityStatus = /** @type {HTMLElement} */ (document.getElementById("security-status"));
const securityClose = /** @type {HTMLButtonElement} */ (document.getElementById("security-close"));
const operationError = /** @type {HTMLElement} */ (document.getElementById("operation-error"));
const operationCancel = /** @type {HTMLButtonElement} */ (document.getElementById("operation-cancel"));

if (!loginView || !appShell || !loginForm || !nav || !workspace || !title || !operationDialog) {
  throw new Error("FM NFCORE portal shell is incomplete");
}

/** @type {BootstrapState|null} */
let bootstrapState = null;
let currentView = "overview";
const fiscalViews = new Set(["documents", "issuances", "inutilizations", "errors", "reconciliation", "capabilities", "tax-reform"]);
const configurationViews = new Set(["certificates", "providers", "webhooks", "integrations", "settings"]);
const scopedViews = new Set([...fiscalViews, ...configurationViews, "support"]);
let selectedFiscalUnit = "";
let selectedFiscalEnvironment = "homologation";
let fiscalPageOffset = 0;
let surfaceGeneration = 0;
/** @type {{fingerprint:string, key:string, intent_id?:string}|null} */
let pendingFiscalRequest = null;
/** @type {{intent_id:string,operation:string}|null} */
let selectedFiscalIntent = null;
const fiscalOperationPermissions = {
  issueFiscalDocument: "document.issue",
  queryFiscalDocument: "document.query",
  cancelFiscalDocument: "document.cancel",
  inutilizeFiscalRange: "document.inutilize",
  reconcileFiscalOperation: "reconciliation.execute",
};

/** @returns {{unit_id:string, display_name:string, environments:string[]}[]} */
function authorizedFiscalUnits() {
  const units = bootstrapState?.projection.authorized_units;
  if (!Array.isArray(units)) return [];
  return units.filter((unit) => unit && typeof unit.unit_id === "string"
    && typeof unit.display_name === "string" && Array.isArray(unit.environments));
}

/* ---------------- Seletor global de cliente (unidade) e ambiente ----------------
 * Apresentação apenas: a seleção nunca é autoridade. O servidor valida unidade e
 * ambiente em cada leitura e operação, como já faz com os filtros de cada tela.
 * A escolha fica no endereço da aba (?unidade=&ambiente=), sem armazenamento local. */
const scopeQueryUnit = "unidade";
const scopeQueryEnvironment = "ambiente";

/** Estado de produção que o servidor informa; sem estado, a produção segue bloqueada. */
function currentProductionState() {
  return text(bootstrapState?.projection.production_state || bootstrapState?.projection.readiness || safetyStates.approval);
}

/** Unidades liberadas pelo servidor (trava real de produção, lida das liberações humanas).
 * @returns {string[]|null} null quando a API não informa a trava por unidade. */
function productionReleasedUnits() {
  const lock = bootstrapState?.projection.production_lock;
  if (!lock || typeof lock !== "object") return null;
  const released = /** @type {{released_units?: unknown}} */ (lock).released_units;
  return Array.isArray(released) ? released.filter((item) => typeof item === "string") : null;
}

/** @param {string} [unit] */
function productionUnlocked(unit = selectedFiscalUnit) {
  if (!/^(READY|APPROVED)$/i.test(currentProductionState())) return false;
  const released = productionReleasedUnits();
  return released === null ? true : released.includes(unit);
}

/** Aviso do topo com o estado real da trava de produção vindo do servidor; some quando liberada. */
function renderProductionBanner() {
  const productionState = currentProductionState();
  const released = /^(READY|APPROVED)$/i.test(productionState);
  criticalTitle.textContent = productionStateLabel(productionState);
  criticalCopy.textContent = released
    ? "Estado confirmado pelo sistema; as operações continuam sujeitas às permissões do seu perfil e às regras fiscais."
    : "Produção permanece bloqueada: a emissão real só é liberada depois que o sistema comprovar as condições necessárias e houver aprovação humana.";
  const banner = document.getElementById("critical-state");
  if (banner) banner.hidden = released;
}

/** @param {string} environment @param {boolean} configuration */
function environmentOptionLabel(environment, configuration) {
  if (environment !== "production") return "Homologação";
  if (!productionUnlocked()) return configuration ? "Produção — bloqueada (configuração não autoriza operação)" : "Produção — bloqueada (somente consulta)";
  return configuration ? "Produção — configuração não autoriza operação" : "Produção — consulta de estado";
}

/** Garante uma unidade e um ambiente que existem no escopo autorizado da sessão. */
function normalizeFiscalScope() {
  const units = authorizedFiscalUnits();
  if (!units.some((unit) => unit.unit_id === selectedFiscalUnit)) selectedFiscalUnit = units[0]?.unit_id || "";
  const environments = units.find((unit) => unit.unit_id === selectedFiscalUnit)?.environments || [];
  if (!environments.includes(selectedFiscalEnvironment)) {
    selectedFiscalEnvironment = environments.includes("homologation") ? "homologation" : environments[0] || "homologation";
  }
}

/** Grava a seleção no endereço da aba para sobreviver à recarga, sem tocar no fragmento da tela. */
function persistFiscalScope() {
  try {
    const params = new URLSearchParams(window.location.search);
    if (selectedFiscalUnit) params.set(scopeQueryUnit, selectedFiscalUnit); else params.delete(scopeQueryUnit);
    params.set(scopeQueryEnvironment, selectedFiscalEnvironment === "production" ? "producao" : "homologacao");
    const query = params.toString();
    window.history.replaceState(window.history.state, "", `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`);
  } catch { /* o endereço é só conveniência; a seleção continua na memória da aba */ }
}

/** Lê a seleção do endereço, se existir no escopo autorizado. */
function restoreFiscalScope() {
  const params = new URLSearchParams(window.location.search);
  const unit = params.get(scopeQueryUnit);
  const environment = params.get(scopeQueryEnvironment);
  if (unit && authorizedFiscalUnits().some((item) => item.unit_id === unit)) selectedFiscalUnit = unit;
  if (environment === "producao") selectedFiscalEnvironment = "production";
  else if (environment === "homologacao") selectedFiscalEnvironment = "homologation";
  normalizeFiscalScope();
}

/** Ícone próprio (SVG desenhado aqui, sem biblioteca) para estados de bloqueio.
 * @param {"lock"|"building"|"plus"|"check"} name */
function scopeIcon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor"); svg.setAttribute("stroke-width", "1.8");
  svg.setAttribute("stroke-linecap", "round"); svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true"); svg.setAttribute("focusable", "false");
  /** @type {Record<string, string[]>} */
  const paths = {
    lock: ["M7 11V8a5 5 0 0 1 10 0v3", "M5 11h14v10H5z", "M12 15v3"],
    building: ["M4 21V5l8-3 8 3v16", "M9 21v-5h6v5", "M8 8h2", "M14 8h2", "M8 12h2", "M14 12h2"],
    plus: ["M12 5v14", "M5 12h14"],
    check: ["M5 12l5 5 9-10"],
  };
  for (const d of paths[name] || []) {
    const path = document.createElementNS(ns, "path"); path.setAttribute("d", d); svg.append(path);
  }
  return svg;
}

/** @type {{root:HTMLElement, unit:HTMLSelectElement, environment:HTMLSelectElement, lock:HTMLElement}|null} */
let globalScopeControls = null;

/** Monta, uma vez, o seletor global ao lado do seletor Claro/Escuro. */
function mountGlobalScope() {
  if (globalScopeControls) return globalScopeControls;
  const actions = document.querySelector(".top-actions");
  if (!(actions instanceof HTMLElement)) return null;
  const root = document.createElement("div");
  root.id = "global-scope"; root.className = "nf-scope";
  root.setAttribute("role", "group"); root.setAttribute("aria-label", "Cliente e ambiente de trabalho");
  const unitField = document.createElement("label"); unitField.className = "nf-scope-field";
  const unitCaption = document.createElement("span"); unitCaption.className = "nf-scope-caption";
  unitCaption.append(scopeIcon("building"), document.createTextNode("Cliente / Unidade"));
  const unit = document.createElement("select"); unit.id = "global-unit-selector";
  unitField.append(unitCaption, unit);
  const environmentField = document.createElement("label"); environmentField.className = "nf-scope-field";
  const environmentCaption = document.createElement("span"); environmentCaption.className = "nf-scope-caption";
  environmentCaption.textContent = "Ambiente";
  const environment = document.createElement("select"); environment.id = "global-environment-selector";
  environmentField.append(environmentCaption, environment);
  const lock = document.createElement("span"); lock.id = "global-production-lock"; lock.className = "nf-scope-lock";
  lock.setAttribute("role", "status");
  lock.append(scopeIcon("lock"), document.createTextNode("Produção bloqueada"));
  lock.hidden = true;
  root.append(unitField, environmentField, lock);
  const themeToggle = document.getElementById("theme-toggle");
  if (themeToggle && themeToggle.parentElement === actions) actions.insertBefore(root, themeToggle);
  else actions.prepend(root);
  // O identificador da organização e o perfil continuam visíveis, de forma discreta.
  authorityContext.classList.add("nf-authority-discreet");
  actions.prepend(authorityContext);
  unit.addEventListener("change", () => setFiscalScope(unit.value, selectedFiscalEnvironment));
  environment.addEventListener("change", () => setFiscalScope(selectedFiscalUnit, environment.value));
  globalScopeControls = {root, unit, environment, lock};
  return globalScopeControls;
}

/** Reflete no cabeçalho a seleção atual (mesma fonte dos filtros de cada tela). */
function syncGlobalScope() {
  const controls = mountGlobalScope();
  if (!controls) return;
  const units = authorizedFiscalUnits();
  controls.root.hidden = !units.length;
  controls.unit.replaceChildren(...units.map((unit) => {
    const option = document.createElement("option");
    option.value = unit.unit_id; option.textContent = unit.display_name;
    return option;
  }));
  controls.unit.value = selectedFiscalUnit;
  const environments = units.find((unit) => unit.unit_id === selectedFiscalUnit)?.environments || [];
  controls.environment.replaceChildren(...environments.map((environment) => {
    const option = document.createElement("option");
    option.value = environment; option.textContent = environmentOptionLabel(environment, false);
    return option;
  }));
  controls.environment.value = selectedFiscalEnvironment;
  const blocked = selectedFiscalEnvironment === "production" && !productionUnlocked();
  controls.lock.hidden = !blocked;
  controls.root.classList.toggle("is-production", selectedFiscalEnvironment === "production");
  controls.root.classList.toggle("is-blocked", blocked);
  // Filtros da tela aberta acompanham a seleção global no mesmo clique.
  const unitFilter = document.getElementById("fiscal-unit-filter");
  if (unitFilter instanceof HTMLSelectElement && unitFilter.value !== selectedFiscalUnit) unitFilter.value = selectedFiscalUnit;
  const environmentFilter = document.getElementById("fiscal-environment-filter");
  if (environmentFilter instanceof HTMLSelectElement && environmentFilter.value !== selectedFiscalEnvironment) {
    environmentFilter.value = selectedFiscalEnvironment;
  }
}

/** Única troca de escopo: cabeçalho e filtros das telas passam por aqui.
 * @param {string} unit @param {string} environment @param {{render?:boolean}} [options] */
function setFiscalScope(unit, environment, options = {}) {
  const changed = unit !== selectedFiscalUnit || environment !== selectedFiscalEnvironment;
  // Troca feita pela pessoa (cabeçalho ou filtro da tela) com o assistente aberto em outra unidade:
  // o assistente fecha de forma explícita em vez de devolver a seleção para a unidade dele.
  if (changed && options.render !== false && clientWizard?.unit
      && (unit !== clientWizard.unit || environment !== "homologation")) {
    clientWizard = null;
    clientWizardClosedNotice = "O assistente de cliente foi fechado porque você trocou a unidade ou o ambiente no seletor. Abra de novo para continuar.";
  }
  selectedFiscalUnit = unit;
  selectedFiscalEnvironment = environment;
  normalizeFiscalScope();
  if (changed) fiscalPageOffset = 0;
  persistFiscalScope();
  syncGlobalScope();
  if (changed && options.render !== false) void renderSurface(currentView);
}

/** @param {HTMLElement} article @param {string} viewId */
function appendFiscalFilters(article, viewId) {
  const units = authorizedFiscalUnits();
  normalizeFiscalScope();
  const unitLabel = document.createElement("label");
  unitLabel.textContent = "Unidade fiscal";
  const select = document.createElement("select");
  select.id = "fiscal-unit-filter";
  for (const unit of units) {
    const option = document.createElement("option");
    option.value = unit.unit_id; option.textContent = unit.display_name;
    select.append(option);
  }
  select.value = selectedFiscalUnit;
  select.addEventListener("change", () => setFiscalScope(select.value, selectedFiscalEnvironment));
  unitLabel.append(select); article.append(unitLabel);
  const environments = units.find((unit) => unit.unit_id === selectedFiscalUnit)?.environments || [];
  const envLabel = document.createElement("label");
  envLabel.textContent = "Ambiente fiscal";
  const envSelect = document.createElement("select");
  envSelect.id = "fiscal-environment-filter";
  for (const environment of environments) {
    const option = document.createElement("option");
    option.value = environment;
    option.textContent = environmentOptionLabel(environment, configurationViews.has(viewId));
    envSelect.append(option);
  }
  envSelect.value = selectedFiscalEnvironment;
  envSelect.addEventListener("change", () => setFiscalScope(selectedFiscalUnit, envSelect.value));
  envLabel.append(envSelect); article.append(envLabel);
  persistFiscalScope();
  syncGlobalScope();
  const notice = document.createElement("p");
  notice.textContent = configurationViews.has(viewId)
    ? "Configuração persistida por unidade e ambiente. Até 100 registros por tipo nesta página. Vínculos de integração seguem o escopo do modelo existente."
    : "Estado registrado no servidor. Prontidão declarada não autoriza operação. Registros legados sem escopo comprovado não são exibidos. Até 100 registros por tipo nesta página.";
  article.append(notice);
}

/** Prepare a sale through the same canonical fiscal runtime used by transmission. */
/** @param {HTMLElement} article */
function appendNativeSalePreparation(article) {
  if (!bootstrapState?.permissions.includes("document.issue")
    || selectedFiscalEnvironment !== "homologation") return;
  const form = document.createElement("form");
  form.id = "native-sale-preparation"; form.className = "panel-form";
  const heading = document.createElement("h3"); heading.textContent = "Preparar NF-e / NFC-e";
  const info = document.createElement("p");
  info.textContent = "Venda manual em homologação. Produtos e regras vêm da configuração fiscal da unidade. Preparar reserva a numeração e assina o documento; a transmissão é uma ação separada.";
  const result = document.createElement("p"); result.setAttribute("role", "status");
  form.append(heading, info);
  /** @param {HTMLElement} parent @param {string} name @param {string} label @param {string} value */
  const input = (parent, name, label, value = "") => {
    const wrapper = document.createElement("label"); wrapper.textContent = label;
    const field = document.createElement("input"); field.name = name; field.value = value;
    field.required = true; wrapper.append(field); parent.append(wrapper); return field;
  };
  /** @param {HTMLElement} parent @param {string} name @param {string} label @param {Array<[string,string]>} values */
  const select = (parent, name, label, values) => {
    const wrapper = document.createElement("label"); wrapper.textContent = label;
    const field = document.createElement("select"); field.name = name;
    for (const [value, text] of values) {
      const option = document.createElement("option"); option.value = value; option.textContent = text;
      field.append(option);
    }
    wrapper.append(field); parent.append(wrapper); return field;
  };
  const model = select(form, "document_kind", "Documento", [["nfe", "NF-e 55 — SP/MG"], ["nfce", "NFC-e 65 — SP/MG"]]);
  const reference = input(form, "source_id", "Referência única desta venda");
  const issued = input(form, "issued_at", "Data e hora da venda (horário local com fuso)", localIsoWithOffset(new Date()));
  const review = document.createElement("button"); review.type = "button"; review.textContent = "Carregar configuração fiscal";
  form.append(review);
  const recipient = document.createElement("fieldset");
  const legend = document.createElement("legend"); legend.textContent = "Destinatário"; recipient.append(legend);
  const anonymousLabel = document.createElement("label");
  const anonymous = document.createElement("input"); anonymous.type = "checkbox"; anonymous.name = "anonymous";
  anonymousLabel.append(anonymous, " Consumidor não identificado (somente NFC-e presencial)"); form.append(anonymousLabel);
  /** @type {Record<string, HTMLInputElement>} */
  const recipientInputs = {};
  for (const [name, label] of [
    ["document", "CPF/CNPJ"], ["name", "Nome / razão social"], ["street", "Logradouro"],
    ["number", "Número"], ["district", "Bairro"], ["municipality_name", "Cidade"],
    ["municipality_ibge_code", "Código IBGE"], ["state", "UF"], ["postal_code", "CEP"],
    ["state_registration", "Inscrição estadual, se contribuinte"],
  ]) recipientInputs[name] = input(recipient, "recipient_" + name, label);
  recipientInputs.state_registration.required = false;
  const ie = select(recipient, "ie_indicator", "Situação da inscrição estadual", [["9", "Não contribuinte"], ["1", "Contribuinte"], ["2", "Isento"]]);
  const consumer = select(recipient, "final_consumer", "Finalidade", [["true", "Consumidor final"], ["false", "Revenda / outra finalidade"]]);
  form.append(recipient);
  const syncRecipient = () => {
    anonymous.disabled = model.value !== "nfce";
    if (anonymous.disabled) anonymous.checked = false;
    recipient.disabled = anonymous.checked; recipient.hidden = anonymous.checked;
  };
  anonymous.addEventListener("change", syncRecipient); syncRecipient();
  const items = document.createElement("fieldset");
  const itemsLegend = document.createElement("legend"); itemsLegend.textContent = "Itens da venda"; items.append(itemsLegend);
  const addItem = document.createElement("button"); addItem.type = "button"; addItem.textContent = "Adicionar item"; addItem.disabled = true;
  form.append(items, addItem);
  const payments = document.createElement("fieldset");
  const paymentsLegend = document.createElement("legend"); paymentsLegend.textContent = "Pagamentos"; payments.append(paymentsLegend);
  const addPayment = document.createElement("button"); addPayment.type = "button"; addPayment.textContent = "Adicionar pagamento";
  form.append(payments, addPayment);
  const change = input(form, "change_amount", "Troco em dinheiro (R$)", "0.00");
  const submit = document.createElement("button"); submit.type = "submit"; submit.textContent = "Preparar documento"; submit.disabled = true;
  form.append(submit, result); article.append(form);
  /** @type {null | {digest:string, unit:string, model:string, products:Array<{product_id:string, description:string, unit:string}>}} */
  let configuration = null;
  /** @type {Array<{element:HTMLFieldSetElement, product:HTMLSelectElement, fields:Record<string,HTMLInputElement>}>} */
  let rows = [];
  /** @type {Array<{element:HTMLFieldSetElement, method:HTMLSelectElement, fields:Record<string,HTMLInputElement>}>} */
  const paymentRows = [];
  /** @type {null | {fingerprint:string,key:string}} */
  let attempt = null;
  const appendItem = () => {
    if (!configuration) return;
    const row = document.createElement("fieldset");
    const product = select(row, "product_id", "Produto fiscal", configuration.products.map(p => [p.product_id, p.description + " — " + p.unit]));
    /** @type {Record<string,HTMLInputElement>} */
    const fields = {};
    for (const [name, label, value] of [
      ["quantity", "Quantidade", "1"], ["unit_price", "Valor unitário", ""],
      ["discount", "Desconto do item", "0.00"], ["freight", "Frete do item", "0.00"], ["other", "Outras despesas", "0.00"],
      ["taxable_quantity", "Quantidade tributável (se unidade diferente)", ""], ["taxable_unit_price", "Preço por unidade tributável", ""],
    ]) { fields[name] = input(row, name, label, value); if (name.startsWith("taxable_")) fields[name].required = false; }
    const remove = document.createElement("button"); remove.type = "button"; remove.textContent = "Remover item";
    const entry = {element:row, product, fields}; rows.push(entry);
    remove.addEventListener("click", () => { row.remove(); rows = rows.filter(r => r !== entry); });
    row.append(remove); items.append(row);
  };
  addItem.addEventListener("click", appendItem);
  addPayment.addEventListener("click", () => {
    const row = document.createElement("fieldset");
    const method = select(row, "method", "Meio de pagamento", [["pix", "Pix"], ["cash", "Dinheiro"], ["boleto", "Boleto"], ["credit_card", "Cartão de crédito"], ["debit_card", "Cartão de débito"], ["voucher", "Vale alimentação"]]);
    /** @type {Record<string,HTMLInputElement>} */
    const fields = {};
    for (const [name, label] of [["amount", "Valor pago"], ["acquirer_cnpj", "CNPJ da adquirente (cartão integrado)"], ["brand", "Código da bandeira"], ["authorization", "Autorização do cartão"]]) {
      fields[name] = input(row, name, label); fields[name].required = name === "amount";
    }
    const entry = {element:row, method, fields}; paymentRows.push(entry);
    const remove = document.createElement("button"); remove.type = "button"; remove.textContent = "Remover pagamento";
    remove.addEventListener("click", () => { row.remove(); paymentRows.splice(paymentRows.indexOf(entry), 1); });
    row.append(remove); payments.append(row);
  });
  addPayment.click();
  model.addEventListener("change", () => {
    configuration = null; submit.disabled = true; addItem.disabled = true; syncRecipient();
    result.textContent = "Carregue a configuração fiscal do documento selecionado.";
  });
  review.addEventListener("click", async () => {
    if (!selectedFiscalUnit) { result.textContent = "Selecione uma unidade."; return; }
    const unit = selectedFiscalUnit, kind = model.value;
    review.disabled = true; submit.disabled = true; result.textContent = "Consultando configuração fiscal...";
    try {
      const data = await api("/v1/portal/operations/reviewNativeSale", {
        method:"POST", headers:{"X-CSRF-Token":csrfToken()},
        body:JSON.stringify({unit_id:unit, environment:"homologation", document_kind:kind}),
      });
      if (selectedFiscalUnit !== unit || model.value !== kind) return;
      configuration = {digest:String(data.policy_sha256), unit, model:kind, products:data.products};
      rows.forEach(r => r.element.remove()); rows = []; appendItem();
      addItem.disabled = false; submit.disabled = false;
      /** @type {{benefit_code:string,benefit_id:string}[]} */
      const approval = Array.isArray(data.accounting_approval_required) ? data.accounting_approval_required : [];
      result.textContent = "Configuração carregada. Confira destinatário, itens e pagamentos antes de preparar." +
        (approval.length ? " Benefícios ICMS sujeitos a parecer contábil vigente: " +
          approval.map(item => item.benefit_code + " (" + item.benefit_id + ")").join(", ") +
          ". A aprovação será revalidada na preparação e na emissão; sem parecer válido, a operação é bloqueada." : "");
    } catch (error) {
      configuration = null; addItem.disabled = true;
      result.textContent = (error instanceof Error ? error.message : "Configuração indisponível") + " Revise perfis, regras e provedor na unidade.";
    } finally { review.disabled = false; }
  });
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!configuration || configuration.unit !== selectedFiscalUnit || configuration.model !== model.value || !rows.length || !paymentRows.length) {
      result.textContent = "Carregue a configuração da unidade e inclua itens e pagamentos."; return;
    }
    const payload = {
      unit_id:configuration.unit, environment:"homologation", document_kind:model.value,
      source_id:reference.value.trim(), issued_at:issued.value.trim(), policy_sha256:configuration.digest,
      recipient:anonymous.checked ? null : {
        ...Object.fromEntries(Object.entries(recipientInputs).filter(([k,v]) => k !== "state_registration" || v.value.trim()).map(([k,v]) => [k,v.value.trim()])),
        ie_indicator:Number(ie.value), final_consumer:consumer.value === "true",
      },
      items:rows.map(row => ({product_id:row.product.value, ...Object.fromEntries(Object.entries(row.fields).filter(([k,v]) => !k.startsWith("taxable_") || v.value.trim()).map(([k,v]) => [k,v.value.trim()]))})),
      payments:paymentRows.map(row => ({method:row.method.value, ...Object.fromEntries(Object.entries(row.fields).filter(([k,v]) => k === "amount" || v.value.trim()).map(([k,v]) => [k,v.value.trim()]))})),
      change_amount:change.value.trim(),
    };
    const fingerprint = JSON.stringify(payload);
    if (attempt && attempt.fingerprint !== fingerprint) { result.textContent = "Consulte a tentativa anterior antes de alterar esta venda."; return; }
    attempt ||= {fingerprint,key:crypto.randomUUID()};
    submit.disabled = true;
    try {
      const prepared = await api("/v1/portal/operations/prepareNativeSale", {
        method:"POST", headers:{"X-CSRF-Token":csrfToken(),"Idempotency-Key":attempt.key}, body:fingerprint,
      });
      operationDocument.value = String(prepared.document_id);
      result.textContent = "Documento preparado: " + String(prepared.document_id) + ". Use a operação Emitir para transmitir ou consulte o documento. Preparação não é autorização fiscal.";
      attempt = null;
    } catch (error) {
      if (error instanceof Error && "status" in error && [400, 403, 422].includes(Number(error.status))) {
        attempt = null;
      }
      result.textContent = (error instanceof Error ? error.message : "Preparação falhou") + " Preserve a referência da venda ao tentar novamente.";
    } finally { submit.disabled = false; }
  });
}

/** @param {HTMLElement} article */
function appendNativeNfsePreparation(article) {
  if (!bootstrapState?.permissions.includes("configuration.write")
    || !bootstrapState.permissions.includes("document.issue")
    || !["owner", "admin"].includes(bootstrapState.role)
    || selectedFiscalEnvironment !== "homologation") return;

  const form = document.createElement("form");
  form.id = "native-nfse-preparation";
  form.className = "panel-form";
  const heading = document.createElement("h3");
  heading.textContent = "Preparar NFS-e pelo NFCore — canal fiscal configurado";
  const info = document.createElement("p");
  info.className = "empty-state";
  info.textContent = "Emissor próprio, sem ERP. Somente homologação. O provedor municipal ou nacional é definido no servidor pelo vínculo fiscal da unidade. Informe o NBS 2.0 revisado quando o município da unidade exigir. Preparar não transmite a nota.";
  form.append(heading, info);
  const identityLabel = document.createElement("label");
  identityLabel.textContent = "Identificação fiscal do tomador";
  const identityMode = document.createElement("select");
  identityMode.name = "taker_identity_mode"; identityMode.required = true;
  for (const [mode, description] of [
    ["br", "Brasil — CPF/CNPJ"],
    ["nif", "Exterior — NIF"],
    ["no-nif", "Exterior — motivo oficial cNaoNIF"],
  ]) {
    const option = document.createElement("option");
    option.value = mode; option.textContent = description;
    identityMode.append(option);
  }
  identityLabel.append(identityMode); form.append(identityLabel);
  /** @type {Record<string, HTMLInputElement>} */
  /** @type {Record<string, HTMLInputElement>} */
  const inputs = {};
  const domesticOnly = new Set([
    "taker_document", "taker_city", "taker_state",
    "taker_municipality_ibge", "taker_postal_code",
  ]);
  /** @type {Array<[string, string, string, string]>} */
  const fields = [
    ["source_id", "Referência imutável da ordem de serviço", "text", ""],
    ["competence_date", "Competência do serviço", "date", ""],
    ["service_state_code", "UF da prestação", "text", "[A-Za-z]{2}"],
    ["service_municipality_ibge", "IBGE do local da prestação", "text", "[0-9]{7}"],
    ["national_taxation_code", "cTribNac oficial (6 dígitos)", "text", "[0-9]{6}"],
    ["municipal_taxation_detail", "Desdobramento municipal — cTribMun (3 dígitos)", "text", "[0-9]{3}"],
    ["nbs_code", "NBS 2.0 revisado (9 dígitos)", "text", "[0-9]{9}"],
    ["municipal_service_code", "Código municipal de serviço", "text", ""],
    ["description", "Descrição do serviço prestado", "text", ""],
    ["gross_amount", "Valor bruto (R$ 0.00)", "text", "[0-9]+\\.[0-9]{2}"],
    ["deduction_amount", "Deduções (R$ 0.00)", "text", "[0-9]+\\.[0-9]{2}"],
    ["iss_amount", "ISS apurado e revisado (R$ 0.00)", "text", "[0-9]+\\.[0-9]{2}"],
    ["taker_document", "CPF ou CNPJ do tomador", "text", "[0-9]{11}|[0-9]{14}"],
    ["taker_name", "Nome ou razão social do tomador", "text", ""],
    ["taker_street", "Logradouro do tomador", "text", ""],
    ["taker_number", "Número do endereço do tomador", "text", ""],
    ["taker_neighborhood", "Bairro do tomador", "text", ""],
    ["taker_city", "Município do tomador", "text", ""],
    ["taker_state", "UF do tomador", "text", "[A-Z]{2}"],
    ["taker_municipality_ibge", "Código IBGE do município do tomador", "text", "[0-9]{7}"],
    ["taker_postal_code", "CEP do tomador sem pontuação", "text", "[0-9]{8}"],
    ["source_normative", "Referência da regra fiscal aprovada", "text", ""],
    ["rule_version", "Versão da regra fiscal", "number", ""],
  ];
  for (const [name, labelText, type, pattern] of fields) {
    const label = document.createElement("label");
    label.textContent = labelText;
    const input = document.createElement("input");
    input.type = type; input.name = name; input.required = !["nbs_code", "municipal_taxation_detail"].includes(name); input.autocomplete = "off";
    input.id = "native-nfse-" + name.replaceAll("_", "-");
    if (type === "number") { input.min = "1"; input.max = "99999"; input.step = "1"; }
    if (type === "text" && pattern) input.pattern = pattern;
    input.maxLength = name === "description" ? 1000 : name === "source_normative" ? 512 : 160;
    label.append(input); form.append(label); inputs[name] = input;
  }
  // Referência e versão da regra aprovada continuam obrigatórias; ficam recolhidas e se abrem se faltarem.
  const normative = document.createElement("details");
  normative.className = "nf-advanced"; normative.id = "native-nfse-normative-advanced";
  const normativeSummary = document.createElement("summary");
  normativeSummary.textContent = "Parâmetros normativos avançados";
  const normativeHint = document.createElement("p");
  normativeHint.className = "form-hint";
  normativeHint.textContent = "Referência e versão da regra fiscal aprovada para esta unidade. São obrigatórias: se faltar alguma, este bloco abre ao preparar.";
  normative.append(normativeSummary, normativeHint);
  for (const name of ["source_normative", "rule_version"]) {
    const field = inputs[name];
    if (field.parentElement) normative.append(field.parentElement);
    field.addEventListener("invalid", () => { normative.open = true; });
  }
  form.append(normative);
  /** @type {Record<string, HTMLInputElement>} */
  const foreignInputs = {};
  /** @type {Record<string, HTMLLabelElement>} */
  const foreignLabels = {};
  for (const [name, labelText, pattern] of [
    ["taker_country_code", "País do tomador (ISO, duas letras)", "[A-Z]{2}"],
    ["taker_foreign_postal_code", "Código postal estrangeiro", ""],
    ["taker_foreign_city", "Cidade no exterior", ""],
    ["taker_foreign_region", "Estado, província ou região", ""],
    ["taker_nif", "Identificador fiscal estrangeiro (NIF)", ""],
    ["taker_no_nif_reason", "Motivo oficial cNaoNIF (0, 1 ou 2)", "[012]"],
  ]) {
    const label = document.createElement("label");
    label.textContent = labelText;
    const input = document.createElement("input");
    input.type = "text"; input.name = name; input.autocomplete = "off";
    input.id = "native-nfse-" + name.replaceAll("_", "-");
    if (pattern) input.pattern = pattern;
    input.maxLength = name === "taker_nif" ? 40 : 60;
    foreignInputs[name] = input; foreignLabels[name] = label;
    label.append(input); form.append(label);
  }
  function syncTakerIdentity() {
    const foreign = identityMode.value !== "br";
    for (const name of domesticOnly) {
      const input = inputs[name];
      input.required = !foreign;
      if (input.parentElement) input.parentElement.hidden = foreign;
    }
    for (const [name, input] of Object.entries(foreignInputs)) {
      const active = foreign && (
        (name !== "taker_nif" && name !== "taker_no_nif_reason")
        || (name === "taker_nif" && identityMode.value === "nif")
        || (name === "taker_no_nif_reason" && identityMode.value === "no-nif")
      );
      input.required = active;
      foreignLabels[name].hidden = !active;
    }
  }
  identityMode.addEventListener("change", syncTakerIdentity);
  syncTakerIdentity();
  const withholding = document.createElement("label");
  const select = document.createElement("select");
  select.name = "iss_withheld"; select.required = true;
  for (const [value, titleText] of [["", "Selecione após revisão"], ["false", "ISS não retido"], ["true", "ISS retido"]]) {
    const option = document.createElement("option"); option.value = value;
    option.textContent = titleText; select.append(option);
  }
  withholding.append("Retenção do ISS", select);
  const reviewedLabel = document.createElement("label");
  const reviewed = document.createElement("input");
  reviewed.type = "checkbox"; reviewed.required = true;
  reviewedLabel.append(reviewed, document.createTextNode(
    " Confirmo a revisão dos dados fiscais, competência, tomador, código de serviço e ISS. A aplicação não presume enquadramento tributário."
  ));
  const substitution = document.createElement("fieldset");
  substitution.id = "national-nfse-substitution";
  const toggleSubstitution = document.createElement("input");
  toggleSubstitution.type = "checkbox";
  toggleSubstitution.id = "national-nfse-substitution-toggle";
  const toggleLabel = document.createElement("label");
  toggleLabel.append(toggleSubstitution, document.createTextNode(
    " Preparar DPS de substituição nacional (nova emissão vinculada à nota original)"
  ));
  const originalLabel = document.createElement("label");
  originalLabel.textContent = "ID da NFS-e original autorizada";
  const originalInput = document.createElement("input");
  originalInput.name = "substitution_original_id"; originalInput.type = "text";
  originalInput.autocomplete = "off"; originalInput.maxLength = 128;
  originalLabel.append(originalInput);
  const reasonLabel = document.createElement("label");
  reasonLabel.textContent = "Código oficial de substituição";
  const reasonInput = document.createElement("select");
  reasonInput.name = "substitution_reason_code";
  for (const code of ["01", "02", "03", "04", "05", "99"]) {
    const option = document.createElement("option");
    option.value = code; option.textContent = code;
    reasonInput.append(option);
  }
  reasonLabel.append(reasonInput);
  const explanationLabel = document.createElement("label");
  explanationLabel.textContent = "Justificativa fiscal da substituição (15–255 caracteres)";
  const explanationInput = document.createElement("textarea");
  explanationInput.name = "substitution_reason_description";
  explanationInput.minLength = 15; explanationInput.maxLength = 255;
  explanationLabel.append(explanationInput);
  const approvalLabel = document.createElement("label");
  const substitutionApproval = document.createElement("input");
  substitutionApproval.type = "checkbox";
  approvalLabel.append(substitutionApproval, document.createTextNode(
    " Aprovo expressamente a vinculação à nota original, a revisão do motivo e a nova DPS."
  ));
  const substitutionHint = document.createElement("p");
  substitutionHint.className = "empty-state";
  substitutionHint.textContent = "A substituição nacional é uma nova DPS com a chave original. O NFCore verifica autorização, mesmo emissor, vínculo CANCEL e idempotência. Não reenvie em caso de retorno incerto.";
  substitution.append(
    toggleLabel, originalLabel, reasonLabel, explanationLabel,
    approvalLabel, substitutionHint,
  );
  const canSubstitute = bootstrapState.permissions.includes("document.cancel");
  substitution.hidden = !canSubstitute;
  const syncSubstitution = () => {
    const active = canSubstitute && toggleSubstitution.checked;
    originalInput.required = active;
    reasonInput.required = active;
    explanationInput.required = active;
    substitutionApproval.required = active;
    originalInput.disabled = !active;
    reasonInput.disabled = !active;
    explanationInput.disabled = !active;
    substitutionApproval.disabled = !active;
    originalLabel.hidden = !active;
    reasonLabel.hidden = !active;
    explanationLabel.hidden = !active;
    approvalLabel.hidden = !active;
    substitutionHint.hidden = !active;
  };
  toggleSubstitution.addEventListener("change", syncSubstitution);
  syncSubstitution();
  const submit = document.createElement("button");
  submit.type = "submit"; submit.className = "primary"; submit.textContent = "Preparar NFS-e revisada em homologação";
  const result = document.createElement("p"); result.id = "native-nfse-result";
  result.setAttribute("role", "status"); result.setAttribute("aria-live", "polite");
  form.append(withholding, reviewedLabel, substitution, submit, result); article.append(form);
  // Padrões salvos em Configurações preenchem só campos vazios; a revisão humana continua obrigatória.
  const defaultsHint = document.createElement("p");
  defaultsHint.className = "form-hint"; defaultsHint.id = "native-nfse-defaults-hint"; defaultsHint.hidden = true;
  form.insertBefore(defaultsHint, withholding);
  const defaultsUnit = selectedFiscalUnit;
  /** @type {string|null} */
  let defaultRate = null;
  const suggestIss = () => {
    if (!defaultRate) return;
    const gross = Number(inputs.gross_amount.value.trim());
    const deduction = Number(inputs.deduction_amount.value.trim() || "0");
    const base = gross - deduction;
    const suggestion = Number.isFinite(base) && base > 0
      ? ` Sugestão de ISS pela alíquota padrão: R$ ${(Math.round(base * Number(defaultRate)) / 100).toFixed(2)} — confira antes de informar.`
      : "";
    defaultsHint.textContent = `Padrões de NFS-e da unidade aplicados aos campos vazios (ISS ${defaultRate}%). Revise cada valor.${suggestion}`;
  };
  if (defaultsUnit) {
    void nfseDefaultsFor(defaultsUnit, "homologation").then((defaults) => {
      if (!defaults || !form.isConnected || selectedFiscalUnit !== defaultsUnit) return;
      if (!inputs.national_taxation_code.value && typeof defaults.national_taxation_code === "string") {
        inputs.national_taxation_code.value = defaults.national_taxation_code;
      }
      if (!inputs.municipal_service_code.value && typeof defaults.municipal_service_code === "string") {
        inputs.municipal_service_code.value = defaults.municipal_service_code;
      }
      if (!select.value && typeof defaults.iss_withheld === "boolean") select.value = defaults.iss_withheld ? "true" : "false";
      defaultRate = typeof defaults.iss_rate === "string" ? defaults.iss_rate : null;
      defaultsHint.hidden = false;
      suggestIss();
    });
  }
  inputs.gross_amount.addEventListener("input", suggestIss);
  inputs.deduction_amount.addEventListener("input", suggestIss);
  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      result.textContent = "Selecione unidade fiscal autorizada em homologação."; return;
    }
    const payload = {
      ...Object.fromEntries(Object.entries(inputs)
        .filter(([key, input]) => (identityMode.value === "br" || !domesticOnly.has(key))
          && (!["nbs_code", "municipal_taxation_detail"].includes(key) || Boolean(input.value.trim())))
        .map(([key, input]) => [key, input.value.trim()])),
      ...(identityMode.value === "br" ? {} : Object.fromEntries(
        Object.entries(foreignInputs).filter(([key]) =>
          (key !== "taker_nif" && key !== "taker_no_nif_reason")
          || (key === "taker_nif" && identityMode.value === "nif")
          || (key === "taker_no_nif_reason" && identityMode.value === "no-nif")
        ).map(([key, input]) => [key, input.value.trim()])
      )),
      unit_id: selectedFiscalUnit, environment: "homologation",
      rule_version: Number(inputs.rule_version.value),
      iss_withheld: select.value === "true",
      fiscal_review_approved: reviewed.checked,
      ...(canSubstitute && toggleSubstitution.checked ? {
        substitution_original_id: originalInput.value.trim(),
        substitution_reason_code: reasonInput.value,
        substitution_reason_description: explanationInput.value.trim(),
        substitution_human_approval: substitutionApproval.checked,
      } : {}),
    };
    if (!Number.isSafeInteger(payload.rule_version)) {
      result.textContent = "Informe a versão fiscal inteira."; return;
    }
    const fingerprint = JSON.stringify(payload);
    if (attempt && attempt.fingerprint !== fingerprint) {
      result.textContent = "Os dados mudaram após tentativa incerta. Consulte o pedido original."; return;
    }
    attempt ||= {fingerprint, key: crypto.randomUUID()};
    submit.disabled = true; result.textContent = "Preparando documento no motor fiscal próprio...";
    try {
      const prepared = await api("/v1/portal/operations/prepareNativeNfse", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key},
        body: JSON.stringify(payload),
      });
      operationDocument.value = String(prepared.document_id);
      result.textContent = "NFS-e preparada: " + String(prepared.document_id)
        + " (" + String(prepared.numbering_authority || "numeração fiscal durável") + ")."
        + " Referência preenchida na emissão. Documento não transmitido nem autorizado.";
      if (prepared.dps_numbering === "reserved_durable"
        && Number.isSafeInteger(prepared.dps_series)
        && Number.isSafeInteger(prepared.dps_number)) {
        result.textContent += " DPS série " + prepared.dps_series
          + ", número " + prepared.dps_number + " já reservados de forma durável.";
      }
      if (prepared.fiscal_policy_state === "review_required_before_sefin") {
        result.textContent += " BLOQUEIO FISCAL: falta política tributária nacional aprovada e instalada."
          + " Esta DPS não recebe uma política retroativa: revise e instale a política"
          + " e prepare NOVO documento com nova referência antes de transmitir."
          + " Não reutilize a numeração nem retransmita esta preparação bloqueada.";
      } else if (prepared.fiscal_policy_state === "reviewed_policy_pinned_at_preparation") {
        result.textContent += " Política revisada vinculada; vigência e integridade"
          + " serão novamente verificadas antes do envio oficial.";
      }
      attempt = null;
    } catch (error) {
      result.textContent = (error instanceof Error ? error.message : "Preparação falhou")
        + " Não gere outra ordem enquanto houver resultado incerto.";
    } finally { submit.disabled = false; }
  });
}

/** National 101101 events use the same authenticated fiscal Portal and provider. */
/** @param {HTMLElement} article */
function appendNationalNfseCancellation(article) {
  const ops = bootstrapState?.projection.configured_fiscal_operations;
  if (!bootstrapState?.permissions.includes("document.cancel")
    || !Array.isArray(ops) || !ops.includes("cancelNationalNfse")
    || selectedFiscalEnvironment !== "homologation") return;
  const form = document.createElement("form");
  form.id = "national-nfse-cancellation";
  form.className = "panel-form";
  const heading = document.createElement("h3");
  heading.textContent = "Cancelar NFS-e Nacional — evento oficial 101101";
  const hint = document.createElement("p");
  hint.className = "empty-state";
  hint.textContent = "A nota original deve estar autorizada e possuir XML fiscal assinado. A ação registra autorização humana, reivindica o cancelamento em banco e envia apenas um evento assinado. Resposta incerta exige consulta oficial, nunca novo POST.";
  const referenceLabel = document.createElement("label");
  referenceLabel.textContent = "ID do documento autorizado no NFCore";
  const reference = document.createElement("input");
  reference.type = "text"; reference.required = true;
  reference.maxLength = 128; reference.autocomplete = "off";
  referenceLabel.append(reference);
  const codeLabel = document.createElement("label");
  codeLabel.textContent = "Motivo fiscal oficial";
  const code = document.createElement("select");
  for (const [value, label] of [
    ["1", "1 — Erro na emissão"],
    ["2", "2 — Serviço não prestado"],
    ["9", "9 — Outros"],
  ]) {
    const option = document.createElement("option");
    option.value = value; option.textContent = label; code.append(option);
  }
  codeLabel.append(code);
  const descriptionLabel = document.createElement("label");
  descriptionLabel.textContent = "Justificativa (15–255 caracteres)";
  const description = document.createElement("textarea");
  description.minLength = 15; description.maxLength = 255;
  description.required = true; descriptionLabel.append(description);
  const approveLabel = document.createElement("label");
  const approve = document.createElement("input");
  approve.type = "checkbox"; approve.required = true;
  approveLabel.append(approve, document.createTextNode(
    " Confirmo a decisão humana de cancelar a NFS-e original no ambiente autorizado."
  ));
  const button = document.createElement("button");
  button.type = "submit"; button.className = "primary";
  button.textContent = "Registrar e transmitir cancelamento 101101";
  const result = document.createElement("p");
  result.id = "national-nfse-cancellation-result";
  result.setAttribute("role", "status");
  result.setAttribute("aria-live", "polite");
  form.append(
    heading, hint, referenceLabel, codeLabel,
    descriptionLabel, approveLabel, button, result,
  );
  article.append(form);
  let submitted = false;
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (submitted || !form.reportValidity()) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      result.textContent = "Selecione uma unidade fiscal autorizada."; return;
    }
    const payload = {
      unit_id: selectedFiscalUnit, environment: "homologation",
      document_id: reference.value.trim(), human_approval: approve.checked,
      reason_code: code.value, reason_description: description.value.trim(),
    };
    submitted = true;
    button.disabled = true;
    result.textContent = "Registrando decisão e verificando evento oficial assinado...";
    try {
      const response = await api("/v1/portal/operations/cancelNationalNfse", {
        method: "POST",
        headers: {
          "X-CSRF-Token": csrfToken(), "Idempotency-Key": crypto.randomUUID(),
        },
        body: JSON.stringify(payload),
      });
      result.textContent = response.official_fiscal_confirmation
        ? "Cancelamento confirmado pelo evento oficial assinado. Evidência arquivada."
        : "Cancelamento ainda não confirmado. Consulte antes de qualquer nova ação.";
    } catch (error) {
      result.textContent = (error instanceof Error ? error.message : "Evento não confirmado")
        + " Não reenvie. Reabra o documento e reconcilie a situação oficial.";
    }
  });
}

/** Consult an uncertain national 101101 without any new provider POST. */
/** @param {HTMLElement} article */
function appendNationalNfseCancellationRecovery(article) {
  const ops = bootstrapState?.projection.configured_fiscal_operations;
  if (!bootstrapState?.permissions.includes("reconciliation.execute")
    || !Array.isArray(ops) || !ops.includes("reconcileNationalNfseCancellation")
    || selectedFiscalEnvironment !== "homologation") return;
  const form = document.createElement("form");
  form.id = "national-nfse-cancellation-recovery";
  form.className = "panel-form";
  const heading = document.createElement("h3");
  heading.textContent = "Conciliar cancelamento nacional 101101";
  const info = document.createElement("p");
  info.className = "empty-state";
  info.textContent = "Para um cancelamento de resultado incerto, execute somente a consulta oficial do evento existente. A operação não retransmite a solicitação nem altera uma nota sem prova fiscal assinada.";
  const documentLabel = document.createElement("label");
  documentLabel.textContent = "ID da NFS-e original no NFCore";
  const documentInput = document.createElement("input");
  documentInput.type = "text"; documentInput.required = true;
  documentInput.maxLength = 128; documentInput.autocomplete = "off";
  documentLabel.append(documentInput);
  const button = document.createElement("button");
  button.type = "submit"; button.className = "primary";
  button.textContent = "Consultar evento nacional existente (somente leitura)";
  const status = document.createElement("p");
  status.id = "national-nfse-cancellation-recovery-result";
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  form.append(heading, info, documentLabel, button, status);
  article.append(form);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!form.reportValidity() || !selectedFiscalUnit) return;
    button.disabled = true;
    status.textContent = "Consultando a confirmação oficial do evento...";
    try {
      const result = await api("/v1/portal/operations/reconcileNationalNfseCancellation", {
        method: "POST",
        headers: {
          "X-CSRF-Token": csrfToken(),
          "Idempotency-Key": crypto.randomUUID(),
        },
        body: JSON.stringify({
          unit_id: selectedFiscalUnit, environment: "homologation",
          document_id: documentInput.value.trim(),
        }),
      });
      status.textContent = result.official_fiscal_confirmation
        ? "Evento 101101 confirmado e arquivado. Cancelamento concluído."
        : "Sem confirmação oficial. Mantenha o pedido original e não reenvie o cancelamento.";
    } catch (error) {
      status.textContent = (error instanceof Error ? error.message : "Consulta indisponível")
        + " Nenhum reenvio fiscal será realizado.";
    } finally { button.disabled = false; }
  });
}

/** Present the municipal form only after the existing scoped issuer projection confirms Extrema.
 * The server remains the sole fiscal and permission authority; this read is not readiness.
 * @param {HTMLElement} article */
async function appendExtremaNfsePreparation(article) {
  const state = bootstrapState;
  const unit = selectedFiscalUnit, environment = selectedFiscalEnvironment, generation = surfaceGeneration;
  if (!state?.permissions.includes("configuration.write")
    || !state.permissions.includes("document.issue") || !state.permissions.includes("portal.read")
    || !["owner", "admin"].includes(state.role) || !unit || environment !== "homologation"
    || !authorizedFiscalUnits().some(item => item.unit_id === unit && item.environments.includes(environment))) return;
  const current = () => article.isConnected && bootstrapState === state && generation === surfaceGeneration
    && selectedFiscalUnit === unit && selectedFiscalEnvironment === environment;
  const unavailable = () => {
    if (!current()) return;
    const notice = document.createElement("p");
    notice.className = "empty-state";
    notice.setAttribute("role", "status");
    notice.textContent = "Preparação municipal específica indisponível: não foi possível confirmar o perfil fiscal vigente da unidade. Consulte a configuração fiscal.";
    article.append(notice);
  };
  let response;
  try {
    response = await api("/v1/portal/surfaces/tax-reform?" + new URLSearchParams({
      unit_id:unit, environment, limit:"1", offset:"0",
    }));
  } catch {
    unavailable(); return;
  }
  if (!current()) return;
  const profile = response?.surface === "tax-reform" && Array.isArray(response.rows) && response.rows.length === 1
    ? response.rows[0] : null;
  if (!profile || profile.record_type !== "rtc_issuer" || profile.status !== "profile_effective"
    || profile.unit_id !== unit || profile.environment !== environment
    || typeof profile.state_code !== "string" || typeof profile.municipality_ibge_code !== "string"
    || !/^\d{7}$/.test(profile.municipality_ibge_code)) {
    unavailable(); return;
  }
  if (profile.state_code !== "MG" || profile.municipality_ibge_code !== "3125101") return;
  const info = document.createElement("p");
  info.className = "empty-state";
  info.textContent = "Somente para emitentes de Extrema/MG (NFS-e WebISS 2.02/RTC). Unidades de outros municípios usam o formulário de NFS-e acima. Preparação fiscal somente em homologação, com revisão humana explícita. Preparar um RPS não é emitir uma NFS-e. Sem certificado A1 e vínculo municipal aprovados, a transmissão permanece bloqueada.";
  article.append(info);
  const form = document.createElement("form");
  form.id = "extrema-nfse-preparation";
  form.className = "panel-form";
  const heading = document.createElement("h3");
  heading.textContent = "Preparar serviço fiscal revisado — Extrema";
  form.append(heading);
  /** @type {Record<string, HTMLInputElement>} */
  const inputs = {};
  /** @type {Array<[string, string, string, string, boolean]>} */
  const fields = [
    ["source_id", "Referência única do serviço aprovado", "text", "", true],
    ["competence_date", "Competência do serviço", "date", "", true],
    ["taker_cnpj", "CNPJ do tomador", "text", "[0-9]{14}", true],
    ["taker_name", "Razão social do tomador", "text", "", true],
    ["service_code", "Código municipal da lista de serviços", "text", "", true],
    ["description", "Descrição detalhada do serviço", "text", "", true],
    ["gross_amount", "Valor bruto (R$, duas casas decimais)", "text", "[0-9]+\\.[0-9]{2}", true],
    ["deduction_amount", "Deduções (R$, duas casas decimais)", "text", "[0-9]+\\.[0-9]{2}", true],
    ["iss_rate_fraction", "Alíquota de ISS em fração (ex.: 0.0300 = 3%)", "text", "0(\\.[0-9]{1,4})?|1(\\.0{1,4})?", true],
    ["exigibilidade_iss", "Exigibilidade ISS (código 1–7)", "text", "[1-7]", true],
    ["incidence_municipality", "Município de incidência (IBGE)", "text", "3125101", true],
    ["nbs_code", "Código NBS validado", "text", "[0-9]{9}", true],
    ["rtc_operation_indicator", "Código da operação IBS/CBS", "text", "[0-9]{6}", true],
    ["rtc_cst", "CST IBS/CBS validado", "text", "[0-9]{3}", true],
    ["rtc_tax_class", "cClassTrib IBS/CBS validada", "text", "[0-9]{6}", true],
    ["rule_reference", "Identificador da regra fiscal aprovada e fonte normativa", "text", "", true],
    ["rule_version", "Versão publicada da regra", "number", "", true],
    ["rps_series", "Série do RPS", "number", "", true],
  ];
  for (const [name, title, type, pattern, required] of fields) {
    const label = document.createElement("label");
    label.textContent = title;
    const field = document.createElement("input");
    field.name = name;
    field.id = "extrema-" + name.replaceAll("_", "-");
    field.type = type;
    field.required = required;
    if (pattern && type === "text") field.pattern = pattern;
    if (name === "rps_series") { field.min = "0"; field.max = "99999"; field.step = "1"; }
    if (name === "rule_version") { field.min = "1"; field.max = "99999"; field.step = "1"; }
    if (name === "incidence_municipality") field.value = "3125101";
    field.autocomplete = "off";
    if (["source_id", "description", "rule_reference"].includes(name)) field.maxLength = name === "description" ? 1000 : 256;
    inputs[name] = field;
    label.append(field); form.append(label);
  }
  /** @type {Record<string, HTMLSelectElement>} */
  const decisions = {};
  for (const [name, title] of [
    ["iss_withheld", "ISS retido pelo tomador (conforme parecer)"],
    ["incentive_fiscal", "Incentivo fiscal aplicável e aprovado"],
  ]) {
    const label = document.createElement("label");
    const select = document.createElement("select");
    select.name = name; select.required = true;
    for (const [value, text] of [["", "Selecione após revisão"], ["false", "Não"], ["true", "Sim"]]) {
      const option = document.createElement("option"); option.value = value;
      option.textContent = text; select.append(option);
    }
    label.append(title, select); decisions[name] = select; form.append(label);
  }
  const attestationLabel = document.createElement("label");
  const attestation = document.createElement("input");
  attestation.type = "checkbox"; attestation.required = true;
  attestationLabel.append(
    attestation,
    document.createTextNode(" Confirmo que revisei a competência, tomador, serviço, imposto e códigos RTC com a regra fiscal indicada. A aplicação não decide tributos por mim."),
  );
  const result = document.createElement("p");
  result.id = "extrema-preparation-result";
  result.setAttribute("role", "status");
  result.setAttribute("aria-live", "polite");
  const submit = document.createElement("button");
  submit.type = "submit"; submit.className = "primary";
  submit.textContent = "Preparar RPS em homologação";
  form.append(attestationLabel, submit, result);
  article.append(form);
  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!current()) {
      result.textContent = "A unidade ou sessão mudou. Consulte novamente o perfil fiscal vigente.";
      return;
    }
    const payload = {
      unit_id: unit,
      environment: "homologation",
      ...Object.fromEntries(Object.entries(inputs).map(([key, value]) => [key, value.value.trim()])),
      iss_withheld: decisions.iss_withheld.value === "true",
      incentive_fiscal: decisions.incentive_fiscal.value === "true",
      rule_version: Number(inputs.rule_version.value),
      rps_series: Number(inputs.rps_series.value),
      fiscal_review_approved: attestation.checked,
    };
    if (![payload.rule_version, payload.rps_series].every(Number.isSafeInteger)) {
      result.textContent = "Informe série e versão fiscal válidas."; return;
    }
    const fingerprint = JSON.stringify(payload);
    if (attempt && attempt.fingerprint !== fingerprint) {
      result.textContent = "O conteúdo mudou. Consulte o documento anterior antes de criar outra tentativa.";
      return;
    }
    attempt ||= {fingerprint, key: crypto.randomUUID()};
    submit.disabled = true;
    result.textContent = "Preparando e reservando RPS no armazenamento fiscal canônico...";
    try {
      const output = await api("/v1/portal/operations/prepareExtremaNfse", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key},
        body: JSON.stringify(payload),
      });
      result.textContent = "RPS preparado: " + String(output.document_id)
        + ". Série " + String(output.rps_series) + ", número " + String(output.rps_number)
        + ". Estado: " + String(output.status)
        + ". NÃO é autorização municipal. Use a emissão governada com a referência e depois a conciliação.";
      attempt = null;
      form.reset();
    } catch (error) {
      result.textContent = (error instanceof Error ? error.message : "Falha de preparação")
        + " Preserve a referência e não gere outro pedido sem verificar o estado.";
    } finally {
      submit.disabled = false;
    }
  });
}

/** @param {HTMLElement} article */
function appendExtremaCancellation(article) {
  const operations = bootstrapState?.projection.configured_fiscal_operations;
  if (!bootstrapState?.permissions.includes("document.cancel")
    || !Array.isArray(operations) || !operations.includes("cancelExtremaNfse")) return;
  const form = document.createElement("form");
  form.id = "extrema-cancel-form";
  form.className = "panel-form";
  const heading = document.createElement("h3");
  heading.textContent = "Cancelar NFS-e de Extrema (homologação)";
  const explain = document.createElement("p");
  explain.textContent = "Utilize somente a referência de uma nota autorizada pelo WebISS. O NFCore conferirá o XML original e o CNPJ da unidade. Resposta incerta exige consulta; nunca repita o cancelamento automaticamente.";
  const refLabel = document.createElement("label");
  refLabel.textContent = "Referência original da NFS-e autorizada";
  const ref = document.createElement("input");
  ref.required = true; ref.maxLength = 128; ref.autocomplete = "off";
  refLabel.append(ref);
  const reasonLabel = document.createElement("label");
  reasonLabel.textContent = "Código oficial do motivo do cancelamento";
  const reason = document.createElement("select"); reason.required = true;
  for (const [code, title] of [
    ["", "Selecione após análise fiscal"], ["1", "1"], ["2", "2"],
    ["3", "3"], ["4", "4"], ["5", "5"],
  ]) {
    const opt = document.createElement("option"); opt.value = code;
    opt.textContent = title; reason.append(opt);
  }
  reasonLabel.append(reason);
  const approval = document.createElement("input");
  approval.type = "checkbox"; approval.required = true;
  const approvalLabel = document.createElement("label");
  approvalLabel.append(approval, document.createTextNode(
    " Conferi a nota original, o motivo oficial, a identidade e a autorização humana para o evento irreversível.",
  ));
  const send = document.createElement("button");
  send.type = "submit"; send.className = "primary";
  send.textContent = "Solicitar cancelamento governado";
  const status = document.createElement("p");
  status.setAttribute("role", "status"); status.setAttribute("aria-live", "polite");
  form.append(heading, explain, refLabel, reasonLabel, approvalLabel, send, status);
  article.append(form);
  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      status.textContent = "Escolha a unidade habilitada em homologação.";
      return;
    }
    const payload = {
      unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
      document_id: ref.value.trim(), cancellation_code: reason.value,
      human_approval: approval.checked,
    };
    const fingerprint = JSON.stringify(payload);
    if (attempt && attempt.fingerprint !== fingerprint) {
      status.textContent = "Há um cancelamento pendente com conteúdo diferente. Consulte o estado original antes de alterar.";
      return;
    }
    attempt ||= {fingerprint, key: crypto.randomUUID()};
    send.disabled = true; status.textContent = "Revisando a nota, o certificado e o evento fiscal...";
    try {
      const response = await api("/v1/portal/operations/cancelExtremaNfse", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key},
        body: JSON.stringify(payload),
      });
      status.textContent = response.official_fiscal_confirmation
        ? "Cancelamento municipal confirmado. Consulte o XML arquivado."
        : "O WebISS rejeitou ou não confirmou o cancelamento. Consulte o estado antes de outra tentativa.";
      attempt = null;
    } catch (error) {
      status.textContent = (error instanceof Error ? error.message : "Cancelamento não confirmado")
        + " Resultado incerto: não envie outra solicitação sem conciliar com o WebISS.";
    } finally { send.disabled = false; }
  });
}

/** Reviewed municipal operation surfaces use the same session/CSRF/UoW as the API.
 * Never infer provider readiness or submit a second mutation after an uncertain result.
 */
/**
 * @typedef {Object} ReviewedMunicipalWebSpec
 * @property {string} title
 * @property {"mutation"|"recovery"} kind
 * @property {Array<[string, string]>} fields
 * @property {string[]} [codes]
 * @property {string} [reason]
 * @property {string} [reasonLabel]
 * @property {number} [min]
 * @property {number} [max]
 */
/** @type {Readonly<Record<string, ReviewedMunicipalWebSpec>>} */
const reviewedMunicipalWebActions = Object.freeze({
  cancelOsascoNfse: {
    title: "Cancelar NFS-e — Osasco RTC", kind: "mutation",
    fields: [["document_id", "ID da NFS-e original autorizada"]],
    reason: "cancellation_reason", reasonLabel: "Justificativa de cancelamento (1–500 caracteres)",
    min: 1, max: 500,
  },
  substituteOsascoNfse: {
    title: "Substituição — Osasco RTC (cancelamento tipo S)", kind: "mutation",
    fields: [["original_id", "ID da NFS-e original autorizada"],
      ["replacement_id", "ID do RPS substituto já preparado"]],
    reason: "cancellation_reason", reasonLabel: "Justificativa fiscal revisada (1–500 caracteres)",
    min: 1, max: 500,
  },
  cancelSantanaNfse: {
    title: "Cancelar NFS-e — Santana de Parnaíba Simpliss", kind: "mutation",
    fields: [["document_id", "ID da NFS-e original autorizada"]],
    codes: ["1", "2", "9"], reason: "reason_description",
    reasonLabel: "Descrição fiscal revisada (15–255 caracteres)", min: 15, max: 255,
  },
  substituteSantanaNfse: {
    title: "Substituir NFS-e — Santana de Parnaíba Simpliss", kind: "mutation",
    fields: [["original_id", "ID da NFS-e original autorizada"],
      ["replacement_id", "ID da nova DPS previamente preparada"]],
    codes: ["01", "02", "03", "04", "05", "99"], reason: "reason_description",
    reasonLabel: "Justificativa fiscal revisada (15–255 caracteres)", min: 15, max: 255,
  },
  inspectCajamarNfseCancellation: {
    title: "Investigar cancelamento — Cajamar GeisWeb", kind: "recovery",
    fields: [["document_id", "ID da nota original"]],
  },
  reconcileSantanaNfseCancellation: {
    title: "Conciliar cancelamento — Santana Simpliss", kind: "recovery",
    fields: [["document_id", "ID da nota original"]],
  },
  reconcileSantanaNfseSubstitution: {
    title: "Conciliar substituição — Santana Simpliss", kind: "recovery",
    fields: [["original_id", "ID da nota original"],
      ["replacement_id", "ID da nova DPS"]],
  },
  reconcileJundiaiNfseCancellation: {
    title: "Conciliar cancelamento — Jundiaí GissOnline", kind: "recovery",
    fields: [["document_id", "ID da nota original"]],
  },
  reconcileGuarulhosNfseCancellation: {
    title: "Conciliar cancelamento — Guarulhos GissOnline", kind: "recovery",
    fields: [["document_id", "ID da nota original"]],
  },
});

/** @param {HTMLElement} article @param {keyof typeof reviewedMunicipalWebActions} operation */
function appendReviewedMunicipalWebAction(article, operation) {
  const spec = reviewedMunicipalWebActions[operation];
  if (!spec) return;
  const configured = bootstrapState?.projection.configured_fiscal_operations;
  if (!Array.isArray(configured) || !configured.includes(operation)) return;
  const recovery = spec.kind === "recovery";
  const permissions = bootstrapState?.permissions || [];
  if (recovery && !permissions.includes("reconciliation.execute")) return;
  if (!recovery && !permissions.includes("document.cancel")) return;
  if (!recovery && operation.startsWith("substitute")
    && !permissions.includes("document.issue")) return;

  const form = document.createElement("form");
  form.id = "reviewed-municipal-" + operation;
  form.className = "panel-form";
  const title = document.createElement("h3"); title.textContent = spec.title;
  const help = document.createElement("p");
  help.textContent = recovery
    ? "Consulta oficial somente leitura. Um estado pendente não confirma o evento nem autoriza repetir a transmissão."
    : "Conferir a nota original e o vínculo fiscal antes de autorizar. Se o retorno for incerto, NÃO retransmita: use a reconciliação ou consulte o histórico. Preparar e transmitir são etapas diferentes.";
  form.append(title, help);
  /** @type {Record<string, HTMLInputElement>} */
  const inputs = {};
  for (const [key, caption] of spec.fields) {
    const label = document.createElement("label"); label.textContent = caption;
    const input = document.createElement("input");
    input.type = "text"; input.required = true; input.maxLength = 128;
    input.autocomplete = "off"; input.name = key; label.append(input);
    inputs[key] = input; form.append(label);
  }
  /** @type {HTMLSelectElement | null} */
  let reasonCode = null;
  if (spec.codes) {
    const label = document.createElement("label");
    label.textContent = "Código oficial do motivo (confira o contrato municipal)";
    reasonCode = document.createElement("select"); reasonCode.required = true;
    for (const code of ["", ...spec.codes]) {
      const item = document.createElement("option");
      item.value = code;
      item.textContent = code ? "Código " + code : "Selecione o código revisado";
      reasonCode.append(item);
    }
    label.append(reasonCode); form.append(label);
  }
  /** @type {HTMLTextAreaElement | null} */
  let reason = null;
  if (spec.reason) {
    const label = document.createElement("label");
    label.textContent = spec.reasonLabel || "Justificativa fiscal revisada";
    reason = document.createElement("textarea");
    reason.required = true; reason.minLength = spec.min || 1; reason.maxLength = spec.max || 500;
    reason.rows = 3; label.append(reason); form.append(label);
  }
  /** @type {HTMLInputElement | null} */
  let approved = null;
  if (!recovery) {
    const label = document.createElement("label");
    approved = document.createElement("input");
    approved.type = "checkbox"; approved.required = true;
    label.append(approved, document.createTextNode(
      " Validei emitente, competência, documentos, motivo e autorizo esta operação fiscal."
    ));
    form.append(label);
  }
  const submit = document.createElement("button");
  submit.className = "primary"; submit.type = "submit";
  submit.textContent = operation === "inspectCajamarNfseCancellation"
    ? "Consultar nota original (sem retransmitir)"
    : recovery ? "Consultar confirmação municipal" : "Autorizar operação fiscal";
  const status = document.createElement("p");
  status.setAttribute("role", "status"); status.setAttribute("aria-live", "polite");
  form.append(submit, status); article.append(form);

  let attempted = false;
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!form.reportValidity() || (!recovery && attempted)) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      status.textContent = "Selecione uma unidade fiscal autorizada de homologação.";
      return;
    }
    /** @type {Record<string, string | boolean>} */
    const payload = {
      unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
    };
    for (const [key, input] of Object.entries(inputs)) payload[key] = input.value.trim();
    if (reasonCode) payload.reason_code = reasonCode.value;
    if (reason && spec.reason) payload[spec.reason] = reason.value.trim();
    if (!recovery) payload.human_approval = approved?.checked === true;
    if (payload.original_id && payload.replacement_id
      && payload.original_id === payload.replacement_id) {
      status.textContent = "Nota original e documento substituto devem ser diferentes.";
      return;
    }
    const key = crypto.randomUUID();
    if (!recovery) attempted = true;
    submit.disabled = true;
    status.textContent = recovery
      ? "Consultando o retorno oficial sem retransmitir o evento..."
      : "Enviando uma única solicitação autorizada. Resultado incerto exige conciliação.";
    try {
      const reply = await api("/v1/portal/operations/" + operation, {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": key},
        body: JSON.stringify(payload),
      });
      status.textContent = reply.official_fiscal_confirmation === true
        ? "Confirmação fiscal oficial registrada. Consulte XML e histórico do documento."
        : "Operação pendente ou não confirmada. Consulte a reconciliação; não retransmita.";
      if (reply.recovery_required === true) {
        status.textContent += " Recuperação oficial necessária.";
      }
      if (operation === "inspectCajamarNfseCancellation") {
        if (reply.query_status === "invoice_found") {
          status.textContent += " Nota localizada; isso não comprova cancelamento.";
        } else if (reply.query_status === "invoice_query_error") {
          status.textContent += " Consulta municipal sem confirmação da nota.";
          if (typeof reply.rejection_code === "string") {
            status.textContent += " Código municipal: " + reply.rejection_code + ".";
          }
        }
        if (typeof reply.entry_id === "string") {
          status.textContent += " Referência da evidência arquivada: " + reply.entry_id + ".";
        }
      }
    } catch (error) {
      status.textContent = (error instanceof Error ? error.message : "Resultado incerto")
        + (recovery ? " Consulta indisponível." :
          " Pode ter sido recebido. NÃO retransmita; concilie primeiro.");
    } finally {
      if (recovery) submit.disabled = false;
    }
  });
}

/** Governed Cajamar cancellation on the SAME authenticated fiscal Portal.
 * @param {HTMLElement} article
 */
function appendCajamarCancellation(article) {
  const operations = bootstrapState?.projection.configured_fiscal_operations;
  if (!bootstrapState?.permissions.includes("document.cancel")
    || !Array.isArray(operations) || !operations.includes("cancelCajamarNfse")) return;
  const form = document.createElement("form");
  form.id = "cajamar-cancellation-form";
  form.className = "panel-form";
  const heading = document.createElement("h3");
  heading.textContent = "Cancelar NFS-e de Cajamar (homologação)";
  const notice = document.createElement("p");
  notice.textContent = "O cancelamento direto é admitido até dia 10 do mês seguinte à competência. Fora do prazo, siga o processo administrativo municipal; o NFCore não substituirá a decisão do Fisco. Resposta incerta não autoriza retransmissão.";
  const refLabel = document.createElement("label");
  refLabel.textContent = "Referência da NFS-e original";
  const ref = document.createElement("input");
  ref.required = true; ref.maxLength = 128; ref.autocomplete = "off";
  refLabel.append(ref);
  const motiveLabel = document.createElement("label");
  motiveLabel.textContent = "Motivo fiscal permitido (Decreto nº 7.311/2024)";
  const motive = document.createElement("select");
  motive.required = true;
  for (const [code, title] of [
    ["", "Selecione o motivo legal"],
    ["service_not_provided", "Serviço não prestado"],
    ["duplicate_invoice", "NFS-e emitida em duplicidade"],
    ["incorrect_taker", "Erro de identificação do tomador"],
    ["incorrect_amount", "Erro no valor da NFS-e"],
  ]) {
    const opt = document.createElement("option");
    opt.value = code; opt.textContent = title; motive.append(opt);
  }
  motiveLabel.append(motive);
  const approvedLabel = document.createElement("label");
  const approved = document.createElement("input");
  approved.type = "checkbox"; approved.required = true;
  approvedLabel.append(approved, document.createTextNode(
    " Verifiquei o emitente, a nota original, sua situação e autorizo esta operação fiscal.",
  ));
  const submit = document.createElement("button");
  submit.type = "submit"; submit.className = "primary";
  submit.textContent = "Solicitar cancelamento GeisWeb";
  const result = document.createElement("p");
  result.setAttribute("role", "status"); result.setAttribute("aria-live", "polite");
  form.append(heading, notice, refLabel, motiveLabel, approvedLabel, submit, result);
  article.append(form);
  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      result.textContent = "Selecione unidade autorizada de homologação."; return;
    }
    const payload = {
      unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
      document_id: ref.value.trim(), cancellation_reason: motive.value,
      human_approval: approved.checked,
    };
    const fingerprint = JSON.stringify(payload);
    if (attempt && attempt.fingerprint !== fingerprint) {
      result.textContent = "Pedido fiscal pendente com conteúdo diferente. Consulte o original."; return;
    }
    attempt ||= {fingerprint, key: crypto.randomUUID()};
    submit.disabled = true;
    result.textContent = "Conferindo prova original e transmitindo um único cancelamento...";
    try {
      const reply = await api("/v1/portal/operations/cancelCajamarNfse", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key},
        body: JSON.stringify(payload),
      });
      result.textContent = reply.official_fiscal_confirmation
        ? "Cancelamento Cajamar confirmado. Evento arquivado no documento original."
        : reply.recovery_required === true
          ? "Resultado municipal incerto. Nota em investigação; NÃO retransmita."
          : "A prefeitura rejeitou o pedido. Consulte o evento fiscal antes de outra ação.";
      attempt = null;
    } catch (error) {
      result.textContent = (error instanceof Error ? error.message : "Cancelamento não confirmado")
        + " Não retransmita: consulte o histórico e reconcilie o estado do pedido.";
    } finally { submit.disabled = false; }
  });
}

/** Human-reviewed Jundiaí GissOnline v2.04 events on the existing fiscal Portal.
 * @param {HTMLElement} article
 * @param {"cancelJundiaiNfse"|"substituteJundiaiNfse"|"cancelGuarulhosNfse"|"substituteGuarulhosNfse"} operation
 */
function appendJundiaiFiscalEvent(article, operation) {
  const available = bootstrapState?.projection.configured_fiscal_operations;
  const substitution = operation.startsWith("substitute");
  const guarulhos = operation.includes("Guarulhos");
  const city = guarulhos ? "Guarulhos" : "Jundiaí";
  const formPrefix = guarulhos ? "guarulhos" : "jundiai";
  if (!bootstrapState?.permissions.includes("document.cancel")
    || (substitution && !bootstrapState?.permissions.includes("document.issue"))
    || !Array.isArray(available) || !available.includes(operation)) return;
  const form = document.createElement("form");
  form.id = formPrefix + (substitution ? "-substitute-form" : "-cancel-form");
  form.className = "panel-form";
  const heading = document.createElement("h3");
  heading.textContent = substitution
    ? "Revisar substituição — " + city + " GissOnline 2.04"
    : "Cancelar NFS-e — " + city + " GissOnline 2.04";
  const notice = document.createElement("p");
  notice.textContent = substitution
    ? "Confira a NFS-e autorizada e um RPS substituto previamente preparado. A primeira etapa cancela a nota original; a emissão do substituto é separada, após confirmação oficial. O vínculo não representa substituição municipal atômica."
    : "A nota original deve estar autorizada. A confirmação municipal é verificada por XML oficial; se o retorno for incerto, não retransmita o cancelamento.";
  /** @param {string} text */
  function reference(text) {
    const label = document.createElement("label");
    label.textContent = text;
    const input = document.createElement("input");
    input.type = "text";
    input.required = true;
    input.maxLength = 128;
    input.autocomplete = "off";
    label.append(input); form.append(label);
    return input;
  }
  const original = reference("ID da nota fiscal original autorizada");
  const replacement = substitution ? reference("ID do RPS substituto preparado") : null;
  const codeLabel = document.createElement("label");
  codeLabel.textContent = "Código oficial de cancelamento GissOnline";
  const code = document.createElement("select");
  code.required = true;
  for (const [value, label] of [
    ["", "Escolha o código fiscal revisado"],
    ["1", "Código de cancelamento 1"],
    ["2", "Código de cancelamento 2"],
    ["4", "Código de cancelamento 4"],
  ]) {
    const option = document.createElement("option");
    option.value = value; option.textContent = label; code.append(option);
  }
  codeLabel.append(code);
  const approvalLabel = document.createElement("label");
  const approval = document.createElement("input");
  approval.type = "checkbox"; approval.required = true;
  approvalLabel.append(approval, document.createTextNode(
    " Conferi o emitente, o documento original, o código e autorizo esta operação fiscal."
  ));
  const submit = document.createElement("button");
  submit.type = "submit"; submit.className = "primary";
  submit.textContent = substitution ? "Solicitar revisão de substituição" : "Cancelar nota original";
  const output = document.createElement("p");
  output.setAttribute("role", "status"); output.setAttribute("aria-live", "polite");
  form.append(heading, notice, codeLabel, approvalLabel, submit, output);
  article.append(form);
  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      output.textContent = "Selecione uma unidade fiscal autorizada em homologação."; return;
    }
    const payload = {
      unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
      ...(substitution
        ? {original_id: original.value.trim(), replacement_id: replacement?.value.trim() || ""}
        : {document_id: original.value.trim()}),
      reason_code: code.value, human_approval: approval.checked,
    };
    const fingerprint = JSON.stringify(payload);
    if (attempt && attempt.fingerprint !== fingerprint) {
      output.textContent = "Já existe um evento pendente. Não altere nem retransmita a solicitação.";
      return;
    }
    attempt ||= {fingerprint, key: crypto.randomUUID()};
    submit.disabled = true;
    output.textContent = "Registrando intenção fiscal durável e consultando confirmação municipal...";
    try {
      const reply = await api("/v1/portal/operations/" + operation, {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key},
        body: JSON.stringify(payload),
      });
      output.textContent = reply.official_fiscal_confirmation
        ? "Cancelamento oficialmente confirmado. Consulte o XML arquivado."
        : "Cancelamento não confirmado. Consulte o histórico antes de qualquer nova operação.";
    } catch (error) {
      output.textContent = (error instanceof Error ? error.message : "Resultado incerto")
        + " O evento pode ter sido recebido; não o retransmita sem conciliação.";
    }
  });
}

/** Barueri PMB004 v4.4 municipal events, over the existing authenticated Portal.
 * The operator enters the original durable IDs and legally reviewed reason.
 * The server validates the taxpayer, original authorization, scope and source.
 * @param {HTMLElement} article
 * @param {"cancelBarueriNfse"|"substituteBarueriNfse"} operation
 */
function appendBarueriFiscalEvent(article, operation) {
  const available = bootstrapState?.projection.configured_fiscal_operations;
  if (!bootstrapState?.permissions.includes("document.cancel")
    || (operation === "substituteBarueriNfse"
        && !bootstrapState?.permissions.includes("document.issue"))
    || !Array.isArray(available) || !available.includes(operation)) return;
  const substitute = operation === "substituteBarueriNfse";
  const form = document.createElement("form");
  form.id = substitute ? "barueri-substitution-form" : "barueri-cancellation-form";
  form.className = "panel-form";
  const heading = document.createElement("h3");
  heading.textContent = substitute
    ? "Substituir NFS-e de Barueri — PMB004 v4.4"
    : "Cancelar NFS-e de Barueri — PMB004 v4.4";
  const notice = document.createElement("p");
  notice.textContent = substitute
    ? "A nota original deve estar autorizada. Prepare um RPS substituto revisado antes desta operação. O evento municipal é assíncrono: o recebimento do lote não comprova substituição. Consulte a reconciliação, nunca reenvie um resultado incerto."
    : "A nota original precisa estar autorizada. O cancelamento municipal é assíncrono e exige uma justificativa fiscal revisada. Resultado incerto deve ser consultado, não retransmitido.";

  /** @param {string} title @param {number} max */
  function reference(title, max) {
    const label = document.createElement("label");
    label.textContent = title;
    const input = document.createElement("input");
    input.type = "text"; input.required = true; input.maxLength = max;
    input.autocomplete = "off";
    label.append(input); form.append(label);
    return input;
  }
  const original = reference("ID da NFS-e original autorizada", 128);
  const replacement = substitute
    ? reference("ID do RPS substituto previamente preparado", 128) : null;
  const reasonLabel = document.createElement("label");
  reasonLabel.textContent = substitute
    ? "Código de justificativa da substituição (layout oficial v4.4)"
    : "Código legal de cancelamento";
  const reason = document.createElement("select");
  reason.required = true;
  const codes = substitute
    ? [
        ["", "Selecione o código legal revisado"],
        ["1", "Código 1"], ["2", "Código 2"], ["3", "Código 3"],
        ["4", "Código 4"], ["5", "Código 5"], ["9", "Código 9"],
      ]
    : [
        ["", "Selecione o código legal revisado"],
        ["01", "Motivo 01"], ["02", "Motivo 02"],
      ];
  for (const [code, text] of codes) {
    const item = document.createElement("option");
    item.value = code; item.textContent = text; reason.append(item);
  }
  reasonLabel.append(reason);
  const explanationLabel = document.createElement("label");
  explanationLabel.textContent = "Justificativa fiscal escrita";
  const explanation = document.createElement("textarea");
  explanation.required = true; explanation.maxLength = 180; explanation.rows = 3;
  explanationLabel.append(explanation);
  const approvalLabel = document.createElement("label");
  const approved = document.createElement("input");
  approved.type = "checkbox"; approved.required = true;
  approvalLabel.append(approved, document.createTextNode(
    " Conferi o emitente, competência, documentos, motivo legal e autorizo esta operação fiscal."
  ));
  const submit = document.createElement("button");
  submit.type = "submit"; submit.className = "primary";
  submit.textContent = substitute
    ? "Solicitar substituição PMB004" : "Solicitar cancelamento PMB004";
  const result = document.createElement("p");
  result.setAttribute("role", "status");
  result.setAttribute("aria-live", "polite");
  form.append(heading, notice, reasonLabel, explanationLabel, approvalLabel, submit, result);
  article.append(form);

  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      result.textContent = "Selecione uma unidade fiscal autorizada de homologação.";
      return;
    }
    const payload = substitute
      ? {
          unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
          original_id: original.value.trim(),
          replacement_id: replacement?.value.trim() || "",
          substitution_justification_code: reason.value,
          cancellation_reason: explanation.value.trim(),
          human_approval: approved.checked,
        }
      : {
          unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
          document_id: original.value.trim(), reason_code: reason.value,
          cancellation_reason: explanation.value.trim(),
          human_approval: approved.checked,
        };
    const fingerprint = JSON.stringify(payload);
    if (attempt && attempt.fingerprint !== fingerprint) {
      result.textContent = "Não altere uma solicitação já enviada ou de resultado incerto. Concilie a nota original.";
      return;
    }
    attempt ||= {fingerprint, key: crypto.randomUUID()};
    submit.disabled = true;
    result.textContent = "Registrando o evento fiscal durável e transmitindo uma única remessa...";
    try {
      const reply = await api("/v1/portal/operations/" + operation, {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key},
        body: JSON.stringify(payload),
      });
      result.textContent = reply.official_fiscal_confirmation
        ? "Evento oficialmente confirmado e arquivado."
        : "Remessa registrada, confirmação fiscal ainda pendente. Vá à reconciliação de Barueri. Não envie um segundo evento.";
    } catch (error) {
      result.textContent = (error instanceof Error ? error.message : "Resultado fiscal incerto")
        + " A remessa pode ter sido aceita: não retransmita. Consulte a reconciliação de Barueri.";
    }
    // Never automatically re-enable a destructive event button after
    // a network error, timeout, or asynchronous acceptance.
  });
}

/** Read-only official status/list/download reconciliation for Barueri events.
 * @param {HTMLElement} article
 */
function appendBarueriEventReconciliation(article) {
  const available = bootstrapState?.projection.configured_fiscal_operations;
  if (!bootstrapState?.permissions.includes("reconciliation.execute")
    || !Array.isArray(available)
    || !available.includes("reconcileBarueriNfseCancellation")) return;
  const form = document.createElement("form");
  form.id = "barueri-event-reconciliation-form"; form.className = "panel-form";
  const title = document.createElement("h3");
  title.textContent = "Conciliar cancelamento ou substituição — Barueri";
  const help = document.createElement("p");
  help.textContent = "Consulta somente leitura do evento municipal já transmitido. A nota é alterada apenas quando o arquivo oficial comprovar o resultado, inclusive a nota substituta.";
  const label = document.createElement("label");
  label.textContent = "ID da NFS-e original";
  const original = document.createElement("input");
  original.required = true; original.maxLength = 128; original.autocomplete = "off";
  label.append(original);
  const submit = document.createElement("button");
  submit.type = "submit"; submit.className = "primary";
  submit.textContent = "Consultar retorno oficial de Barueri";
  const status = document.createElement("p");
  status.setAttribute("role", "status"); status.setAttribute("aria-live", "polite");
  form.append(title, help, label, submit, status); article.append(form);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      status.textContent = "Selecione uma unidade fiscal autorizada de homologação.";
      return;
    }
    const payload = {
      unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
      document_id: original.value.trim(),
    };
    // A new key permits another READ-ONLY status refresh when a previous
    // consultation returned pending. It never submits another municipal event.
    const queryKey = crypto.randomUUID();
    submit.disabled = true;
    status.textContent = "Consultando situação, retorno e comprovante fiscal vinculado ao RPS...";
    try {
      const outcome = await api("/v1/portal/operations/reconcileBarueriNfseCancellation", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": queryKey},
        body: JSON.stringify(payload),
      });
      status.textContent = outcome.official_fiscal_confirmation
        ? "Evento fiscal confirmado: " + String(outcome.status)
          + ". Consulte o XML e o histórico dos documentos."
        : "Evento pendente: " + String(outcome.status)
          + ". A Prefeitura ainda não confirmou o resultado.";
    } catch (error) {
      status.textContent = error instanceof Error
        ? error.message : "Consulta oficial indisponível. O estado fiscal foi preservado.";
    } finally { submit.disabled = false; }
  });
}

/** Portal-side review for Cajamar 7.311/2024, never a fake SOAP substitution.
 * @param {HTMLElement} article
 */
function appendCajamarSubstitutionReview(article) {
  const operations = bootstrapState?.projection.configured_fiscal_operations;
  if (!bootstrapState?.permissions.includes("document.issue")
    || !bootstrapState?.permissions.includes("document.cancel")
    || !Array.isArray(operations)
    || !operations.includes("reviewCajamarSubstitution")) return;

  const form = document.createElement("form");
  form.id = "cajamar-substitution-review-form";
  form.className = "panel-form";
  const title = document.createElement("h3");
  title.textContent = "Analisar substituição de NFS-e — Cajamar";
  const help = document.createElement("p");
  help.textContent = "A substituição é realizada no sistema eletrônico da Prefeitura, não pelo SOAP GeisWeb. A competência, o tomador e o valor do serviço não podem mudar; o prazo regular é dia 10 do mês seguinte à competência.";
  const originalLabel = document.createElement("label");
  originalLabel.textContent = "ID da NFS-e original autorizada";
  const original = document.createElement("input");
  original.required = true; original.maxLength = 128; original.autocomplete = "off";
  originalLabel.append(original);
  const replacementLabel = document.createElement("label");
  replacementLabel.textContent = "ID do documento substituto preparado (não transmitido)";
  const replacement = document.createElement("input");
  replacement.required = true; replacement.maxLength = 128; replacement.autocomplete = "off";
  replacementLabel.append(replacement);
  const reviewLabel = document.createElement("label");
  const review = document.createElement("input");
  review.type = "checkbox"; review.required = true;
  reviewLabel.append(review, document.createTextNode(
    " Confirmei a identidade, o vínculo entre os documentos e a análise fiscal humana.",
  ));
  const submit = document.createElement("button");
  submit.type = "submit"; submit.className = "primary";
  submit.textContent = "Validar substituição municipal";
  const result = document.createElement("p");
  result.setAttribute("role", "status"); result.setAttribute("aria-live", "polite");
  const official = document.createElement("a");
  official.className = "ghost";
  official.textContent = "Serviços fiscais oficiais de Cajamar";
  official.href = "https://cajamar.sp.gov.br/fazenda/servicos-online/";
  official.target = "_blank"; official.rel = "noopener noreferrer";
  form.append(title, help, originalLabel, replacementLabel, reviewLabel, submit, result, official);
  article.append(form);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      result.textContent = "Selecione uma unidade fiscal autorizada em homologação.";
      return;
    }
    submit.disabled = true;
    result.textContent = "Conferindo os dois documentos, as restrições e o prazo municipal...";
    try {
      const response = await api("/v1/portal/operations/reviewCajamarSubstitution", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken()},
        body: JSON.stringify({
          unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
          original_id: original.value.trim(), replacement_id: replacement.value.trim(),
          human_approval: review.checked,
        }),
      });
      result.textContent = response.status === "MUNICIPAL_PORTAL_SUBSTITUTION_REQUIRED"
        ? `Pré-análise interna aprovada até ${response.deadline}. Execute no portal oficial e registre a comprovação da prefeitura; nenhuma substituição fiscal foi transmitida.`
        : "Resultado municipal não confirmado. Revise o procedimento.";
    } catch (error) {
      result.textContent = error instanceof Error
        ? error.message : "Pré-análise indisponível; a NFS-e original não foi alterada.";
    } finally { submit.disabled = false; }
  });
}

/** @param {HTMLElement} article */
function appendExtremaSubstitution(article) {
  const operations = bootstrapState?.projection.configured_fiscal_operations;
  if (!bootstrapState?.permissions.includes("document.cancel")
    || !bootstrapState?.permissions.includes("document.issue")
    || !Array.isArray(operations) || !operations.includes("substituteExtremaNfse")) return;
  const form = document.createElement("form");
  form.id = "extrema-substitution-form"; form.className = "panel-form";
  const heading = document.createElement("h3");
  heading.textContent = "Substituir NFS-e de Extrema";
  const help = document.createElement("p");
  help.textContent = "A nota antiga deve estar AUTORIZADA, e o novo RPS já PREPARADO e revisado na mesma unidade. A transação WebISS substitui as duas notas em uma operação SOAP; em caso de resposta incerta, não reenvie.";
  const oldLabel = document.createElement("label");
  oldLabel.textContent = "Documento original autorizado";
  const oldRef = document.createElement("input");
  oldRef.required = true; oldRef.maxLength = 128; oldLabel.append(oldRef);
  const newLabel = document.createElement("label");
  newLabel.textContent = "Documento substituto preparado";
  const newRef = document.createElement("input");
  newRef.required = true; newRef.maxLength = 128; newLabel.append(newRef);
  const reasonLabel = document.createElement("label");
  reasonLabel.textContent = "Código fiscal do cancelamento substitutivo";
  const code = document.createElement("select"); code.required = true;
  for (const [v, label] of [["", "Motivo validado"], ["1", "1"], ["2", "2"], ["3", "3"], ["4", "4"], ["5", "5"]]) {
    const choice = document.createElement("option");
    choice.value = v; choice.textContent = label; code.append(choice);
  }
  reasonLabel.append(code);
  const attestationLabel = document.createElement("label");
  const attestation = document.createElement("input");
  attestation.type = "checkbox"; attestation.required = true;
  attestationLabel.append(attestation, document.createTextNode(
    " Aprovo o cancelamento da nota original e a nova emissão no mesmo ato, após conferir as duas referências, o tomador e a regra tributária.",
  ));
  const button = document.createElement("button");
  button.type = "submit"; button.className = "primary";
  button.textContent = "Solicitar substituição validada";
  const status = document.createElement("p");
  status.setAttribute("aria-live", "polite"); status.setAttribute("role", "status");
  form.append(heading, help, oldLabel, newLabel, reasonLabel, attestationLabel, button, status);
  article.append(form);
  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      status.textContent = "Selecione unidade e homologação antes de substituir."; return;
    }
    const payload = {
      unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
      original_id: oldRef.value.trim(), replacement_id: newRef.value.trim(),
      cancellation_code: code.value, human_approval: attestation.checked,
    };
    const fingerprint = JSON.stringify(payload);
    if (attempt && attempt.fingerprint !== fingerprint) {
      status.textContent = "Há uma solicitação anterior com outros dados. Concilie antes de alterar.";
      return;
    }
    attempt ||= {fingerprint, key: crypto.randomUUID()};
    button.disabled = true;
    status.textContent = "Validando o documento antigo, a nova nota e as permissões fiscais...";
    try {
      const output = await api("/v1/portal/operations/substituteExtremaNfse", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key},
        body: JSON.stringify(payload),
      });
      status.textContent = output.official_fiscal_confirmation
        ? "Substituição confirmada no WebISS: original " + String(output.original_status)
          + " e substituta " + String(output.replacement_status) + "."
        : "Substituição não confirmada. Concilie a resposta oficial antes de alterar notas.";
      attempt = null;
    } catch (error) {
      status.textContent = (error instanceof Error ? error.message : "Substituição pendente")
        + " Não reenvie uma substituição incerta; consulte o WebISS.";
    } finally { button.disabled = false; }
  });
}

/** Camada visual opcional (portal/ui/*.js). Sem ela, o portal funciona como antes.
 * @returns {any} */
function nfui() {
  return /** @type {any} */ (window).NFUI || null;
}

/** Abre o diálogo de operação existente já preenchido a partir de uma linha.
 * Usa as mesmas opções habilitadas por appendFiscalActions; nada é enviado sem o "Executar".
 * @param {string} operation @param {Record<string, unknown>} row */
function openFiscalOperationFor(operation, row) {
  const option = Array.from(operationId.options).find((item) => item.value === operation && !item.disabled);
  if (!option) return false;
  operationId.value = operation;
  operationUnit.value = selectedFiscalUnit;
  // Nenhum identificador de uma operação anterior pode sobrar para a linha escolhida.
  for (const input of [operationDocument, operationAccessKey, operationAuthorizationProtocol, operationCancelJustification,
    operationInutilizationSeries, operationInutilizationFirst, operationInutilizationLast, operationInutilizationJustification]) {
    input.value = "";
  }
  operationError.textContent = "";
  configureOperationForm();
  if (typeof row.document_id === "string" && !operationDocument.disabled) operationDocument.value = row.document_id;
  if (typeof row.access_key === "string" && /^[0-9]{44}$/.test(row.access_key)) operationAccessKey.value = row.access_key;
  operationDialog.showModal();
  return true;
}

/** Funções de rótulo e permissão que a camada visual reutiliza sem duplicar regras. */
function nfuiHelpers() {
  const canAudit = bootstrapState?.permissions.includes("audit.read") === true
    && bootstrapState?.projection.economy_center_available === true;
  return {
    fieldLabel, displayField, productionStateLabel,
    productionState: currentProductionState(),
    productionStateFromApi: typeof (bootstrapState?.projection.production_state ?? bootstrapState?.projection.readiness) === "string",
    productionReleasedUnits: productionReleasedUnits(),
    menuScreenCount: navigationScreenCount,
    bootstrap: bootstrapState,
    unit: selectedFiscalUnit,
    environment: selectedFiscalEnvironment,
    canOperate: (/** @type {string} */ operation) =>
      Array.from(operationId.options).some((item) => item.value === operation && !item.disabled),
    openOperation: openFiscalOperationFor,
    rtcTimeline: canAudit && selectedFiscalUnit
      ? (/** @type {string} */ competence) => {
        const scope = {unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment, competence};
        return economyRequest("rtc-timeline", scope, () => currentView === "tax-reform");
      }
      : undefined,
  };
}

/** Telas da Fase 2 montadas pela camada visual (portal/ui/modules.js). */
const nfuiModuleViews = new Set(["core", "cognitive", "sentinel", "benefits", "recovery", "payroll", "ops"]);

/** Telas novas herdam a visibilidade de telas que o backend já autoriza.
 * @param {string} id @param {Set<string>} allowed */
function nfuiSurfaceGate(id, allowed) {
  /** @type {Record<string, string[]>} */
  const gates = {coverage: ["capabilities"], core: ["capabilities"], cognitive: ["errors", "reconciliation"],
    sentinel: ["fiscal-economy"], benefits: ["fiscal-economy"], recovery: ["fiscal-economy"], payroll: ["units"],
    ops: ["issuances", "inutilizations"]};
  return (gates[id] || []).some((surface) => allowed.has(surface));
}

/** Leituras existentes que os módulos podem usar; nenhuma rota nova.
 * @param {string} viewId @param {number} generation */
function nfuiModuleHelpers(viewId, generation) {
  const readable = ["/runtime/profile", "/v1/portal/cognitive/economy/normative-alerts",
    "/v1/portal/cognitive/economy/state-jurisdictions", "/v1/portal/cognitive/economy/federal-programs",
    "/v1/portal/surfaces/issuances", "/v1/portal/surfaces/inutilizations"];
  return {
    ...nfuiHelpers(),
    isCurrent: () => generation === surfaceGeneration && currentView === viewId,
    navigate: (/** @type {string} */ id) => void renderSurface(id),
    read: (/** @type {string} */ path, /** @type {Record<string,string>} */ params = {}) => {
      if (!readable.includes(path)) return Promise.reject(new Error("Leitura não permitida nesta tela."));
      const query = new URLSearchParams(params).toString();
      return api(query ? `${path}?${query}` : path);
    },
    economy: (/** @type {string} */ path, /** @type {Record<string, unknown>} */ body) => {
      if (path !== "recovery") return Promise.reject(new Error("Consulta não permitida nesta tela."));
      return economyRequest(path, body, () => generation === surfaceGeneration && currentView === viewId);
    },
    legacy: {payroll: (/** @type {HTMLElement} */ host) => appendPayroll(host)},
  };
}

/** Marks each fiscal operation as available only when scope, executor and permission allow it. */
function syncFiscalOperationPermissions() {
  const operations = bootstrapState?.projection.configured_fiscal_operations;
  const configured = Array.isArray(operations) ? operations : [];
  const authorizedScope = authorizedFiscalUnits().some((unit) =>
    unit.unit_id === selectedFiscalUnit && unit.environments.includes(selectedFiscalEnvironment));
  for (const option of operationId.options) {
    const permission = fiscalOperationPermissions[/** @type {keyof typeof fiscalOperationPermissions} */ (option.value)];
    option.disabled = !authorizedScope || !configured.includes(option.value) || !bootstrapState?.permissions.includes(permission);
    option.hidden = option.disabled;
  }
}

/** @param {HTMLElement} article */
function appendFiscalActions(article) {
  const recoveryNotice = document.createElement("p");
  recoveryNotice.textContent = "Se a resposta for interrompida, mantenha esta página aberta e preserve o pedido original. Após recarregar, consulte o estado fiscal antes de iniciar outra solicitação.";
  article.append(recoveryNotice);
  syncFiscalOperationPermissions();
  const allowed = Array.from(operationId.options).filter((option) => !option.disabled);
  if (!allowed.length) {
    const blocked = document.createElement("p");
    blocked.setAttribute("role", "status");
    blocked.textContent = "Operação fiscal indisponível neste escopo: unidade/ambiente, executor ou permissão não autorizados. Nenhuma emissão foi realizada.";
    article.append(blocked);
    return;
  }
  const preferred = currentView === "reconciliation" ? "reconcileFiscalOperation" : "issueFiscalDocument";
  operationId.value = allowed.some((option) => option.value === preferred) ? preferred : allowed[0].value;
  const action = document.createElement("button");
  action.className = "primary"; action.type = "button";
  action.textContent = "Executar operação governada";
  action.addEventListener("click", () => {
    operationUnit.value = selectedFiscalUnit;
    configureOperationForm();
    operationDialog.showModal();
  });
  article.append(action);
}


/** Query the existing authorized archive handler; metadata only, no fiscal provider.
 * @param {HTMLElement} article
 */
function appendArchiveLookup(article) {
  const configured = bootstrapState?.projection.configured_fiscal_operations;
  if (!Array.isArray(configured) || !configured.includes("queryArchiveReference")
      || !bootstrapState?.permissions.includes("document.query")) return;
  const form = document.createElement("form");
  form.id = "archive-lookup-form";
  form.className = "panel-form";
  const label = document.createElement("label");
  label.textContent = "Referência do documento arquivado";
  const reference = document.createElement("input");
  reference.name = "document_reference";
  reference.required = true;
  reference.maxLength = 256;
  reference.autocomplete = "off";
  reference.placeholder = "Referência do documento";
  label.append(reference);
  const help = document.createElement("p");
  help.textContent = "Consulta de metadados internos por unidade e ambiente. Não realiza emissão nem contato com provedor fiscal.";
  const submit = document.createElement("button");
  submit.className = "primary";
  submit.type = "submit";
  submit.textContent = "Consultar arquivo fiscal";
  const statusLine = document.createElement("p");
  statusLine.setAttribute("role", "status");
  const entries = document.createElement("div");
  entries.className = "grid-list";
  form.append(label, help, submit, statusLine, entries);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!selectedFiscalUnit) {
      statusLine.textContent = "Selecione uma unidade autorizada.";
      return;
    }
    submit.disabled = true;
    statusLine.textContent = "Consultando arquivo...";
    entries.replaceChildren();
    try {
      const data = await api("/v1/portal/operations/queryArchiveReference", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken()},
        body: JSON.stringify({
          unit_id: selectedFiscalUnit,
          environment: selectedFiscalEnvironment,
          document_reference: reference.value.trim(),
        }),
      });
      const rows = Array.isArray(data.entries) ? data.entries : [];
      statusLine.textContent = data.found === true
        ? `Referência encontrada: ${rows.length} registro(s) arquivado(s).`
        : "Nenhum registro arquivado para esta referência no escopo selecionado.";
      for (const row of rows) entries.append(fiscalRowElement(row));
    } catch (error) {
      statusLine.textContent = error instanceof Error ? error.message : "Falha ao consultar o arquivo";
    } finally {
      submit.disabled = false;
    }
  });
  article.append(form);
}

function csrfToken() {
  const prefix = "nfcore_csrf=";
  const entry = document.cookie.split(";").map((part) => part.trim()).find((part) => part.startsWith(prefix));
  return entry ? decodeURIComponent(entry.slice(prefix.length)) : "";
}

/** @returns {string|null} */
function resetTokenFromLocation() {
  const fragment = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  const fragmentToken = fragment.get("token");
  if (fragmentToken) return fragmentToken;
  // Temporary compatibility for previously issued links. New activation delivery uses
  // the fragment so raw reset tokens are not sent in the initial HTTP request.
  return new URLSearchParams(window.location.search).get("reset_token");
}

function clearResetTokenFromLocation() {
  const url = new URL(window.location.href);
  url.searchParams.delete("reset_token");
  const fragment = new URLSearchParams(url.hash.replace(/^#/, ""));
  fragment.delete("token");
  const remainingFragment = fragment.toString();
  url.hash = remainingFragment ? `#${remainingFragment}` : "";
  window.history.replaceState({}, "", `${url.pathname}${url.search}${url.hash}`);
}

/** @type {string|null} */
let pendingPasswordResetToken = resetTokenFromLocation();
if (pendingPasswordResetToken) clearResetTokenFromLocation();

/** @param {string} path @param {ApiOptions} [options] @returns {Promise<any>} */
async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: "same-origin",
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  }).catch(() => {
    throw new Error("Conexão interrompida. O resultado não está confirmado; consulte o acompanhamento antes de repetir uma operação.");
  });
  if (response.status === 204) return null;
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = body && typeof body === "object" ? body.detail : null;
    const messages = {
      BLING_PREPARATION_NOT_CONFIGURED: "A política fiscal da integração ainda não foi configurada.",
      BLING_PREPARATION_BLOCKED: "Preparação bloqueada. Confira destinatário, perfis fiscais, regras, pagamentos e certificado; nenhum envio foi iniciado por esta tentativa.",
      ERP_CATALOG_UNAVAILABLE: "Não foi possível validar o catálogo de integrações.",
      INVALID_TOTALIZER_REVIEW: "Dados da conciliação incompletos. Confira competência, vínculo, CPF e os XML colados.",
      TOTALIZER_SCHEMA_INVALID: "O totalizador colado não confere com o XSD oficial S-1.3 ou não é deste empregador.",
      TOTALIZER_INVALID: "O totalizador colado tem valor ilegível. Cole o XML devolvido sem alterações.",
      TOTALIZER_PERIOD_MISMATCH: "O período do totalizador não é a competência selecionada.",
      TOTALIZER_WORKER_MISMATCH: "O CPF do totalizador não é o do trabalhador selecionado.",
      TOTALIZER_WORKER_NOT_IN_MONTH: "O trabalhador selecionado não consta da competência fechada.",
      CEDED_CONTRACT: "O vínculo está cedido o mês inteiro com a remuneração paga pelo cessionário. Retire a linha de pagamento.",
      CESSION_OPEN: "Há uma cessão aberta neste vínculo. Registre o fim da cessão antes deste evento.",
      CESSION_NOT_OPEN: "Não há cessão aberta neste vínculo para encerrar.",
      INVALID_CESSION: "O CNPJ do cessionário é inválido ou pertence ao próprio empregador.",
      BLING_NOT_CONFIGURED: "Integração Bling ainda não configurada para revisão.",
      BLING_REVIEW_CONFLICT: "O pedido mudou ou o documento não está preparado neste escopo. Consulte novamente antes de aprovar.",
      BLING_ORDER_NOT_FOUND: "Pedido ainda não recebido nesta instalação Bling.",
      BLING_SCOPE_FORBIDDEN: "A instalação Bling não pertence à sua organização.",
      SESSION_REQUIRED: "Entre novamente para acessar o escopo autorizado.",
      INVALID_SESSION: "A sessão expirou ou foi revogada. Entre novamente.",
      CSRF_REQUIRED: "A proteção da sessão precisa ser renovada. Entre novamente antes de repetir.",
      CSRF_INVALID: "A proteção da sessão não é válida. Entre novamente.",
      UNIT_NOT_CONFIGURED: "A unidade selecionada não está configurada.",
      UNIT_SELECTION_REQUIRED: "Selecione uma unidade autorizada.",
      ENVIRONMENT_NOT_ENABLED: "O ambiente selecionado não está habilitado para esta unidade.",
      FISCAL_RUNTIME_NOT_READY: "O executor fiscal está indisponível. Nenhuma autorização fiscal foi confirmada.",
      A1_VAULT_UNAVAILABLE: "O cofre de certificados A1 ainda não está configurado neste ambiente.",
      A1_VALIDATION_FAILED: "Certificado A1 inválido, vencido ou incompatível com o CNPJ informado.",
      A1_FILE_OR_PASSWORD_INVALID: "Senha incorreta ou arquivo A1 inválido/corrompido. Confira a senha e o arquivo.",
      A1_EXPIRED: "O certificado A1 está vencido ou ainda não é válido.",
      A1_CNPJ_MISMATCH: "O CNPJ do certificado é diferente do CNPJ informado.",
      CERTIFICATE_UNAVAILABLE: "Certificado A1 não localizado para o CNPJ. Acesse Configuração > Certificados.",
      PORTAL_RUNTIME_NOT_READY: "Esta capacidade ainda não está disponível no servidor. Tente novamente após a configuração governada.",
      RECOVERY_UNAVAILABLE: "Recuperação de créditos indisponível neste ambiente.",
      RECOVERY_SCOPE_FORBIDDEN: "Recuperação reservada ao escopo autorizado de homologação.",
      RECOVERY_EVIDENCE_INVALID: "Evidências fiscais indisponíveis ou inconsistentes. Revise as fontes antes de prosseguir.",
      DOSSIER_UNAVAILABLE: "Dossiê indisponível neste ambiente.",
      DOSSIER_SCOPE_FORBIDDEN: "Dossiê reservado ao contador designado em homologação.",
      DOSSIER_EVIDENCE_INVALID: "Fonte desatualizada ou inválida. Atualize as fontes e consulte novamente.",
      INVALID_DOSSIER_REQUEST: "Selecione um achado vinculado à fonte atual.",
      BROWSER_AUTHORITY_REJECTED: "Organização e permissões são definidas pela sessão. Remova campos de autoridade do pedido.",
      INVALID_PREPARED_DOCUMENT: "Referência inválida ou documento ainda não preparado neste escopo. Confira e corrija o campo.",
      NATIVE_SALE_INVALID_FACTS_OR_CONFIGURATION: "Confira destinatário, valores, pagamentos e configuração fiscal da venda. Nenhum documento foi preparado por esta tentativa.",
      NATIVE_SALE_CONTENT_CONFLICT: "Esta referência ou tentativa já possui dados diferentes, ou a configuração mudou. Consulte o documento antes de continuar.",
      NATIVE_SALE_UNIT_FORBIDDEN: "Você não tem permissão para preparar vendas nesta unidade.",
      MISSING_IDEMPOTENCY_KEY: "O pedido precisa de um identificador de tentativa para ser processado com segurança.",
      INVALID_EXTREMA_PREPARATION: "Dados fiscais de Extrema inconsistentes. Verifique o cadastro, valores, competência e classificação RTC.",
      EXTREMA_FISCAL_REVIEW_REQUIRED: "Preparação reservada ao responsável autorizado pela revisão fiscal. Solicite aprovação administrativa.",
      EXTREMA_PREPARATION_CONFLICT: "Esta referência já possui um RPS com dados diferentes. Preserve o pedido original.",
      NATIVE_NFSE_INVALID_REQUEST: "Formulário de NFS-e incompleto ou com campos em formato inválido. Confira todos os campos obrigatórios e tente de novo.",
      NATIVE_NFSE_REVIEW_REQUIRED: "Só o proprietário ou administrador pode preparar NFS-e, e é preciso marcar a confirmação de revisão fiscal.",
      NATIVE_NFSE_UNIT_FORBIDDEN: "Você não tem permissão para emitir ou configurar documentos nesta unidade.",
      NATIVE_NFSE_PROVIDER_NOT_CONFIGURED: "Nenhum emissor de NFS-e está configurado para o município desta unidade. Configure o provedor antes de preparar.",
      NATIVE_NFSE_CONTENT_CONFLICT: "Esta referência já foi usada com dados diferentes. Use uma nova referência ou consulte o documento existente.",
      NATIVE_NFSE_PREPARATION_STATE_CONFLICT: "O documento desta referência já avançou e não pode ser preparado de novo. Consulte o andamento dele.",
      NATIVE_NFSE_INVALID_FISCAL_FACTS: "Os dados fiscais foram recusados. Confira competência, município (IBGE com 7 dígitos), código de tributação nacional (6 dígitos), valores com 2 casas decimais, ISS, tomador e a política tributária revisada. Nada foi preparado.",
      A1_STATUS_HOMOLOGATION_ONLY: "A verificação do certificado está disponível apenas no ambiente de homologação.",
      A1_STATUS_UNVERIFIABLE: "Não foi possível confirmar a leitura do certificado armazenado. Envie o certificado novamente.",
      CERTIFICATE_TOO_LARGE: "O arquivo do certificado é grande demais. Envie o arquivo .pfx ou .p12 original.",
      INVALID_CERTIFICATE_CONTENT_TYPE: "Envio do certificado em formato inesperado. Recarregue a página e tente de novo.",
      INVALID_A1_UPLOAD: "Dados do envio do certificado inválidos. Confira a unidade, o CNPJ e o ambiente de homologação.",
      CAPABILITY_AUTHORITY_NOT_CONFIGURED: "Esta capacidade ainda não foi habilitada para a sua organização.",
      CAPABILITY_OR_PROFILE_NOT_CONFIGURED: "Capacidade ou perfil fiscal ainda não configurado para esta unidade.",
      FISCAL_ARTIFACT_KIND_INVALID: "Tipo de arquivo fiscal inválido. Escolha XML autorizado, DANFE ou PDF auxiliar.",
      FISCAL_ARTIFACT_REFERENCE_INVALID: "Referência do documento inválida para baixar o arquivo.",
      FISCAL_ARTIFACT_READER_NOT_CONFIGURED: "Baixar arquivos fiscais ainda não está disponível neste ambiente.",
      FISCAL_RECOVERY_NOT_READY: "A recuperação de documentos ainda não está disponível neste ambiente.",
      INVALID_SURFACE_FILTER: "Filtro de pesquisa inválido. Ajuste os filtros e tente de novo.",
      INVALID_UNIT: "Unidade inválida. Selecione uma unidade autorizada.",
      PORTAL_FORBIDDEN: "Você não tem permissão para esta ação nesta unidade.",
      UNKNOWN_PORTAL_OPERATION: "Operação não reconhecida. Recarregue a página.",
      UNKNOWN_PORTAL_SURFACE: "Tela não reconhecida. Recarregue a página.",
      PORTAL_SECRET_BOUNDARY_VIOLATION: "A resposta foi bloqueada por proteção de dados sensíveis. Nenhum segredo foi exibido. Avise o suporte.",
      FISCAL_GOVERNANCE_INVALID: "Confira o cadastro fiscal, a política vigente e os campos obrigatórios.",
      FISCAL_GOVERNANCE_CONFLICT: "A revisão ou o vínculo mudou. Consulte a versão atual antes de continuar.",
      FISCAL_GOVERNANCE_MODULE_DENIED: "O módulo de cadastro fiscal não está habilitado nesta unidade.",
      FISCAL_BINDING_DENIED: "Este vínculo não pertence à unidade fiscal autorizada.",
      ACCOUNTANT_REQUIRED: "A decisão exige contador designado para esta unidade.",
      FISCAL_REGISTRY_MFA_UNAVAILABLE: "O serviço de segurança para revisão fiscal está indisponível.",
      FISCAL_PROFILE_REQUIRED: "Cadastre o perfil fiscal do emitente antes de declarar o regime federal.",
      FISCAL_PROFILE_CONFLICT: "O perfil fiscal mudou desde que a tela foi aberta. Recarregue a página e tente de novo.",
      INVALID_FISCAL_PROFILE: "Dados do perfil fiscal inválidos. Confira os campos e o CRT escolhido.",
      FISCAL_PROFILE_FORBIDDEN: "Só o dono ou um administrador pode alterar o perfil fiscal desta unidade.",
      FISCAL_PROFILE_CNPJ_IMMUTABLE: "O CNPJ identifica o emitente e não muda na edição. Para outro CNPJ, cadastre outra unidade.",
      FISCAL_PROFILE_UNCHANGED: "Nenhum campo do perfil foi alterado.",
      PROVIDER_BINDING_IDENTITY_CONFLICT: "Já existe um vínculo para este documento e operação (ou o identificador pertence a outro vínculo). Edite o vínculo existente.",
      PROVIDER_BINDING_VERSION_CONFLICT: "O vínculo mudou desde a leitura. Recarregue a tela para usar a versão atual.",
      FISCAL_SETTINGS_INVALID: "Unidade ou ambiente inválido para a configuração fiscal.",
      FISCAL_SETTINGS_FORBIDDEN: "Sem permissão para alterar a configuração fiscal desta unidade.",
      FISCAL_SETTINGS_CONFLICT: "A configuração fiscal mudou desde a leitura. Recarregue a tela para usar a versão atual.",
      FISCAL_SETTINGS_VAULT_UNAVAILABLE: "O cofre de configuração fiscal ainda não está ativo neste servidor. Nada foi salvo.",
      FISCAL_SETTINGS_UNREADABLE: "A configuração fiscal salva não pôde ser lida do cofre.",
      FISCAL_SETTINGS_NOT_READY: "A configuração fiscal ainda não está disponível neste servidor.",
      NFSE_DEFAULTS_INVALID: "Padrões de NFS-e inválidos. A alíquota de ISS deve ficar entre 2% e 5% e o cTribNac ter 6 dígitos.",
      NFCE_CSC_INVALID: "CSC inválido. O identificador tem até 6 dígitos e o CSC de 16 a 36 letras ou números.",
      FEDERAL_REGIME_INVALID: "Regime, data de início ou evidência inválidos. O regime precisa combinar com o CRT do perfil e a data deve ser posterior à declaração atual.",
      FEDERAL_REGIME_CONFLICT: "Esta tentativa já foi usada com dados diferentes. Recarregue a página e tente de novo.",
      EGRESS_FORBIDDEN: "Apenas a administração da plataforma pode alterar destinos externos.",
      EGRESS_RUNTIME_NOT_READY: "A gestão de destinos externos ainda não está disponível neste ambiente.",
      INVALID_EGRESS_DECISION: "Pedido de destino externo inválido. Confira o endereço e a validade.",
      MFA_INVALID_CODE: "Código incorreto ou já usado. Confira o horário do celular e digite o código atual do app.",
      MFA_CHALLENGE_INVALID: "O tempo para digitar o código acabou ou houve tentativas demais. Entre de novo com e-mail e senha.",
      MFA_RATE_LIMITED: "Muitas tentativas. Aguarde alguns minutos e tente de novo.",
      MFA_ALREADY_ENROLLED: "O app autenticador já está ativo nesta conta.",
      MFA_ENROLLMENT_REQUIRED: "Sua conta exige o app autenticador. Ative-o para continuar.",
      PAYROLL_UNAVAILABLE: "Cadastro de folha indisponível. Confira a configuração do módulo.",
      ESOCIAL_UNAVAILABLE: "A prévia do eSocial está indisponível. Confira a configuração dos XSD oficiais e do certificado A1. Nenhum envio foi realizado.",
      INVALID_ESOCIAL_REVIEW: "Revise a rubrica, sua vigência e as incidências tributárias antes de gerar a prévia do eSocial.",
      ESOCIAL_EMPLOYER_REVIEW_REQUIRED: "Revise a classificação tributária e os dados do empregador.",
      ESOCIAL_LOTATION_REVIEW_REQUIRED: "Revise a lotação, FPAS e código de terceiros.",
      ESOCIAL_LEAVE_REVIEW_REQUIRED: "Revise o afastamento emitido, motivo, vínculo e evidência de retorno.",
      ESOCIAL_LEAVE_CODE_UNAVAILABLE: "Esse motivo não existe na Tabela 18 do eSocial para a data do afastamento.",
      STALE_REVISION: "Código já utilizado ou versão desatualizada. Recarregue os cadastros.",
      WORKER_IN_USE: "Arquive os vínculos do trabalhador antes de arquivar o cadastro.",
      WORKER_REQUIRED: "Selecione um trabalhador cadastrado. A titularidade do vínculo é fixa.",
      NATURE_OUTSIDE_VALIDITY: "A natureza não cobre toda a vigência informada.",
      UNKNOWN_PROVISIONS_OPERATION: "Escolha a prévia ou o fechamento de provisões.",
      INVALID_PROVISIONS_PAYROLL: "Revise os saldos de abertura, os vínculos e o rateio por centro de custo.",
      PROVISIONS_UNAVAILABLE: "As provisões estão indisponíveis. Tente novamente mais tarde.",
      PROVISION_CCT_STALE: "Reconcilie a folha complementar com a revisão mensal.",
      PROVISION_RECONCILE: "Feche ou revise as provisões anteriores em ordem de competência.",
      UNKNOWN_COLLECTIVE_OPERATION: "Escolha a simulação ou o fechamento da folha complementar.",
      INVALID_COLLECTIVE_PAYROLL: "Revise a vigência, as bases, os vínculos e a prévia do reajuste.",
      COLLECTIVE_UNAVAILABLE: "A folha complementar está indisponível. Tente novamente mais tarde.",
      CCT_MISSING_MONTH: "Feche todas as competências do período antes de simular o reajuste.",
      CCT_CONFLICT: "Confira o instrumento e as competências já fechadas para esse trabalhador.",
      CCT_TERMINATION_REVIEW: "Revise a rescisão antes de aplicar diferenças retroativas.",
      CCT_BONUS_REVIEW: "Inclua a segunda parcela do 13º já fechada no período de revisão.",
      STALE_CONTRACT: "Confira a versão do vínculo usada na folha.",
      INVALID_PAYROLL_RECORD: "Revise os campos, as datas e os componentes da remuneração.",
      INVALID_PAYROLL_EVENT: "Revise os dados do evento, as datas e as bases de cálculo.",
      PAYROLL_EVENT_UNAVAILABLE: "O processamento de eventos da folha está indisponível. Tente novamente mais tarde.",
      UNKNOWN_EVENT_OPERATION: "Escolha a prévia ou a emissão do evento da folha.",
      STEP_UP_REQUIRED: "Esta ação precisa do código atual do app autenticador.",
      INVALID_MFA_PAYLOAD: "Digite o código de 6 dígitos do app.",
    };
    const code = detail && typeof detail === "object" && typeof detail.code === "string" ? detail.code : "";
    if (code === "STEP_UP_REQUIRED" && !options.stepUpRetried) {
      if (await requestStepUp()) {
        if (options.isCurrent && !options.isCurrent()) {
          throw new Error("A seleção mudou. Consulte novamente antes de continuar.");
        }
        return api(path, {...options, stepUpRetried: true});
      }
      if (path.endsWith("/accounting-dossier/candidates")) {
        throw Object.assign(new Error("Confirmação de segurança cancelada."), {status:403, body});
      }
    }
    const translated = messages[/** @type {keyof typeof messages} */ (code)];
    const message = translated || (detail && typeof detail === "object" && typeof detail.message === "string"
      ? detail.message
      : `Falha HTTP ${response.status}`);
    throw Object.assign(new Error(message), { status: response.status, body });
  }
  return body;
}

/** @param {string} [message] */
function showLogin(message = "") {
  loginView.hidden = false;
  appShell.hidden = true;
  loginError.textContent = message;
}

function showApp() {
  loginView.hidden = true;
  appShell.hidden = false;
}

function showPasswordResetRequest() {
  loginForm.hidden = true;
  passwordResetCompleteForm.hidden = true;
  passwordResetRequestForm.hidden = false;
  passwordResetEmail.value = loginEmail.value;
  passwordResetRequestStatus.textContent = "";
}

function showRegularLogin() {
  passwordResetRequestForm.hidden = true;
  passwordResetCompleteForm.hidden = true;
  loginForm.hidden = false;
}

function showPasswordResetCompletion() {
  loginView.hidden = false;
  appShell.hidden = true;
  loginForm.hidden = true;
  passwordResetRequestForm.hidden = true;
  passwordResetCompleteForm.hidden = false;
  passwordResetCompleteStatus.textContent = "";
}

/** @param {unknown} error */
function passwordResetErrorCode(error) {
  const body = error && typeof error === "object" && "body" in error
    ? error.body
    : null;
  const detail = body && typeof body === "object" && "detail" in body
    ? body.detail
    : null;
  return detail && typeof detail === "object" && "code" in detail
    && typeof detail.code === "string"
    ? detail.code
    : "";
}

/** @param {unknown} error */
function passwordResetErrorMessage(error) {
  const code = passwordResetErrorCode(error);
  if (code === "PASSWORD_POLICY_INVALID") {
    return "A senha deve ter entre 12 e 1024 caracteres. Letras, números, espaços e símbolos são permitidos.";
  }
  if (code === "PASSWORD_RESET_NOT_USABLE") {
    return "Este link de recuperação não é mais válido. Solicite um novo link e use somente o e-mail mais recente.";
  }
  return error instanceof Error ? error.message : "Não foi possível alterar a senha.";
}

/** @param {unknown} value @returns {string} */
function text(value) {
  if (value === null || value === undefined) return "—";
  if (Array.isArray(value)) return value.map(text).join(", ");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

/** Local wall-clock time with its UTC offset, e.g. 2026-11-19T22:43:30-03:00.
 * @param {Date} date */
function localIsoWithOffset(date) {
  const pad = (/** @type {number} */ n) => String(Math.trunc(Math.abs(n))).padStart(2, "0");
  const offset = -date.getTimezoneOffset();
  const sign = offset >= 0 ? "+" : "-";
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
    + `T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
    + `${sign}${pad(offset / 60)}:${pad(offset % 60)}`;
}

/** @param {unknown} value */
function tone(value) {
  const normalized = text(value).toUpperCase();
  if (/FAIL|ERROR|REJECT|UNAVAILABLE/.test(normalized)) return "danger";
  if (/NOT_|UNCONFIRMED|EXCLUDED|DISABLED|BLOCKED|PENDING|MISSING|REQUIRED|HOMOLOG/.test(normalized)) return "warning";
  if (/READY|ACTIVE|ATIVA|AUTHORIZED|OK|HEALTHY|CONCLU/.test(normalized)) return "success";
  return "neutral";
}

/** @param {string} key */
function fieldLabel(key) {
  const labels = {
    // Rótulos em português para campos que antes apareciam com o nome técnico.
    adapter_version: "Versão do adaptador", approval_status: "Situação da aprovação", approved_until: "Aprovado até", archived_at: "Arquivado em", attempt_generation: "Geração da tentativa", attempt_status: "Situação da tentativa", auxiliary_pdf_available: "PDF auxiliar disponível", auxiliary_pdf_status: "Situação do PDF auxiliar", available_surfaces: "Telas disponíveis", binding_environment: "Ambiente do vínculo", binding_id: "Identificador do vínculo", calculation_status: "Situação do cálculo", configuration_mode: "Modo de configuração", content_sha256: "Impressão digital do conteúdo (SHA-256)", crt: "CRT (regime tributário)", destination_id: "Identificador do destino", economy_center_available: "Central de economia disponível", economy_recovery_available: "Recuperação tributária disponível", event_protocol_reference: "Protocolo do evento", failure_recorded: "Falha registrada", federal_income_tax_regime: "Regime de tributação federal", federal_regime_status: "Situação do regime federal", fiscal_authorization: "Autorização fiscal", integration_host: "Endereço da integração", issue_codes: "Códigos de divergência", kind: "Tipo", material_resolution: "Leitura do material", media_type: "Tipo de arquivo", municipality_ibge: "Código IBGE do município", municipality_ibge_code: "Código IBGE do município", primary_cnae: "CNAE principal", profile_id: "Identificador do perfil", profile_version: "Versão do perfil", provider_id: "Identificador do provedor", provider_name: "Nome do provedor", provider_request_id: "Identificador do pedido no provedor", reference_kind: "Tipo de referência", rejection_code: "Código de rejeição", request_id: "Identificador do pedido", rps_number: "Número do RPS", rps_series: "Série do RPS", source_id: "Identificador da origem", source_type: "Tipo de origem", state_code: "UF", transmitted: "Transmitido", url: "Endereço",
    organization_onboarded: "Organização cadastrada", legal_name: "Razão social",
    unit_count: "Quantidade de unidades", authorized_units: "Unidades autorizadas",
    capability_readiness_configured: "Autoridade de capacidades configurada",
    legacy_unscoped_lifecycle_visibility: "Registros legados sem escopo",
    unit_scope: "Escopo de unidades", enabled_environments: "Ambientes habilitados",
    fiscal_operation_executor_configured: "Executor fiscal composto",
    fiscal_operations_configured: "Operações fiscais configuradas",
    configured_fiscal_operations: "Operações fiscais disponíveis", onboarding_stage: "Etapa de configuração",
    basic_onboarding_complete: "Configuração básica concluída", customer_configuration_mode: "Modo de configuração",
    customer_configuration_operations: "Comandos de configuração", unit_id: "Unidade", display_name: "Nome", environments: "Ambientes habilitados", environment: "Ambiente",
    record_type: "Tipo de registro", entry_id: "Identificador na fila", operation: "Operação",
    status: "Estado registrado", attempt_count: "Tentativas", created_at: "Criado em",
    available_at: "Próxima tentativa a partir de", fiscal_confirmation: "Confirmação fiscal",
    fiscal_executor: "Executor fiscal", capability_authority: "Autoridade de capacidades",
    support_delivery: "Canal de atendimento", production: "Produção", document_id: "Documento",
    document_reference: "Referência do documento", readiness: "Prontidão", state: "Estado", code: "Código",
    version: "Versão", operational_verification: "Verificação operacional", reference_id: "Referência",
    accounting_dossier_available: "Dossiê contábil disponível", fiscal_registry_units: "Unidades com cadastro fiscal",
    production_state: "Estado da produção", tenant_id: "Identificador da organização", surface: "Área",
    document_kind: "Tipo de documento", capability_version: "Versão da capacidade", actions: "Ações declaradas",
    effective_from: "Vigente a partir de", effective_to: "Vigente até", metric_id: "Indicador de uso",
    used: "Utilizado", limit: "Limite", remaining: "Saldo", period_start: "Início do período", period_end: "Fim do período",
    entitlement_ids: "Direitos de acesso", subscription_id: "Assinatura", plan_id: "Plano",
    edition_id: "Edição", price_id: "Identificador do preço", currency: "Moeda", cadence: "Periodicidade",
    base_amount: "Valor da assinatura", per_document_amount: "Valor por documento", setup_amount: "Taxa de implantação",
    current: "Plano atual", catalog_version: "Versão do catálogo", source: "Fonte",
    account_id: "Identificador da conta", email: "E-mail", role: "Papel",
    unit_ids: "Unidades", enabled: "Habilitado", platform_admin: "Administrador da plataforma",
    updated_at: "Atualizado em", occurred_at: "Ocorrido em", event_id: "Identificador do evento",
    target_type: "Tipo de objeto", target_id: "Identificador do objeto", correlation_id: "Identificador de correlação", action: "Ação",
    mutable: "Alteração permitida", activation: "Forma de ativação", created: "Criado agora", replay: "Repetição idempotente",
  };
  return labels[/** @type {keyof typeof labels} */ (key)] || key.replaceAll("_", " ");
}

/** @type {Record<string,string>} */
const termLabels = {
  // Situações e tipos que antes apareciam com o nome técnico em inglês.
  lifecycle: "Ciclo de vida", archive: "Arquivo", outbox: "Fila de saída", fiscal_event: "Evento fiscal", reconciliation: "Conciliação", rtc_issuer: "Emissor RTC", webhook_delivery: "Entrega de notificação", in_flight: "Em andamento", retry_wait: "Aguardando nova tentativa", succeeded: "Concluído", dead_letter: "Falha definitiva", authorized: "Autorizado", rejected: "Rejeitado", error: "Erro", cancelled: "Cancelado", prepared: "Preparado", queued: "Na fila", completed: "Concluído", authorized_xml: "XML autorizado", danfe: "DANFE", configuration_recorded: "Configuração registrada", not_confirmed: "Não confirmado", not_attempted: "Não tentado", profile_effective: "Perfil em vigor", not_certified: "Não certificado", declaration_not_configured: "Não declarado", fiscal_intent: "Operação fiscal", human_account: "Conta de pessoa", organization: "Organização", unit: "Unidade", secret_reference: "Referência de segredo", fiscal_profile: "Perfil fiscal", pilot: "Piloto", cognitive_advice: "Orientação do cognitivo", webhook_egress: "Envio de notificações", customer_configuration: "Configuração do cliente", certificate: "Certificado", not_inferred_from_outbox: "Não deduzida da fila de saída",
  unavailable: "Indisponível", internal_only: "Somente uso interno", waitlist: "Lista de espera",
  ready_for_checkout_configuration: "Pronto para configurar pagamento", ready_for_commercial_review: "Pronto para revisão comercial",
  commercial_approved: "Aprovado comercialmente", excluded_unconfirmed: "Excluídos (não confirmados)", all: "Todas",
  queryarchivereference: "Consultar referência arquivada", unit_setup_required: "Falta cadastrar a unidade",
  governed_configuration: "Configuração governada", configurecertificates: "Configurar certificados",
  configureproviders: "Configurar provedores", configurewebhooks: "Configurar webhooks",
  configureintegrations: "Configurar integrações", configuresettings: "Configurar ajustes",
  issuefiscaldocument: "Emitir documento", cancelfiscaldocument: "Cancelar documento",
  inutilizefiscalrange: "Inutilizar faixa", reconcilefiscaloperation: "Conciliar", queryfiscaldocument: "Consultar documento",
  versioned: "Versionado", audited: "Auditado", session_authority: "Autoridade da sessão", authenticated_session: "Sessão autenticada", scoped: "Com escopo",
  homologation: "Homologação", production: "Produção", capability: "capacidade",
  owner: "Proprietário", admin: "Administrador", manager: "Gerente", operator: "Operador", viewer: "Leitor",
  auditor: "Auditor", accountant: "Contador", support: "Suporte", billing: "Cobrança", fiscal_operator: "Operador fiscal", platform_admin: "Administrador da plataforma",
  human_approval_required: "Aguardando aprovação humana", blocked_external: "Bloqueado por dependência externa",
  ready: "Pronto", approved: "Aprovado", pending: "Pendente", failed: "Falhou", active: "Ativo", disabled: "Desabilitado",
  registered: "Registrado", registrado: "Registrado", configured: "Configurado", not_configured: "Não configurado",
  enabled: "Habilitado", true: "Sim", false: "Não",
  basic_setup_complete: "Configuração básica concluída", commercial_provisioning_required: "Provisionamento comercial necessário",
  restricted: "Restrito", onboarding: "Configuração inicial", onboarded: "Cadastrada",
  querycapabilities: "Consultar capacidades", cancelnationalnfse: "Cancelar NFS-e nacional",
  reconcilenationalnfsecancellation: "Conciliar cancelamento de NFS-e nacional",
  reviewcajamarsubstitution: "Revisar substituição de NFS-e de Cajamar",
  cancelextremanfse: "Cancelar NFS-e de Extrema", cancelcajamarnfse: "Cancelar NFS-e de Cajamar",
  cancelosasconfse: "Cancelar NFS-e de Osasco", cancelbaruerinfse: "Cancelar NFS-e de Barueri",
  canceljundiainfse: "Cancelar NFS-e de Jundiaí", cancelguarulhosnfse: "Cancelar NFS-e de Guarulhos",
  cancelsantananfse: "Cancelar NFS-e de Santana de Parnaíba",
  substituteosasconfse: "Substituir NFS-e de Osasco", substitutebaruerinfse: "Substituir NFS-e de Barueri",
  substitutejundiainfse: "Substituir NFS-e de Jundiaí", substituteguarulhosnfse: "Substituir NFS-e de Guarulhos",
  substitutesantananfse: "Substituir NFS-e de Santana de Parnaíba", substituteextremanfse: "Substituir NFS-e de Extrema",
  inspectcajamarnfsecancellation: "Consultar cancelamento de NFS-e de Cajamar",
  reconcilesantananfsecancellation: "Conciliar cancelamento de NFS-e de Santana de Parnaíba",
  reconcilesantananfsesubstitution: "Conciliar substituição de NFS-e de Santana de Parnaíba",
  reconcilejundiainfsecancellation: "Conciliar cancelamento de NFS-e de Jundiaí",
  reconcileguarulhosnfsecancellation: "Conciliar cancelamento de NFS-e de Guarulhos",
  reconcilebaruerinfsecancellation: "Conciliar cancelamento de NFS-e de Barueri",
  preparesalessource: "Preparar origem da venda", readgovernedfiscalrecord: "Consultar cadastro fiscal governado",
  proposegovernedfiscalrecord: "Propor cadastro fiscal governado",
  capability_authority_not_configured: "Autoridade de capacidades não configurada",
  capability_or_profile_not_configured: "Capacidade ou perfil fiscal não configurado",
  capability_not_declared: "Capacidade não declarada", contract_only: "Somente contrato",
  declared: "Declarada", not_declared: "Não declarada", blocked: "Bloqueado",
  declaration_inconsistent_with_profile: "Declaração incompatível com o perfil", declaration_invalid: "Declaração inválida",
  declaration_scheduled: "Declaração programada", fiscal_profile_not_configured: "Perfil fiscal não configurado",
  controlled_pilot: "Piloto controlado",
  external_secret_binding: "Vínculo de segredo externo", webhook_destination: "Destino de webhook",
  homologation_ready: "Pronto para homologação", production_approved: "Produção aprovada",
  nfe: "NF-e", nfce: "NFC-e", nfse: "NFS-e", query: "Consulta", authorize: "Autorização",
  cancel: "Cancelamento", inutilize: "Inutilização", reconcile: "Conciliação", issue: "Emissão",
  "cognitive.input_tokens": "Tokens de entrada da IA", "cognitive.output_tokens": "Tokens de saída da IA",
  "cognitive.requests": "Solicitações à IA", documents: "Documentos",
  within_quota: "Dentro da cota", quota_reached: "Cota atingida", unmetered: "Sem limite definido",
  operational_evidence_required: "Evidência operacional necessária", support_configuration: "Configuração de suporte",
  configured_internal: "Configurado internamente", not_authorized_by_portal: "Não autorizado pelo Portal",
  monthly: "Mensal", quarterly: "Trimestral", semiannual: "Semestral", annual: "Anual", one_time: "Pagamento único",
  "nfcore-total-feature-parity": "Paridade integral de funcionalidades",
  canonical_subscription: "Assinatura canônica", published_pricing_catalog: "Catálogo de preços publicado",
  trial: "Período de teste", grace: "Prazo de tolerância", suspended: "Suspensa", canceled: "Cancelada",
  password_recovery: "Recuperação de senha",
};

/** @param {unknown} value @returns {string} */
function shown(value) {
  if (value === true) return "Sim";
  if (value === false) return "Não";
  // An empty list is an explicit state, never a blank cell (#654 P3-03). All callers are display-only.
  if (Array.isArray(value)) return value.length ? value.map(shown).join(", ") : "Nenhum item";
  if (value && typeof value === "object") {
    // Never show raw JSON: a unit shows its name, other objects become "Rótulo: valor".
    const record = /** @type {Record<string, unknown>} */ (value);
    if (typeof record.display_name === "string" && record.display_name) return record.display_name;
    return Object.entries(record).map(([key, item]) => `${fieldLabel(key)}: ${shown(item)}`).join("; ");
  }
  if (typeof value === "string" && value) {
    const found = termLabels[value.toLowerCase()];
    if (found) return found;
  }
  return text(value);
}

/** Commercial display names only; the authoritative plan/price remains in the API. */
const billingPlanLabels = /** @type {Record<string,string>} */ ({
  starter: "Starter", pro: "Pro (Growth)", business: "Business (Scale)", enterprise: "Enterprise (Hub)",
});
// Presentation labels for DEFAULT_COMMERCIAL_CATALOG, not a grant of access.
const entitlementLabels = /** @type {Record<string,string>} */ ({
  "archive.reference": "Consultar referências arquivadas",
  "documents.issue": "Emitir documentos fiscais",
  "documents.query": "Consultar documentos fiscais",
  "webhooks.delivery": "Receber notificações fiscais assinadas",
  reconciliation: "Conciliar operações fiscais",
  "usage.documents": "Acompanhar consumo de documentos",
  "support.premium": "Suporte premium",
});
const temporalFields = new Set(["created_at", "updated_at", "occurred_at", "available_at",
  "period_start", "period_end", "effective_from", "effective_to", "competence_date",
  "expires_at", "issued_at", "starts_at", "ends_at"]);

/** Explicit empty states per field; the generic fallback lives in shown(). */
const emptyListLabels = /** @type {Record<string,string>} */ ({
  fiscal_registry_units: "Nenhuma unidade com cadastro fiscal",
  enabled_environments: "Nenhum ambiente habilitado", environments: "Nenhum ambiente habilitado",
  authorized_units: "Nenhuma unidade autorizada", unit_ids: "Nenhuma unidade",
  configured_fiscal_operations: "Nenhuma operação fiscal disponível",
  customer_configuration_operations: "Nenhum comando de configuração",
});
/** Quantity fields only. Identifiers, codes, versions and canonical amounts stay verbatim. */
const countFields = new Set(["used", "limit", "remaining", "unit_count", "attempt_count"]);
const countFormat = new Intl.NumberFormat("pt-BR", {maximumFractionDigits: 0});

/** Display a civil date without timezone shift, or an ISO instant in browser local time.
 * No alteration of source values, payloads, chronological ordering or audit precision.
 * @param {string} value */
function localizedTemporal(value) {
  const civil = /^\d{4}-\d{2}-\d{2}$/.test(value);
  const instant = /^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)$/.test(value);
  if (!civil && !instant) return "Data ou horário inválido";
  const day = value.slice(0,10);
  const calendar = new Date(day + "T00:00:00Z");
  if (!Number.isFinite(calendar.getTime()) || calendar.toISOString().slice(0,10) !== day) return "Data ou horário inválido";
  if (civil) return day.slice(8,10) + "/" + day.slice(5,7) + "/" + day.slice(0,4);
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "Data ou horário inválido";
  return new Intl.DateTimeFormat("pt-BR", {dateStyle:"short", timeStyle:"medium"}).format(date);
}

/** The server stores the regime start as America/Sao_Paulo midnight; its calendar day is
 * the civil date in the ISO text itself. Never re-project it into the browser time zone.
 * @param {unknown} value */
function civilDateLabel(value) {
  return typeof value === "string" && /^\d{4}-\d{2}-\d{2}/.test(value)
    ? localizedTemporal(value.slice(0, 10)) : "data não informada";
}

/** Tipos de objeto da auditoria (valores técnicos do servidor, mostrados em português). */
const auditTargetTypeLabels = /** @type {Record<string,string>} */ ({
  fiscal_intent: "Operação fiscal", organization: "Organização", unit: "Unidade",
  human_account: "Conta de pessoa", controlled_pilot: "Piloto controlado",
  external_secret_binding: "Vínculo de segredo externo", webhook_destination: "Destino de webhook",
  "secret-reference": "Referência de segredo", secret_reference: "Referência de segredo",
  "fiscal-profile": "Perfil fiscal", fiscal_profile: "Perfil fiscal",
  "cognitive-advice": "Orientação do cognitivo", cognitive_advice: "Orientação do cognitivo",
  erp_installation: "Instalação de ERP", certificates: "Certificados", providers: "Provedores",
  webhooks: "Webhooks", integrations: "Integrações", settings: "Configurações",
});

/** Render only known semantic fields, not arbitrary identifier or free-text strings.
 * @param {string} key @param {unknown} value */
function displayField(key, value) {
  if (key === "target_type" && typeof value === "string" && Object.hasOwn(auditTargetTypeLabels, value)) {
    return auditTargetTypeLabels[value];
  }
  if (Array.isArray(value) && !value.length && Object.hasOwn(emptyListLabels, key)) return emptyListLabels[key];
  if (key === "unit_ids" && value === null) return "Todas as unidades autorizadas";
  if ((key === "limit" || key === "remaining") && value === null) return "Sem limite definido";
  if (countFields.has(key) && typeof value === "number" && Number.isSafeInteger(value)) return countFormat.format(value);
  if (key === "plan_id" && typeof value === "string" && Object.hasOwn(billingPlanLabels, value)) {
    return billingPlanLabels[value];
  }
  if (key === "entitlement_ids" && Array.isArray(value)) {
    return value.map(id => typeof id === "string" && Object.hasOwn(entitlementLabels, id)
      ? entitlementLabels[id] : "Direito de acesso não catalogado (" + text(id) + ")").join(", ");
  }
  if (temporalFields.has(key) && typeof value === "string") return localizedTemporal(value);
  return shown(value);
}

/** @param {Record<string, unknown>} row */
function billingRow(row) {
  return appendRecordDetails(rowElement({item:displayField("plan_id",row.plan_id), context:"Assinatura", status:row.status}), row);
}

/** @param {Record<string, unknown>} row */
function userRow(row) {
  return appendRecordDetails(rowElement({item:row.display_name || row.email || "Usuário",
    context:row.role, status:row.enabled === true ? "enabled" : row.enabled === false ? "disabled" : "Estado não informado"}), row);
}

/** @param {Record<string, unknown>} row */
function rowElement(row) {
  const wrapper = document.createElement("div");
  wrapper.className = "row";
  const entries = Object.entries(row);
  const primary = entries[0] || ["registro", "—"];
  const secondary = entries[1] || ["contexto", ""];
  const state = entries.find(([key]) => /state|status|readiness|health/i.test(key)) || entries[2] || ["status", ""];

  const strong = document.createElement("strong");
  strong.textContent = displayField(primary[0], primary[1]);
  const context = document.createElement("span");
  context.className = "state";
  context.textContent = text(secondary[1]);
  const badge = document.createElement("span");
  badge.className = `badge ${tone(state[1])}`;
  // A yes/no badge is meaningless without its field name (#654 O-01, Ambientes).
  badge.textContent = typeof state[1] === "boolean"
    ? `${fieldLabel(state[0])}: ${displayField(state[0], state[1])}` : displayField(state[0], state[1]);
  context.textContent = displayField(secondary[0], secondary[1]);
  if (context.textContent === badge.textContent) context.textContent = "";
  wrapper.append(strong, context, badge);
  return wrapper;
}

/** Present projection fields by their semantic label, never by positional values.
 * @param {string} key @param {unknown} value */
function projectionFieldRow(key, value) {
  const wrapper = document.createElement("div");
  wrapper.className = "row projection-row";
  const label = document.createElement("strong"); label.textContent = fieldLabel(key);
  const field = document.createElement("span");
  field.className = typeof value === "boolean" || /(^|_)(state|status|readiness)$/.test(key)
    ? `badge ${tone(value)}` : "state projection-value";
  field.textContent = displayField(key, value);
  wrapper.append(label, field);
  return wrapper;
}

/** Format the exact canonical decimal string for display, without recalculation.
 * @param {unknown} value @param {unknown} currency */
function planAmountLabel(value, currency) {
  if (typeof value !== "string" || !/^\d+\.\d{2}$/.test(value)) return shown(value);
  const [whole, fraction] = value.split(".");
  const amount = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ".") + "," + fraction;
  return currency === "BRL" ? "R$ " + amount : `${shown(currency)} ${amount}`;
}

/** One card per canonical price, including monthly and annual options.
 * Presentation only: never group, drop or recalculate subscription options.
 * @param {Record<string, unknown>} row */
function planPriceRow(row) {
  const planNames = /** @type {Record<string,string>} */ ({
    starter: "Starter", pro: "Pro", business: "Business", enterprise: "Enterprise",
  });
  const displayName = row.display_name || planNames[text(row.plan_id)] || row.plan_id;
  const amount = planAmountLabel(row.base_amount, row.currency);
  const card = rowElement({item: displayName, context: amount, status: row.cadence});
  card.classList.add("plan-card");
  card.dataset.planId = text(row.plan_id);
  card.dataset.priceId = text(row.price_id);
  card.dataset.editionId = text(row.edition_id);
  // Keep technical identifiers intact; localize the business-facing projection only.
  const display = {...row,
    plan_id: planNames[text(row.plan_id)] || row.plan_id,
    currency: row.currency === "BRL" ? "Real brasileiro (R$)" : row.currency,
    base_amount: amount,
    per_document_amount: planAmountLabel(row.per_document_amount, row.currency),
    setup_amount: planAmountLabel(row.setup_amount, row.currency),
  };
  return appendRecordDetails(card, display);
}

/** @param {Record<string, unknown>} row */
function fiscalRowElement(row) {
  const primary = row.document_id || row.document_reference || row.source_id || row.entry_id || row.reference_id || row.binding_id || row.destination_id || row.module_id || row.policy_id || row.document_kind || "Registro";
  const state = row.status === "not_declared" ? row.status : row.readiness || row.state || row.status || row.kind || "registrado";
  const display = {registro: primary, escopo: `${text(row.unit_id)} · ${shown(row.environment)} · ${shown(row.record_type || row.code || "capability")}`, state};
  const wrapper = appendRecordDetails(rowElement(display), row);
  // Render artifact actions only when this authorized scope actually contains
  // an immutable PDF or XML entry. An issuance attempt is not an authorized note.
  const kind = String(row.kind || "");
  const reference = String(row.document_reference || "");
  const unit = String(row.unit_id || "");
  const environment = String(row.environment || "");
  if (row.record_type === "archive" && reference && unit
      && ["homologation", "production"].includes(environment)
      && ["authorized_xml", "danfe"].includes(kind)) {
    const artifact = document.createElement("a");
    artifact.className = "ghost";
    artifact.href = `/v1/portal/documents/${encodeURIComponent(reference)}/artifacts/${kind}?${new URLSearchParams({
      unit_id: unit, environment,
    })}`;
    if (kind === "authorized_xml") {
      artifact.textContent = "Baixar XML autorizado";
      artifact.download = "nfcore-documento.xml";
    } else {
      artifact.textContent = "Visualizar DANFE/PDF";
      artifact.target = "_blank";
      artifact.rel = "noopener noreferrer";
    }
    wrapper.append(artifact);
    if (row.auxiliary_pdf_status === "MUNICIPAL_PRINT_HOMOLOGATION_UNAVAILABLE") {
      const notice = document.createElement("p");
      notice.textContent = "O GeisWeb não disponibiliza impressão oficial em homologação. "
        + "O XML autorizado permanece disponível; não é gerado um DANFSe nacional fictício.";
      wrapper.append(notice);
    }
    if (kind === "authorized_xml" && row.auxiliary_pdf_available === true) {
      const danfe = document.createElement("a");
      danfe.className = "ghost";
      danfe.textContent = "Visualizar documento auxiliar (DANFE/DANFCe/DANFSe)";
      danfe.href = `/v1/portal/documents/${encodeURIComponent(reference)}/artifacts/auxiliary_pdf?${new URLSearchParams({
        unit_id: unit, environment,
      })}`;
      danfe.target = "_blank";
      danfe.rel = "noopener noreferrer";
      wrapper.append(danfe);
    }
  }
  return wrapper;
}

/** Show the complete authorized projection instead of dropping commercial fields. */
/** @param {HTMLElement} wrapper @param {Record<string, unknown>} row */
function appendRecordDetails(wrapper, row) {
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Detalhes do registro";
  const values = document.createElement("dl");
  for (const [key, value] of Object.entries(row)) {
    const term = document.createElement("dt"); term.textContent = fieldLabel(key);
    const description = document.createElement("dd"); description.textContent = displayField(key, value);
    values.append(term, description);
  }
  details.append(summary, values); wrapper.append(details);
  return wrapper;
}

/** @param {string} titleText @param {string} [eyebrow] */
function panel(titleText, eyebrow = "FM NFCORE V1.0") {
  const article = document.createElement("article");
  article.className = "panel full";
  const header = document.createElement("div");
  header.className = "panel-header";
  const heading = document.createElement("div");
  const eye = document.createElement("p");
  eye.className = "eyebrow";
  eye.textContent = eyebrow;
  const h2 = document.createElement("h2");
  h2.textContent = titleText;
  heading.append(eye, h2);
  header.append(heading);
  article.append(header);
  return article;
}

function renderOverview() {
  workspace.replaceChildren();
  const projection = bootstrapState?.projection || {};
  const article = panel("Estado operacional", "Controle da plataforma");
  const grid = document.createElement("div");
  grid.className = "grid-list";
  const visible = Object.entries(projection).filter(([key]) => key !== "available_surfaces");
  if (!visible.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "A API não retornou projeções operacionais para este escopo.";
    grid.append(empty);
  } else {
    for (const [key, value] of visible) grid.append(projectionFieldRow(key, value));
  }
  article.append(grid);

  const identity = panel("Autoridade da sessão", "Proteção de acesso");
  const identityGrid = document.createElement("div");
  identityGrid.className = "grid-list";
  identityGrid.append(
    rowElement({ item: bootstrapState?.tenant_id, value: bootstrapState?.role, status: "AUTHENTICATED_SESSION" }),
    rowElement({ item: "Unidades", value: bootstrapState?.unit_ids || "todas autorizadas", status: "SCOPED" }),
    rowElement({ item: "Documentos", value: supportedDocumentLabels, status: "V1" }),
  );
  identity.append(identityGrid);
  workspace.append(article, identity);
  nfui()?.views?.overview(workspace, nfuiHelpers());
}

/** @param {HTMLElement} article */
function appendOnboardingControls(article) {
  const stage = bootstrapState?.projection.onboarding_stage;
  if (stage === "commercial_provisioning_required") {
    const notice = document.createElement("div");
    notice.className = "empty-state";
    notice.textContent = "O provisioning comercial confiável da organização precisa ser concluído antes da configuração da unidade.";
    article.append(notice);
    return;
  }
  // The same canonical onboarding operation also registers additional units.
  // Do not make the customer lose this Web capability after their first unit.
  if (typeof stage !== "string"
    || !["unit_setup_required", "basic_setup_complete"].includes(stage)
    || !bootstrapState?.permissions.includes("configuration.write")
    || bootstrapState?.projection.unit_scope !== "all") return;

  const form = document.createElement("form");
  form.className = "panel-form";
  const unitLabel = document.createElement("label");
  unitLabel.textContent = "Código da unidade";
  const unitInput = document.createElement("input");
  unitInput.name = "unit_id";
  unitInput.required = true;
  unitInput.autocomplete = "off";
  const nameLabel = document.createElement("label");
  nameLabel.textContent = "Nome da unidade";
  const nameInput = document.createElement("input");
  nameInput.name = "display_name";
  nameInput.required = true;
  nameInput.autocomplete = "organization";
  unitLabel.append(unitInput);
  nameLabel.append(nameInput);
  const submit = document.createElement("button");
  submit.className = "primary";
  submit.type = "submit";
  submit.textContent = stage === "basic_setup_complete"
    ? "Adicionar unidade em homologação" : "Cadastrar unidade em homologação";
  const statusLine = document.createElement("p");
  statusLine.className = "form-error";
  statusLine.setAttribute("role", "status");
  form.append(unitLabel, nameLabel, submit, statusLine);
  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const payload = {unit_id: unitInput.value.trim(), display_name: nameInput.value.trim()};
    const fingerprint = JSON.stringify(payload);
    // A network interruption must not mint a new request key on retry.
    if (!attempt || attempt.fingerprint !== fingerprint) {
      attempt = {fingerprint, key: crypto.randomUUID()};
    }
    statusLine.textContent = "";
    submit.disabled = true;
    try {
      await api("/v1/portal/operations/onboardUnit", {
        method: "POST",
        headers: {
          "X-CSRF-Token": csrfToken(),
          "Idempotency-Key": attempt.key,
        },
        body: fingerprint,
      });
      attempt = null;
      await bootstrap();
      // Show the newly registered unit on the existing authorized Units surface.
      await renderSurface("units");
    } catch (error) {
      statusLine.textContent = error instanceof Error ? error.message : "Não foi possível cadastrar a unidade";
    } finally {
      submit.disabled = false;
    }
  });
  article.append(form);
}

async function renderPricingAdmin() {
  workspace.replaceChildren();
  const article = panel("Catálogo comercial", "Administração da plataforma");
  const statusLine = document.createElement("p");
  statusLine.className = "form-error";
  statusLine.setAttribute("role", "status");
  article.append(statusLine);
  workspace.append(article);

  if (!bootstrapState?.platform_admin) {
    statusLine.textContent = "A administração do catálogo exige autoridade explícita de plataforma.";
    return;
  }

  try {
    const response = await api("/v1/admin/pricing");
    const current = response.current && typeof response.current === "object" ? response.current : null;
    const history = Array.isArray(response.history) ? response.history : [];

    const summary = document.createElement("div");
    summary.className = "grid-list";
    summary.append(
      rowElement({
        item: "Estado",
        value: current ? "Catálogo publicado" : "Sem preço comercial publicado",
        status: current ? "PUBLISHED" : "UNPRICED",
      }),
      rowElement({
        item: "Versão ativa",
        value: current && typeof current.version === "number" ? current.version : "—",
        status: "VERSIONED",
      }),
      rowElement({
        item: "Histórico",
        value: history.length,
        status: "AUDITED",
      }),
    );

    const form = document.createElement("form");
    form.className = "panel-form";
    const label = document.createElement("label");
    label.textContent = "Próxima configuração JSON";
    const editor = document.createElement("textarea");
    editor.rows = 18;
    editor.spellcheck = false;
    const draft = current
      ? { ...current, version: Number(current.version) + 1 }
      : { configuration_id: "nfcore-commercial", version: 1, prices: [], plans: [] };
    editor.value = JSON.stringify(draft, null, 2);
    label.append(editor);

    const publish = document.createElement("button");
    publish.className = "primary";
    publish.type = "submit";
    publish.textContent = "Publicar nova versão";
    const warning = document.createElement("p");
    warning.className = "empty-state";
    warning.textContent = "Preços são configuração operacional. Nenhum valor deve ser inventado ou copiado para o código-fonte.";

    form.append(label, warning, publish);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      publish.disabled = true;
      statusLine.textContent = "";
      try {
        const configuration = JSON.parse(editor.value);
        const expectedVersion = current && typeof current.version === "number" ? current.version : null;
        await api("/v1/admin/pricing", {
          method: "POST",
          headers: { "X-CSRF-Token": csrfToken() },
          body: JSON.stringify({
            configuration,
            expected_version: expectedVersion,
          }),
        });
        await renderPricingAdmin();
      } catch (error) {
        statusLine.textContent = error instanceof Error ? error.message : "Não foi possível publicar o catálogo";
      } finally {
        publish.disabled = false;
      }
    });

    article.replaceChildren(summary, form, statusLine);
    // This is an operator action on the same platform-admin Web surface.
    // The API, not this browser, decides whether a staging binding may exist.
    const profile = await api("/runtime/profile");
    if (profile.environment === "staging") {
      const setup = document.createElement("section");
      const explanation = document.createElement("p");
      explanation.textContent = "Ambiente de testes (staging): registrar a referência já aprovada do segredo de trial no cofre canônico. A ação exige administração da plataforma, não cria preços nem ativa pagamentos.";
      const bind = document.createElement("button");
      bind.type = "button";
      bind.className = "secondary";
      bind.textContent = "Registrar assinatura comercial do ambiente de testes";
      const result = document.createElement("p");
      result.setAttribute("role", "status");
      bind.addEventListener("click", async () => {
        bind.disabled = true;
        result.textContent = "Registrando referência autorizada...";
        try {
          const response = await api("/internal/staging/commercial-trial-binding", {
            method: "POST", headers: {"X-CSRF-Token": csrfToken()},
          });
          result.textContent = response.status === "bound"
            ? "Vínculo comercial registrado. O segredo continua protegido no Google Secret Manager."
            : "Não foi possível confirmar o vínculo.";
        } catch (error) {
          result.textContent = error instanceof Error ? error.message : "Vínculo negado pela autoridade da plataforma.";
        } finally {
          bind.disabled = false;
        }
      });
      setup.append(explanation, bind, result);
      article.append(setup);
    }
  } catch (error) {
    statusLine.textContent = error instanceof Error ? error.message : "Falha ao carregar catálogo comercial";
  }
}

async function renderCommercialRelease() {
  workspace.replaceChildren();
  const article = panel("Liberação comercial", "Administração da plataforma");
  const statusLine = document.createElement("p");
  statusLine.className = "form-error";
  statusLine.setAttribute("role", "status");
  article.append(statusLine);
  workspace.append(article);

  if (!bootstrapState?.platform_admin) {
    statusLine.textContent = "A decisão de liberação comercial exige autoridade explícita de plataforma.";
    return;
  }

  try {
    const response = await api("/v1/admin/commercial-release");
    const current = response.current && typeof response.current === "object" ? response.current : null;
    const history = Array.isArray(response.history) ? response.history : [];

    const summary = document.createElement("div");
    summary.className = "grid-list";
    summary.append(
      rowElement({
        item: "Estado comercial",
        value: current?.status || "unavailable",
        status: current?.status || "UNAVAILABLE",
      }),
      rowElement({
        item: "Versão",
        value: typeof current?.version === "number" ? current.version : "—",
        status: "VERSIONED",
      }),
      rowElement({
        item: "Histórico",
        value: history.length,
        status: "AUDITED",
      }),
    );

    const form = document.createElement("form");
    form.className = "panel-form";

    const statusLabel = document.createElement("label");
    statusLabel.textContent = "Próximo estado";
    const statusSelect = document.createElement("select");
    for (const value of [
      "unavailable",
      "internal_only",
      "waitlist",
      "ready_for_checkout_configuration",
      "ready_for_commercial_review",
      "commercial_approved",
    ]) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = shown(value);
      if ((current?.status || "unavailable") === value) option.selected = true;
      statusSelect.append(option);
    }
    statusLabel.append(statusSelect);

    const messageLabel = document.createElement("label");
    messageLabel.textContent = "Mensagem pública";
    const messageInput = document.createElement("textarea");
    messageInput.rows = 3;
    messageInput.value = typeof current?.public_message === "string" ? current.public_message : "";
    messageLabel.append(messageInput);

    const decisionLabel = document.createElement("label");
    decisionLabel.textContent = "Referência da decisão humana";
    const decisionInput = document.createElement("input");
    decisionInput.type = "text";
    decisionInput.value = typeof current?.human_decision_reference === "string"
      ? current.human_decision_reference
      : "";
    decisionInput.placeholder = "Obrigatória para commercial_approved";
    decisionLabel.append(decisionInput);

    const warning = document.createElement("p");
    warning.className = "empty-state";
    warning.textContent = "A aprovação comercial nunca é inferida por preços, CI, Cakto ou prontidão fiscal. Pagamento e produção fiscal permanecem autoridades separadas.";

    const publish = document.createElement("button");
    publish.className = "primary";
    publish.type = "submit";
    publish.textContent = "Registrar nova decisão";

    form.append(statusLabel, messageLabel, decisionLabel, warning, publish);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      publish.disabled = true;
      statusLine.textContent = "";
      try {
        const expectedVersion = typeof current?.version === "number" ? current.version : null;
        const decision = {
          version: expectedVersion === null ? 1 : expectedVersion + 1,
          status: statusSelect.value,
          public_message: messageInput.value.trim() || null,
          human_decision_reference: decisionInput.value.trim() || null,
        };
        await api("/v1/admin/commercial-release", {
          method: "POST",
          headers: { "X-CSRF-Token": csrfToken() },
          body: JSON.stringify({
            decision,
            expected_version: expectedVersion,
          }),
        });
        await renderCommercialRelease();
      } catch (error) {
        statusLine.textContent = error instanceof Error ? error.message : "Não foi possível registrar a decisão comercial";
      } finally {
        publish.disabled = false;
      }
    });

    article.replaceChildren(summary, form, statusLine);
  } catch (error) {
    statusLine.textContent = error instanceof Error ? error.message : "Falha ao carregar a decisão comercial";
  }
}

async function renderCheckoutAdmin() {
  workspace.replaceChildren();
  const article = panel("Canais de Venda / Checkout", "Administração da plataforma");
  const statusLine = document.createElement("p");
  statusLine.className = "form-error";
  statusLine.setAttribute("role", "status");
  article.append(statusLine);
  workspace.append(article);

  if (!bootstrapState?.platform_admin) {
    statusLine.textContent = "A configuração de canais de venda exige autoridade explícita de plataforma.";
    return;
  }

  try {
    const response = await api("/v1/admin/checkout/cakto");
    const bindings = Array.isArray(response.bindings) ? response.bindings : [];
    const summary = document.createElement("div");
    summary.className = "grid-list";

    if (!bindings.length) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "Nenhum adaptador de pagamento configurado. A compra permanece bloqueada por segurança.";
      summary.append(empty);
    } else {
      for (const binding of bindings) {
        summary.append(
          rowElement({
            plano: binding.plan_id,
            oferta: binding.external_offer_id,
            status: binding.enabled ? "ENABLED" : "DISABLED",
          }),
        );
      }
    }

    const form = document.createElement("form");
    form.className = "panel-form";

    const productLabel = document.createElement("label");
    productLabel.textContent = "Cakto product ID";
    const productInput = document.createElement("input");
    productInput.required = true;
    productInput.autocomplete = "off";
    productLabel.append(productInput);

    const offerLabel = document.createElement("label");
    offerLabel.textContent = "Cakto offer ID";
    const offerInput = document.createElement("input");
    offerInput.required = true;
    offerInput.autocomplete = "off";
    offerLabel.append(offerInput);

    const planLabel = document.createElement("label");
    planLabel.textContent = "NFCore plan_id";
    const planInput = document.createElement("input");
    planInput.required = true;
    planInput.autocomplete = "off";
    planLabel.append(planInput);

    const entitlementLabel = document.createElement("label");
    entitlementLabel.textContent = "Direitos de acesso (separados por vírgula)";
    const entitlementInput = document.createElement("input");
    entitlementInput.required = true;
    entitlementInput.autocomplete = "off";
    entitlementLabel.append(entitlementInput);

    const enabledLabel = document.createElement("label");
    const enabledInput = document.createElement("input");
    enabledInput.type = "checkbox";
    enabledInput.checked = true;
    enabledLabel.append(enabledInput, document.createTextNode(" Vínculo habilitado"));

    const warning = document.createElement("p");
    warning.className = "empty-state";
    warning.textContent = "Adaptador ativo: Cakto. O preço deve referenciar esta oferta como cakto://PRODUCT_ID/OFFER_ID. IDs não são credenciais. Client secret, token e webhook secret nunca pertencem a este formulário.";

    const submit = document.createElement("button");
    submit.className = "primary";
    submit.type = "submit";
    submit.textContent = "Salvar vínculo";

    form.append(
      productLabel,
      offerLabel,
      planLabel,
      entitlementLabel,
      enabledLabel,
      warning,
      submit,
    );

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      submit.disabled = true;
      statusLine.textContent = "";
      try {
        const entitlementIds = entitlementInput.value
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean);
        await api("/v1/admin/checkout/cakto", {
          method: "POST",
          headers: { "X-CSRF-Token": csrfToken() },
          body: JSON.stringify({
            external_product_id: productInput.value.trim(),
            external_offer_id: offerInput.value.trim(),
            plan_id: planInput.value.trim(),
            entitlement_ids: entitlementIds,
            enabled: enabledInput.checked,
          }),
        });
        await renderCheckoutAdmin();
      } catch (error) {
        statusLine.textContent = error instanceof Error ? error.message : "Não foi possível salvar o vínculo Cakto";
      } finally {
        submit.disabled = false;
      }
    });

    article.replaceChildren(summary, form, statusLine);
  } catch (error) {
    statusLine.textContent = error instanceof Error ? error.message : "Falha ao carregar o canal de venda configurado";
  }
}

/** @param {string} viewId */
/** @type {Record<string, {operation:string, permission:string, fields:[string,string,string][]}>} */
const customerForms = {
  certificates: {operation: "configureCertificates", permission: "certificate.manage", fields: [["reference_id", "Referência governada (sem material secreto)", "text"], ["kind", "Tipo de referência", "choice:certificate=Certificado digital A1|csc=CSC da NFC-e|credentials=Credenciais do provedor"], ["provider_id", "Provedor (opcional para certificado)", "optional"]]},
  providers: {operation: "configureProviders", permission: "integration.manage", fields: [["binding_id", "ID do vínculo", "text"], ["document_kind", "Documento", "choice:nfe=NF-e (55)|nfce=NFC-e (65)|nfse=NFS-e"], ["state_code", "UF", "text"], ["municipality_ibge_code", "Município IBGE (NFS-e)", "optional"], ["operation", "Operação", "choice:authorize=Autorização|query=Consulta|cancel=Cancelamento|inutilize=Inutilização|status=Situação do serviço"], ["provider_id", "Provedor", "text"], ["enabled", "Vínculo habilitado", "checkbox"]]},
  webhooks: {operation: "configureWebhooks", permission: "integration.manage", fields: [["destination_id", "ID do destino", "text"], ["url", "HTTPS público com path explícito, sem query ou credenciais", "url"], ["enabled", "Solicitar entrega após aprovação da plataforma", "checkbox"]]},
  integrations: {operation: "configureIntegrations", permission: "integration.manage", fields: [["module_id", "ID do módulo", "text"], ["enabled", "Módulo habilitado", "checkbox"]]},
  settings: {operation: "configureSettings", permission: "configuration.write", fields: [["policy_id", "ID da política", "text"], ["provider_id", "Provedor", "text"], ["connect_timeout_seconds", "Tempo limite de conexão (segundos)", "number"], ["read_timeout_seconds", "Tempo limite de leitura (segundos)", "number"], ["max_attempts", "Máximo de tentativas", "number"], ["base_delay_seconds", "Espera inicial (segundos)", "number"], ["max_delay_seconds", "Espera máxima (segundos)", "number"], ["jitter_ratio", "Variação aleatória da espera entre tentativas (0 a 1)", "number"], ["circuit_failure_threshold", "Falhas para abrir circuito", "number"], ["circuit_recovery_seconds", "Recuperação do circuito (segundos)", "number"], ["circuit_success_threshold", "Sucessos para fechar circuito", "number"]]},
};

/** @param {HTMLFormElement} form @param {string} key @param {string} label @param {string} kind @returns {HTMLInputElement} */
function configurationInput(form, key, label, kind) {
  const wrapper = document.createElement("label"); wrapper.textContent = label;
  if (kind.startsWith("choice:")) {
    // Fixed technical values shown with Portuguese labels; the payload keeps the canonical value.
    const select = document.createElement("select"); select.name = key;
    select.id = `configuration-${key}`; select.required = true;
    const placeholder = document.createElement("option");
    placeholder.value = ""; placeholder.textContent = "Selecione"; placeholder.disabled = true; placeholder.selected = true;
    select.append(placeholder);
    for (const pair of kind.slice("choice:".length).split("|")) {
      const [value, text] = pair.split("=");
      const option = document.createElement("option"); option.value = value; option.textContent = text;
      select.append(option);
    }
    wrapper.append(select); form.append(wrapper);
    return /** @type {HTMLInputElement} */ (/** @type {unknown} */ (select));
  }
  const input = document.createElement("input"); input.name = key;
  input.id = `configuration-${key}`; input.type = kind === "optional" ? "text" : kind;
  input.required = kind !== "optional" && kind !== "checkbox";
  if (kind === "number") input.step = "any";
  input.autocomplete = "off"; wrapper.append(input); form.append(wrapper);
  return input;
}

/** Upload encrypted A1 through the canonical session/CSRF portal API.
 * @param {HTMLElement} article
 * @param {{issuerCnpj?:string, onStored?:(evidence:Record<string, unknown>, cnpj:string)=>void}} [options]
 */
function appendA1UploadForm(article, options = {}) {
  if (!bootstrapState?.permissions.includes("certificate.manage")) return;
  const form = document.createElement("form");
  form.id = "a1-upload-form";
  form.className = "panel-form";
  const heading = document.createElement("h3");
  heading.textContent = "Cadastrar certificado A1 (.pfx) — homologação";
  const hint = document.createElement("p");
  hint.textContent = "O arquivo e a senha são enviados somente via HTTPS para o cofre criptografado. O certificado deve pertencer ao CNPJ informado. Nenhuma emissão é realizada durante o cadastro.";
  form.append(heading, hint);
  const cnpj = configurationInput(form, "issuer_cnpj", "CNPJ do emitente (14 dígitos)", "text");
  cnpj.pattern = "[0-9]{14}";
  cnpj.maxLength = 14;
  if (options.issuerCnpj && /^[0-9]{14}$/.test(options.issuerCnpj)) {
    // Herdado do perfil fiscal cadastrado na etapa anterior: o cliente não redigita o CNPJ.
    cnpj.value = options.issuerCnpj; cnpj.readOnly = true;
    const inherited = document.createElement("p");
    inherited.className = "form-hint"; inherited.id = "a1-cnpj-inherited";
    inherited.textContent = "CNPJ herdado do perfil fiscal cadastrado na etapa anterior.";
    cnpj.parentElement?.after(inherited);
  }
  const file = configurationInput(form, "pfx", "Arquivo A1 (.pfx ou .p12)", "file");
  file.accept = ".pfx,.p12,application/x-pkcs12";
  const password = configurationInput(form, "pfx_password", "Senha do certificado A1", "password");
  password.autocomplete = "new-password";
  const submit = document.createElement("button");
  submit.type = "submit";
  submit.className = "primary";
  submit.textContent = "Armazenar A1 com segurança";
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  const check = document.createElement("button");
  check.type = "button";
  check.className = "secondary";
  check.textContent = "Verificar A1 armazenado";
  const statusUrl = () => (
    "/v1/portal/certificates/a1/status"
    + "?unit_id=" + encodeURIComponent(selectedFiscalUnit)
    + "&environment=homologation"
    + "&issuer_cnpj=" + encodeURIComponent(cnpj.value)
  );
  check.addEventListener("click", async () => {
    if (!cnpj.checkValidity()) {
      status.textContent = "Informe o CNPJ do emitente com 14 dígitos para consultar o cofre.";
      return;
    }
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      status.textContent = "Selecione a unidade e Homologação para consultar o cofre A1.";
      return;
    }
    check.disabled = true;
    status.textContent = "Consultando o A1 no cofre da unidade...";
    try {
      const evidence = await api(statusUrl());
      if (evidence.status === "stored") {
        status.textContent = "A1 recuperável no cofre desta unidade. Validade: "
          + evidence.expires_at + ". SHA-256: " + evidence.fingerprint_sha256
          + ". Persistência após reinício e backup ainda exigem comprovação.";
        nfui()?.views?.a1Validity(status, evidence.expires_at);
        options.onStored?.(evidence, cnpj.value);
      } else if (evidence.status === "absent") {
        status.textContent = "Não há A1 cadastrado neste escopo de empresa/unidade e ambiente."
          + " Confira o escopo antes de qualquer novo envio.";
      } else {
        status.textContent = "O cofre não apresentou uma confirmação verificável.";
      }
    } catch {
      status.textContent = "Não foi possível confirmar o A1 no cofre."
        + " Não reenvie o certificado antes de investigar o erro.";
    } finally {
      check.disabled = false;
    }
  });
  form.append(submit, check, status);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (!selectedFiscalUnit || selectedFiscalEnvironment !== "homologation") {
      status.textContent = "Selecione uma unidade e o ambiente de homologação.";
      return;
    }
    const chosen = file.files?.[0];
    if (!chosen || chosen.size === 0 || chosen.size > 2 * 1024 * 1024 ||
        !/\.(pfx|p12)$/i.test(chosen.name)) {
      status.textContent = "Selecione um arquivo A1 .pfx ou .p12 de até 2 MB.";
      return;
    }
    submit.disabled = true;
    status.textContent = "Validando e gravando o certificado A1...";
    try {
      const bytes = new Uint8Array(await chosen.arrayBuffer());
      let binary = "";
      for (let index = 0; index < bytes.length; index += 8192) {
        binary += String.fromCharCode(...bytes.subarray(index, index + 8192));
      }
      const result = await api("/v1/portal/certificates/a1", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken()},
        body: JSON.stringify({
          unit_id: selectedFiscalUnit,
          environment: "homologation",
          issuer_cnpj: cnpj.value,
          pfx_base64: btoa(binary),
          password: password.value,
        }),
      });
      // HTTP 200 is only the write acknowledgement. Confirm separate
      // scope-bound decryption/readback before claiming the A1 is usable.
      let readback = null;
      try {
        readback = await api(statusUrl());
      } catch {
        // The write may have succeeded; never encourage a blind second POST.
      }
      if (result.status === "stored" && readback?.status === "stored"
          && readback.fingerprint_sha256 === result.fingerprint_sha256) {
        status.textContent = "A1 gravado e recuperado nesta unidade. Validade: "
          + readback.expires_at + ". SHA-256: " + readback.fingerprint_sha256
          + ". Persistência após reinício e backup ainda não comprovados.";
        nfui()?.views?.a1Validity(status, readback.expires_at);
        options.onStored?.(readback, cnpj.value);
      } else {
        status.textContent = "O envio foi aceito, mas a leitura posterior do A1 não foi comprovada."
          + " Não repita o envio até verificar o cofre.";
      }
      file.value = "";
      password.value = "";
    } catch (error) {
      status.textContent = error instanceof Error ? error.message : "Falha ao cadastrar A1";
    } finally {
      submit.disabled = false;
    }
  });
  article.append(form);
}

/** @param {HTMLElement} article @param {string} viewId @param {Record<string, unknown>[]} rows */
function appendCustomerConfiguration(article, viewId, rows) {
  const spec = customerForms[viewId];
  const configured = bootstrapState?.projection.customer_configuration_operations;
  if (!spec || !bootstrapState?.permissions.includes(spec.permission) || !Array.isArray(configured)
      || !configured.includes(spec.operation) || !selectedFiscalUnit) return;
  const form = document.createElement("form"); form.id = "customer-configuration-form";
  const intro = document.createElement("p");
  const contextHelp = /** @type {Record<string,string>} */ ({
    certificates: "Cadastre somente a referência governada do certificado ou credencial.",
    providers: "O vínculo do provedor permanece sujeito à configuração e aos controles fiscais vigentes.",
    webhooks: "Webhook alterado aguarda nova aprovação da plataforma.",
    integrations: "O módulo de integração permanece sujeito à configuração e às permissões vigentes.",
    settings: "A política de configuração permanece sujeita aos controles vigentes.",
  });
  intro.textContent = "Alteração governada neste escopo. Informe a versão atual (0 para cadastro novo). Cadastro não comprova material secreto resolvido, entrega ou homologação. " + (contextHelp[viewId] || "");
  form.append(intro);
  const revision = configurationInput(form, "expected_version", "Versão atual", "number");
  revision.min = "0"; revision.step = "1"; revision.value = "0";
  /** @type {Map<string,HTMLInputElement>} */
  const inputs = new Map(spec.fields.map(([key, label, kind]) => [key, configurationInput(form, key, label, kind)]));
  const existing = document.createElement("select"); existing.id = "configuration-existing";
  const empty = document.createElement("option"); empty.textContent = "Novo cadastro"; empty.value = ""; existing.append(empty);
  rows.filter((row) => viewId === "certificates" || row.record_type === viewId).forEach((row, index) => {
    const option = document.createElement("option"); option.value = String(index);
    option.textContent = `${row.target_key || row.destination_id || row.binding_id || row.module_id || row.reference_kind || row.provider_id} · versão ${row.version || 0}`;
    existing.append(option);
  });
  const selectionLabel = document.createElement("label"); selectionLabel.textContent = "Editar cadastro existente";
  selectionLabel.append(existing); form.prepend(selectionLabel);
  // Provedores: a versão vem sempre do servidor (0 para vínculo novo) e o identificador de um vínculo
  // existente não muda; o servidor recusa versão desatualizada ou um segundo vínculo para a mesma célula.
  const versionFromServer = viewId === "providers";
  if (versionFromServer) {
    revision.readOnly = true;
    const hint = document.createElement("p"); hint.className = "form-hint"; hint.id = "provider-version-hint";
    hint.textContent = "Para alterar um vínculo, escolha-o em \"Editar cadastro existente\": a versão lida agora vai junto e o identificador fica fixo.";
    form.append(hint);
  }
  existing.addEventListener("change", () => {
    const row = existing.value === "" ? null : rows.filter((item) => viewId === "certificates" || item.record_type === viewId)[Number(existing.value)];
    revision.value = String(row?.version || 0);
    for (const [key, input] of inputs) {
      const value = row?.[key === "kind" ? "reference_kind" : key];
      if (input.type === "checkbox") input.checked = value === true;
      else input.value = value == null ? "" : String(value);
    }
    const bindingInput = inputs.get("binding_id");
    if (versionFromServer && bindingInput) bindingInput.readOnly = row !== null;
  });
  const submit = document.createElement("button"); submit.type = "submit"; submit.className = "primary";
  submit.textContent = viewId === "webhooks" ? "Solicitar destino" : "Salvar configuração";
  const result = document.createElement("p"); result.setAttribute("role", "status");
  form.append(submit, result);
  /** @type {{fingerprint:string,key:string,intent_id?:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async (event) => {
    event.preventDefault(); if (!form.reportValidity()) return;
    /** @type {Record<string,unknown>} */
    const values = {};
    for (const [key, input] of inputs) {
      if (input.type === "checkbox") values[key] = input.checked;
      else if (input.type === "number") values[key] = Number(input.value);
      else if (input.value || spec.fields.find(([field]) => field === key)?.[2] !== "optional") values[key] = input.value;
    }
    const payload = {unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment, expected_version: Number(revision.value), values};
    const fingerprint = JSON.stringify(payload);
    if (!attempt || attempt.fingerprint !== fingerprint) attempt = {fingerprint, key: crypto.randomUUID()};
    submit.disabled = true; result.textContent = "Registrando configuração…";
    try {
      const saved = await api(`/v1/portal/operations/${spec.operation}`, {method: "POST", headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key}, body: fingerprint});
      result.textContent = `Configuração registrada · versão ${saved.version}${saved.approval_status ? ` · aprovação ${saved.approval_status}` : ""}. Verificação operacional não confirmada.`;
      revision.value = String(saved.version); attempt = null;
    } catch (error) { result.textContent = error instanceof Error ? error.message : "Falha ao registrar configuração"; }
    finally { submit.disabled = false; }
  });
  article.append(form);
}

/** @param {HTMLElement} article */
function appendEgressReview(article) {
  if (!bootstrapState?.platform_admin) return;
  const form = document.createElement("form"); form.id = "egress-review-form";
  const tenant = configurationInput(form, "egress-tenant", "Organização solicitada", "text");
  const unit = configurationInput(form, "egress-unit", "Unidade solicitada", "text");
  const environment = configurationInput(form, "egress-environment", "Ambiente: homologation ou production", "text");
  const destination = configurationInput(form, "egress-destination", "ID do destino solicitado", "text");
  const review = document.createElement("button"); review.type = "submit"; review.textContent = "Consultar solicitação";
  const status = document.createElement("p"); status.setAttribute("role", "status"); form.append(review, status);
  const decisionForm = document.createElement("form"); decisionForm.id = "egress-decision-form"; decisionForm.hidden = true;
  const expiry = configurationInput(decisionForm, "egress-expiry", "Validade da aprovação (ISO 8601 com fuso, até 30 dias)", "text");
  const notice = document.createElement("p"); notice.textContent = "Somente autoridade canônica da plataforma. Não aprova a própria solicitação. Não realiza tráfego nem publicação.";
  decisionForm.append(notice);
  /** @type {{url:string,version:number,path:string}|null} */
  let reviewed = null;
  /** @type {{fingerprint:string,key:string,intent_id?:string}|null} */
  let attempt = null;
  for (const [decision, label] of [["approved", "Aprovar saída"], ["revoked", "Revogar saída"]]) {
    const button = document.createElement("button"); button.type = "button"; button.textContent = label;
    button.addEventListener("click", async () => {
      if (!reviewed || (decision === "approved" && !decisionForm.reportValidity())) return;
      const payload = {url: reviewed.url, expected_version: reviewed.version, expires_at: expiry.value};
      const fingerprint = JSON.stringify([reviewed.path, decision, payload]);
      if (!attempt || attempt.fingerprint !== fingerprint) attempt = {fingerprint, key: crypto.randomUUID()};
      button.disabled = true;
      try {
        const result = await api(`${reviewed.path}/${decision}`, {method: "POST", headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key}, body: JSON.stringify(payload)});
        status.textContent = `Decisão ${({approved:"aprovada",revoked:"revogada"})[String(result.approval_status)] || result.approval_status} registrada · versão ${result.version}. Entrega não confirmada.`;
        reviewed.version = Number(result.version); attempt = null;
      } catch (error) { status.textContent = error instanceof Error ? error.message : "Decisão negada"; }
      finally { button.disabled = false; }
    }); decisionForm.append(button);
  }
  for (const input of [tenant, unit, environment, destination]) input.addEventListener("input", () => { reviewed = null; decisionForm.hidden = true; });
  form.addEventListener("submit", async (event) => {
    event.preventDefault(); reviewed = null; decisionForm.hidden = true;
    const path = `/v1/portal/egress/${[tenant.value, unit.value, environment.value, destination.value].map(encodeURIComponent).join("/")}`;
    try {
      const result = await api(path);
      reviewed = {path, url: String(result.url), version: Number(result.version)};
      status.textContent = `${reviewed.url} · versão ${reviewed.version} · ${result.approval_status}. Habilitado solicitado: ${result.enabled}.`;
      decisionForm.hidden = false;
    } catch (error) { status.textContent = error instanceof Error ? error.message : "Consulta negada"; }
  }); article.append(form, decisionForm);
}

/** @returns {string[]} */
function assignableUserRoles() {
  if (bootstrapState?.role === "owner") return ["owner", "admin", "operator", "auditor", "accountant", "billing"];
  if (bootstrapState?.role === "admin") return ["operator", "auditor", "billing"];
  return [];
}

/** @param {string} value @returns {string[]|null} */
function parseUserUnits(value) {
  const normalized = value.split(",").map((item) => item.trim()).filter(Boolean);
  return normalized.length ? [...new Set(normalized)] : null;
}

/** @param {HTMLElement} article @param {Record<string, unknown>[]} rows */
function appendUserAdministration(article, rows) {
  if (!bootstrapState?.permissions.includes("user.manage")) return;
  const roles = assignableUserRoles();
  if (!roles.length) return;

  const form = document.createElement("form");
  form.id = "user-administration-form";
  form.className = "panel-form";

  const intro = document.createElement("p");
  intro.textContent = "Administração baseada na autoridade da sessão. A organização nunca vem do navegador, o administrador da plataforma não pode ser concedido aqui e alterações revogam sessões ativas.";

  const existingLabel = document.createElement("label");
  existingLabel.textContent = "Usuário";
  const existing = document.createElement("select");
  existing.id = "user-existing";
  const createOption = document.createElement("option");
  createOption.value = "";
  createOption.textContent = "Novo usuário";
  existing.append(createOption);
  rows.forEach((row, index) => {
    const option = document.createElement("option");
    option.value = String(index);
    option.textContent = String(row.email || row.account_id || ("Usuário " + (index + 1)));
    existing.append(option);
  });
  existingLabel.append(existing);

  const emailLabel = document.createElement("label");
  emailLabel.textContent = "E-mail";
  const email = document.createElement("input");
  email.type = "email";
  email.autocomplete = "email";
  email.required = true;
  emailLabel.append(email);

  const roleLabel = document.createElement("label");
  roleLabel.textContent = "Papel";
  const role = document.createElement("select");
  role.id = "user-target-role";
  for (const roleName of roles) {
    const option = document.createElement("option");
    option.value = roleName;
    option.textContent = shown(roleName.toLowerCase() === roleName ? roleName : roleName.toLowerCase());
    role.append(option);
  }
  roleLabel.append(role);

  const unitsLabel = document.createElement("label");
  unitsLabel.textContent = "Unidades (separadas por vírgula; vazio = todas, quando autorizado)";
  const units = document.createElement("input");
  units.id = "user-target-units";
  units.autocomplete = "off";
  unitsLabel.append(units);

  const enabledLabel = document.createElement("label");
  const enabled = document.createElement("input");
  enabled.type = "checkbox";
  enabled.checked = true;
  enabledLabel.append(enabled, document.createTextNode(" Conta habilitada"));

  const submit = document.createElement("button");
  submit.type = "submit";
  submit.className = "primary";
  submit.textContent = "Criar usuário";
  const statusLine = document.createElement("p");
  statusLine.setAttribute("role", "status");
  statusLine.className = "form-error";

  /** @type {{fingerprint:string,key:string,intent_id?:string}|null} */
  let attempt = null;

  function loadSelection() {
    const row = existing.value === "" ? null : rows[Number(existing.value)];
    email.disabled = Boolean(row);
    email.value = row ? String(row.email || "") : "";
    const rowRole = row ? String(row.role || "") : "";
    if (rowRole && roles.includes(rowRole)) role.value = rowRole;
    else role.value = roles[0];
    units.value = row && Array.isArray(row.unit_ids) ? row.unit_ids.join(", ") : "";
    enabled.checked = row ? row.enabled === true : true;
    const mutable = !row || row.mutable === true;
    role.disabled = !mutable;
    units.disabled = !mutable;
    enabled.disabled = !mutable;
    submit.disabled = !mutable;
    submit.textContent = row ? "Salvar usuário" : "Criar usuário";
    statusLine.textContent = row && !mutable
      ? "Conta visível, mas protegida contra alteração por esta autoridade."
      : row?.platform_admin === true
        ? "Autoridade de plataforma nunca é administrada por esta tela."
        : "";
    attempt = null;
  }
  existing.addEventListener("change", loadSelection);
  loadSelection();

  form.append(intro, existingLabel, emailLabel, roleLabel, unitsLabel, enabledLabel, submit, statusLine);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const row = existing.value === "" ? null : rows[Number(existing.value)];
    if (row && row.mutable !== true) return;
    const operation = row ? "updateUser" : "createUser";
    const payload = row
      ? {
          target_account_id: row.account_id,
          expected_version: Number(row.version),
          target_role: role.value,
          target_unit_ids: parseUserUnits(units.value),
          enabled: enabled.checked,
        }
      : {
          email: email.value.trim(),
          target_role: role.value,
          target_unit_ids: parseUserUnits(units.value),
        };
    const fingerprint = JSON.stringify([operation, payload]);
    if (!attempt || attempt.fingerprint !== fingerprint) {
      attempt = {fingerprint, key: crypto.randomUUID()};
    }
    submit.disabled = true;
    statusLine.textContent = "";
    try {
      const result = await api("/v1/portal/operations/" + operation, {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key},
        body: JSON.stringify(payload),
      });
      const confirmation = result.created
        ? "Usuário criado. A senha deve ser definida pelo fluxo existente de recuperação."
        : result.replay
          ? "Estado já aplicado; nenhuma duplicação foi criada."
          : "Usuário atualizado e sessões anteriores revogadas.";
      attempt = null;
      await bootstrap();
      await renderSurface("users");
      // Re-render replaces the form; keep the acknowledged result visible.
      const visibleStatus = workspace.querySelector("#user-administration-form [role='status']");
      if (visibleStatus) visibleStatus.textContent = confirmation;
    } catch (error) {
      statusLine.textContent = error instanceof Error ? error.message : "Administração de usuário rejeitada";
      submit.disabled = false;
    }
  });
  article.append(form);
}

/** @param {string} operation @param {Record<string,unknown>} payload */
async function sendFiscalMutation(operation, payload) {
  const fingerprint = `${operation}:${JSON.stringify(payload)}`;
  if (pendingFiscalRequest && pendingFiscalRequest.fingerprint !== fingerprint) {
    throw new Error("Há uma tentativa pendente com outro conteúdo. Preserve o pedido original.");
  }
  pendingFiscalRequest ||= {fingerprint, key: crypto.randomUUID()};
  const headers = {"X-CSRF-Token": csrfToken(), "Idempotency-Key": pendingFiscalRequest.key};
  if (!pendingFiscalRequest.intent_id) {
    if (selectedFiscalIntent?.operation === operation) {
      pendingFiscalRequest.intent_id = selectedFiscalIntent.intent_id;
    } else {
      const list = await api(`/v1/portal/fiscal-intents?${new URLSearchParams({unit_id:String(payload.unit_id), environment:String(payload.environment)})}`);
      if ((list.rows || []).some((/** @type {Record<string,unknown>} */ row) => row.operation === operation && row.state !== "recorded")) {
        throw new Error("Há um pedido original pendente. Selecione Retomar pedido original e reenvie o mesmo conteúdo.");
      }
      try {
        const receipt = await api(`/v1/portal/fiscal-intents/prepare/${encodeURIComponent(operation)}`, {method:"POST", headers, body:JSON.stringify(payload)});
        pendingFiscalRequest.intent_id = String(receipt.intent_id);
      } catch (error) {
        // A definitive validation rejection precedes intent persistence. Network
        // uncertainty and failures after an intent exists still preserve its key.
        if (error instanceof Error && "status" in error && error.status === 400) {
          pendingFiscalRequest = null;
        }
        throw error;
      }
    }
  }
  const result = await api(`/v1/portal/fiscal-intents/${encodeURIComponent(pendingFiscalRequest.intent_id)}/resume`, {method:"POST", headers, body:JSON.stringify(payload)});
  pendingFiscalRequest = null; selectedFiscalIntent = null;
  const previous = document.querySelector("#fiscal-recovery");
  const article = previous?.parentElement;
  if (previous && article) {
    const marker = document.createElement("span"); previous.replaceWith(marker);
    const refreshed = await appendFiscalRecovery(article);
    if (refreshed) marker.replaceWith(refreshed); else marker.remove();
  }
  return result;
}

/** @param {HTMLElement} article */
async function appendFiscalRecovery(article) {
  if (!selectedFiscalUnit) return;
  const section = document.createElement("section"); section.id = "fiscal-recovery";
  const title = document.createElement("h3"); title.textContent = "Pedidos fiscais recentes"; section.append(title);
  const notice = document.createElement("p"); notice.textContent = "Retome o pedido original reenviando o mesmo conteúdo. Registro interno não comprova autorização fiscal; resultado desconhecido exige reconciliação."; section.append(notice);
  article.append(section);
  try {
    const response = await api(`/v1/portal/fiscal-intents?${new URLSearchParams({unit_id:selectedFiscalUnit, environment:selectedFiscalEnvironment})}`);
    for (const row of response.rows || []) {
      const item = document.createElement("div"); item.dataset.intentId = String(row.intent_id); item.dataset.intentState = String(row.state);
      /** @type {Record<string,string>} */
      const operationNames = {issueFiscalDocument:"Emissão", cancelFiscalDocument:"Cancelamento", inutilizeFiscalRange:"Inutilização", reconcileFiscalOperation:"Conciliação"};
      /** @type {Record<string,string>} */
      const stateNames = {prepared:"Preparado para retomada", executing:"Resultado a verificar", recorded:"Resposta registrada"};
      const label = document.createElement("p"); label.textContent = `${operationNames[String(row.operation)] || "Pedido fiscal"} · ${stateNames[String(row.state)] || "Estado a verificar"} · ${new Date(String(row.created_at)).toLocaleString("pt-BR")}`; item.append(label);
      const button = document.createElement("button"); button.type = "button"; button.className = "ghost"; button.textContent = "Retomar pedido original";
      button.addEventListener("click", () => {
        if (pendingFiscalRequest?.intent_id && pendingFiscalRequest.intent_id !== row.intent_id) {
          notice.textContent = "Preserve a tentativa selecionada até confirmar o resultado."; return;
        }
        selectedFiscalIntent = {intent_id:String(row.intent_id), operation:String(row.operation)};
        notice.textContent = "Pedido original selecionado. Preencha os mesmos dados e solicite novamente para consultar ou retomar.";
      }); item.append(button); section.append(item);
    }
  } catch (error) { notice.textContent = error instanceof Error ? error.message : "Recuperação indisponível"; }
  return section;
}

/** @param {HTMLElement} article */
function appendInutilizationForm(article) {
  const notice = document.createElement("p");
  notice.setAttribute("role", "status");
  notice.textContent = "Estado da fila não confirma inutilização fiscal. Cadastro, envio ou resposta HTTP não substituem protocolo e evidência oficial. A produção exige autorização específica concedida pelo NFCore.";
  notice.textContent += " Se a resposta for interrompida, mantenha a página aberta. Após recarregar, consulte o estado fiscal antes de iniciar outra solicitação.";
  article.append(notice);
  const operations = bootstrapState?.projection.configured_fiscal_operations;
  if (!bootstrapState?.permissions.includes("document.inutilize")
    || !Array.isArray(operations) || !operations.includes("inutilizeFiscalRange")
    || !authorizedFiscalUnits().some((unit) => unit.unit_id === selectedFiscalUnit
      && unit.environments.includes(selectedFiscalEnvironment))) {
    notice.textContent += " Solicitação bloqueada: executor, permissão ou unidade/ambiente indisponível. Nenhuma operação fiscal foi realizada.";
    return;
  }
  const form = document.createElement("form");
  form.id = "inutilization-form";
  const modelLabel = document.createElement("label"); modelLabel.textContent = "Modelo";
  const model = document.createElement("select"); model.id = "inutilization-model";
  for (const [value, label] of [["55", "NF-e (55)"], ["65", "NFC-e (65)"]]) {
    const option = document.createElement("option"); option.value = value; option.textContent = label;
    model.append(option);
  }
  modelLabel.append(model); form.append(modelLabel);
  /** @type {Record<string, HTMLInputElement>} */
  const numbers = {};
  for (const [name, label, min, max] of [["series", "Série", "0", "999"], ["first_number", "Número inicial", "1", ""], ["last_number", "Número final", "1", ""]]) {
    const wrapper = document.createElement("label"); wrapper.textContent = label;
    const input = document.createElement("input"); input.type = "number"; input.step = "1";
    input.id = `inutilization-${name}`; input.required = true; input.min = min;
    if (max) input.max = max;
    numbers[name] = input; wrapper.append(input); form.append(wrapper);
  }
  const reasonLabel = document.createElement("label"); reasonLabel.textContent = "Justificativa (15 a 255 caracteres)";
  const reason = document.createElement("textarea"); reason.id = "inutilization-justification";
  reason.required = true; reason.minLength = 15; reason.maxLength = 255;
  reasonLabel.append(reason); form.append(reasonLabel);
  const confirmLabel = document.createElement("label");
  const confirm = document.createElement("input"); confirm.type = "checkbox"; confirm.required = true;
  confirm.id = "inutilization-confirm";
  confirmLabel.append(confirm, document.createTextNode(" Conferi modelo, série, faixa, unidade e ambiente."));
  form.append(confirmLabel);
  const resultLine = document.createElement("p"); resultLine.id = "inutilization-result";
  resultLine.setAttribute("role", "status"); resultLine.setAttribute("aria-live", "polite");
  const submit = document.createElement("button"); submit.type = "submit"; submit.className = "primary";
  submit.textContent = "Solicitar inutilização";
  form.append(resultLine, submit);
  form.addEventListener("submit", async (event) => {
    event.preventDefault(); resultLine.textContent = "";
    const payload = {unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
      model: Number(model.value), series: Number(numbers.series.value),
      first_number: Number(numbers.first_number.value), last_number: Number(numbers.last_number.value),
      justification: reason.value.trim()};
    if (![payload.series, payload.first_number, payload.last_number].every(Number.isSafeInteger)
      || payload.last_number < payload.first_number) {
      resultLine.textContent = "Informe números inteiros válidos e uma faixa crescente."; return;
    }
    const fingerprint = `inutilizeFiscalRange:${JSON.stringify(payload)}`;
    if (pendingFiscalRequest && pendingFiscalRequest.fingerprint !== fingerprint) {
      resultLine.textContent = "Há uma tentativa pendente com outro conteúdo. Preserve o pedido original até confirmar seu resultado."; return;
    }
    pendingFiscalRequest ||= {fingerprint, key: crypto.randomUUID()};
    submit.disabled = true;
    try {
      await sendFiscalMutation("inutilizeFiscalRange", payload);
      pendingFiscalRequest = null; selectedFiscalIntent = null;
      form.reset();
      resultLine.textContent = "Resposta recebida do executor. Consulte o estado registrado; a confirmação fiscal depende da evidência oficial.";
      const refresh = document.createElement("button"); refresh.type = "button";
      refresh.textContent = "Atualizar acompanhamento";
      refresh.addEventListener("click", () => void renderSurface("inutilizations"));
      resultLine.append(refresh);
    } catch (error) {
      resultLine.textContent = error instanceof Error ? error.message : "Resultado não confirmado. Repita o mesmo pedido, sem alterar conteúdo.";
    } finally { submit.disabled = false; }
  });
  article.append(form);
}

/** Initial profile enrollment through the canonical Control Plane command.
 * @param {HTMLElement} section
 * @param {{onRegistered?:(payload:Record<string, unknown>)=>Promise<void>|void}} [options]
 */
function appendRtcProfileRegistration(section, options = {}) {
  if (!bootstrapState?.permissions.includes("configuration.write") || !selectedFiscalUnit) return;
  const form = document.createElement("form");
  form.className = "panel-form rtc-profile-form";
  form.id = "rtc-profile-registration";
  const heading = document.createElement("h3");
  heading.textContent = "Cadastrar perfil fiscal inicial";
  const note = document.createElement("p");
  note.className = "form-hint";
  note.textContent = "O cadastro cria um snapshot fiscal imutável e auditado para a unidade selecionada. Não habilita emissão, assinatura ou cálculos IBS/CBS.";
  form.append(heading, note);
  /** @type {Record<string,HTMLInputElement>} */
  const fields = {};
  for (const [name, labelText, pattern] of [
    ["cnpj", "CNPJ do emitente (14 dígitos)", "[0-9]{14}"],
    ["legal_name", "Razão social", ""],
    ["primary_cnae", "CNAE principal (7 dígitos)", "[0-9]{7}"],
    ["state_registration", "Inscrição estadual (se aplicável)", ""],
    ["municipal_registration", "Inscrição municipal (IM, se aplicável)", ""],
    ["street", "Logradouro", ""],
    ["number", "Número", ""],
    ["district", "Bairro", ""],
    ["municipality_name", "Município", ""],
    ["state_code", "UF (2 letras)", "[A-Za-z]{2}"],
    ["municipality_ibge_code", "Código IBGE municipal (7 dígitos)", "[0-9]{7}"],
    ["postal_code", "CEP (8 dígitos)", "[0-9]{8}"],
  ]) {
    const label = document.createElement("label");
    label.textContent = labelText;
    const input = document.createElement("input");
    input.name = name;
    input.autocomplete = "off";
    input.required = !["state_registration", "municipal_registration"].includes(name);
    if (pattern) input.pattern = pattern;
    label.append(input);
    fields[name] = input;
    form.append(label);
  }
  const crtLabel = document.createElement("label");
  crtLabel.textContent = "CRT da NF-e/NFC-e (não confundir com regime federal IRPJ)";
  const crt = document.createElement("select");
  crt.name = "crt"; crt.required = true;
  // No default: a silently pre-selected CRT 1 registered Lucro Presumido issuers as Simples.
  const crtPlaceholder = document.createElement("option");
  crtPlaceholder.value = ""; crtPlaceholder.textContent = "Selecione o CRT";
  crtPlaceholder.disabled = true; crtPlaceholder.selected = true;
  crt.append(crtPlaceholder);
  for (const [code, label] of [["1", "Simples Nacional"], ["2", "Simples com sublimite"],
    ["3", "Regime normal (Lucro Presumido ou Lucro Real)"], ["4", "MEI"]]) {
    const option = document.createElement("option");
    option.value = code; option.textContent = label; crt.append(option);
  }
  crtLabel.append(crt);
  const crtHint = document.createElement("p");
  crtHint.className = "form-hint";
  crtHint.textContent = "Lucro Presumido e Lucro Real usam o CRT 3 (Regime normal). O regime federal (Presumido, Real ou Simples) é declarado depois, nesta mesma tela.";
  crtLabel.append(crtHint);
  const exemptLabel = document.createElement("label");
  const exempt = document.createElement("input");
  exempt.type = "checkbox";
  exemptLabel.append(exempt, document.createTextNode(" Isento de inscrição estadual"));
  exempt.addEventListener("change", () => {
    fields.state_registration.disabled = exempt.checked;
    fields.state_registration.required = !exempt.checked;
    if (exempt.checked) fields.state_registration.value = "";
  });
  fields.state_registration.required = true;
  const submit = document.createElement("button");
  submit.type = "submit"; submit.className = "primary";
  submit.textContent = "Registrar perfil fiscal";
  const statusLine = document.createElement("p");
  statusLine.setAttribute("role", "status");
  statusLine.className = "form-error";
  form.append(crtLabel, exemptLabel, submit, statusLine);
  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const payload = {
      unit_id: selectedFiscalUnit,
      environment: selectedFiscalEnvironment,
      cnpj: fields.cnpj.value.trim(),
      legal_name: fields.legal_name.value.trim(),
      crt: Number(crt.value),
      primary_cnae: fields.primary_cnae.value.trim(),
      state_registration: fields.state_registration.value.trim(),
      municipal_registration: fields.municipal_registration.value.trim(),
      state_registration_exempt: exempt.checked,
      street: fields.street.value.trim(),
      number: fields.number.value.trim(),
      district: fields.district.value.trim(),
      municipality_name: fields.municipality_name.value.trim(),
      state_code: fields.state_code.value.trim().toUpperCase(),
      municipality_ibge_code: fields.municipality_ibge_code.value.trim(),
      postal_code: fields.postal_code.value.trim(),
    };
    const fingerprint = JSON.stringify(payload);
    if (!attempt || attempt.fingerprint !== fingerprint) {
      attempt = {fingerprint, key: crypto.randomUUID()};
    }
    submit.disabled = true;
    statusLine.textContent = "Registrando perfil fiscal na autoridade canônica...";
    try {
      await api("/v1/portal/operations/registerFiscalProfile", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key},
        body: JSON.stringify(payload),
      });
      attempt = null;
      fiscalProfileCache.clear();
      if (options.onRegistered) await options.onRegistered(payload);
      else await renderSurface("tax-reform");
    } catch (error) {
      statusLine.textContent = error instanceof Error
        ? error.message : "O cadastro foi rejeitado. Verifique dados e permissões.";
      submit.disabled = false;
    }
  });
  section.append(form);
}

/** RTC projection: display server-owned issuer data and explicit blockers.
 * @param {HTMLElement} article
 * @param {Array<Record<string, string|number|null>>} rows
 */
function appendRtcIssuerSummary(article, rows) {
  const section = document.createElement("section");
  section.className = "rtc-overview";
  section.setAttribute("aria-label", "Enquadramento e prontidão tributária");
  const issuer = rows.find((row) => row.record_type === "rtc_issuer");
  if (!issuer) {
    const error = document.createElement("p");
    error.className = "form-error";
    error.textContent = "A autoridade fiscal não retornou o enquadramento do emitente.";
    section.append(error);
    article.append(section);
    return;
  }
  const status = document.createElement("p");
  status.className = "rtc-status";
  status.setAttribute("role", "status");
  const configured = issuer.status === "profile_effective";
  status.textContent = configured
    ? "Perfil fiscal vigente encontrado na unidade e no ambiente selecionados."
    : "Perfil fiscal vigente não configurado. A classificação e os cálculos não estão liberados.";
  section.append(status);
  if (!configured) appendRtcProfileRegistration(section);
  if (configured) {
    const grid = document.createElement("div");
    grid.className = "grid-list";
    /** @type {Record<string,string>} */
    const crtLabels = {"1":"Simples Nacional", "2":"Simples — excesso de sublimite",
      "3":"Regime normal (CRT)", "4":"MEI"};
    grid.append(
      ...(issuer.cnpj ? [rowElement({item: "CNPJ", value: issuer.cnpj})] : []),
      rowElement({item: "Estabelecimento", value: issuer.legal_name}),
      rowElement({item: "Código CRT (NF-e/NFC-e)", value: crtLabels[String(issuer.crt)] || "Não reconhecido"}),
      rowElement({item: "CNAE principal", value: issuer.primary_cnae}),
      rowElement({item: "UF / Município IBGE", value: `${issuer.state_code || "—"} / ${issuer.municipality_ibge_code || "—"}`}),
      rowElement({item: "Versão do perfil", value: issuer.profile_version}),
      rowElement({item: "Vigência inicial", value: issuer.effective_from}),
      rowElement({item: "Vigência final", value: issuer.effective_to || "Sem término definido"}),
    );
    section.append(grid);
  }
  const pending = document.createElement("p");
  pending.className = "empty-state";
  /** @type {Record<string,string>} */
  const regimeLabels = {simples_nacional: "Simples Nacional", lucro_presumido: "Lucro Presumido", lucro_real: "Lucro Real"};
  const regimeStatus = String(issuer.federal_regime_status || "");
  if (regimeStatus === "declared") {
    pending.className = "rtc-status";
    pending.textContent = `Regime federal declarado: ${regimeLabels[String(issuer.federal_income_tax_regime)] || "Não reconhecido"}, desde ${civilDateLabel(issuer.federal_regime_effective_from)} (versão ${issuer.federal_regime_version}).`;
  } else if (regimeStatus === "declaration_inconsistent_with_profile") {
    pending.className = "form-error";
    pending.textContent = "A declaração do regime federal não corresponde ao perfil fiscal vigente (CNPJ, CRT ou vigência). Revise os dados com a contabilidade.";
  } else if (regimeStatus === "declaration_invalid") {
    pending.className = "form-error";
    pending.textContent = "O histórico do regime federal está inválido. A declaração não pode ser usada até a revisão dos registros.";
  } else if (regimeStatus === "declaration_scheduled") {
    pending.textContent = `Regime federal programado para ${civilDateLabel(issuer.federal_regime_effective_from)}; ainda sem declaração vigente.`;
  } else {
    pending.textContent = "Regime federal (Lucro Real / Presumido / Simples): ainda não declarado. O CRT não define sozinho o regime de IRPJ/CSLL.";
  }
  const calc = document.createElement("p");
  calc.className = "empty-state";
  calc.textContent = "IBS, CBS, IS e classificação CST/cClassTrib: cálculo e tabelas oficiais ainda não certificados para operação. O cadastro inicial exige permissão administrativa; nenhuma emissão ou cálculo fiscal é executado nesta tela.";
  section.append(pending);
  if (configured && bootstrapState?.permissions.includes("configuration.write")
      && regimeStatus !== "declaration_invalid"
      && ["1", "2", "3", "4"].includes(String(issuer.crt))) {
    appendFederalRegimeDeclaration(section, String(issuer.crt));
  }
  if (configured && bootstrapState?.permissions.includes("configuration.write")
      && ["owner", "admin"].includes(bootstrapState.role)
      && Number.isInteger(Number(issuer.profile_version))) {
    appendCrtChange(section, String(issuer.crt), Number(issuer.profile_version));
    if (profileEditable(/** @type {Record<string, unknown>} */ (issuer))) {
      const editBox = document.createElement("details"); editBox.className = "nf-advanced";
      const editSummary = document.createElement("summary"); editSummary.textContent = "Editar cadastro completo do emitente";
      editBox.append(editSummary);
      appendProfileEdit(editBox, /** @type {Record<string, unknown>} */ (issuer));
      section.append(editBox);
    }
  }
  section.append(calc);
  article.append(section);
}

/** New issuer profile version with another CRT, effective now; history is kept.
 * @param {HTMLElement} section
 * @param {string} currentCrt
 * @param {number} version
 * @param {()=>Promise<void>|void} [after]
 */
function appendCrtChange(section, currentCrt, version, after = () => renderSurface("tax-reform")) {
  const form = document.createElement("form");
  form.className = "stacked-form";
  form.setAttribute("aria-label", "Alterar CRT do emitente");
  const heading = document.createElement("h3");
  heading.textContent = "Alterar CRT do emitente";
  const note = document.createElement("p");
  note.textContent = "Cria a versão " + (version + 1) + " do perfil fiscal, valendo a partir de agora. A versão atual é encerrada e continua no histórico. Depois, declare o regime federal compatível com o novo CRT.";
  const label = document.createElement("label");
  label.textContent = "Novo CRT";
  const crt = document.createElement("select");
  crt.name = "new_crt"; crt.required = true;
  const placeholder = document.createElement("option");
  placeholder.value = ""; placeholder.textContent = "Selecione o novo CRT";
  placeholder.disabled = true; placeholder.selected = true;
  crt.append(placeholder);
  for (const [code, text] of [["1", "Simples Nacional"], ["2", "Simples com sublimite"],
    ["3", "Regime normal (Lucro Presumido ou Lucro Real)"], ["4", "MEI"]]) {
    if (code === currentCrt) continue;
    const option = document.createElement("option");
    option.value = code; option.textContent = text; crt.append(option);
  }
  label.append(crt);
  const confirmLabel = document.createElement("label");
  const confirm = document.createElement("input");
  confirm.type = "checkbox"; confirm.required = true;
  confirmLabel.append(confirm, " Confirmo a mudança de CRT conforme orientação do contador.");
  const submit = document.createElement("button");
  submit.type = "submit"; submit.className = "primary";
  submit.textContent = "Criar nova versão do perfil";
  const statusLine = document.createElement("p");
  statusLine.setAttribute("role", "status"); statusLine.className = "form-error";
  form.append(heading, note, label, confirmLabel, submit, statusLine);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    submit.disabled = true;
    statusLine.textContent = "Registrando a nova versão do perfil fiscal...";
    try {
      await api("/v1/portal/operations/changeFiscalProfileCrt", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": crypto.randomUUID()},
        body: JSON.stringify({unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
          crt: Number(crt.value), expected_version: version}),
      });
      fiscalProfileCache.clear();
      await after();
    } catch (error) {
      statusLine.textContent = error instanceof Error ? error.message : "Mudança de CRT recusada.";
      submit.disabled = false;
    }
  });
  section.append(form);
}

/** O servidor devolve todos os campos cadastrais do perfil vigente (necessários para editar sem redigitar).
 * @param {Record<string, unknown>} profile */
function profileEditable(profile) {
  return ["street", "number", "district", "municipality_name", "postal_code"].every((key) => typeof profile[key] === "string")
    && typeof profile.state_registration_exempt === "boolean";
}

/** Edição cadastral completa: nova versão do perfil (a atual fica no histórico). O CNPJ não muda.
 * @param {HTMLElement} section @param {Record<string, unknown>} profile @param {() => unknown} [after] */
function appendProfileEdit(section, profile, after = () => renderSurface("tax-reform")) {
  const version = Number(profile.profile_version);
  const rawCnpj = profile.cnpj;
  const issuerCnpj = typeof rawCnpj === "string" ? rawCnpj : "";
  const form = document.createElement("form");
  form.className = "panel-form rtc-profile-form"; form.id = "rtc-profile-edit";
  form.setAttribute("aria-label", "Editar cadastro do emitente");
  const heading = document.createElement("h3"); heading.textContent = "Editar cadastro do emitente";
  const note = document.createElement("p"); note.className = "form-hint";
  note.textContent = `Cria a versão ${version + 1} do perfil fiscal, valendo a partir de agora. A versão ${version} é encerrada e continua no histórico e na auditoria. O CNPJ identifica o emitente e não é alterado aqui.`;
  form.append(heading, note);
  if (issuerCnpj) {
    const cnpjLabel = document.createElement("label"); cnpjLabel.textContent = "CNPJ do emitente";
    const cnpjInput = document.createElement("input"); cnpjInput.name = "cnpj"; cnpjInput.value = issuerCnpj;
    cnpjInput.readOnly = true; cnpjLabel.append(cnpjInput); form.append(cnpjLabel);
  }
  /** @type {Record<string,HTMLInputElement>} */
  const fields = {};
  for (const [name, labelText, pattern] of [
    ["legal_name", "Razão social", ""],
    ["primary_cnae", "CNAE principal (7 dígitos)", "[0-9]{7}"],
    ["state_registration", "Inscrição estadual (se aplicável)", ""],
    ["municipal_registration", "Inscrição municipal (IM, se aplicável)", ""],
    ["street", "Logradouro", ""],
    ["number", "Número", ""],
    ["district", "Bairro", ""],
    ["municipality_name", "Município", ""],
    ["state_code", "UF (2 letras)", "[A-Za-z]{2}"],
    ["municipality_ibge_code", "Código IBGE municipal (7 dígitos)", "[0-9]{7}"],
    ["postal_code", "CEP (8 dígitos)", "[0-9]{8}"],
  ]) {
    const label = document.createElement("label"); label.textContent = labelText;
    const input = document.createElement("input"); input.name = name; input.autocomplete = "off";
    input.required = !["state_registration", "municipal_registration"].includes(name);
    if (pattern) input.pattern = pattern;
    input.value = typeof profile[name] === "string" ? String(profile[name]) : "";
    label.append(input); fields[name] = input; form.append(label);
  }
  const crtLabel = document.createElement("label"); crtLabel.textContent = "CRT da NF-e/NFC-e";
  const crt = document.createElement("select"); crt.name = "crt"; crt.required = true;
  for (const [code, label] of [["1", "Simples Nacional"], ["2", "Simples com sublimite"],
    ["3", "Regime normal (Lucro Presumido ou Lucro Real)"], ["4", "MEI"]]) {
    const option = document.createElement("option"); option.value = code; option.textContent = label; crt.append(option);
  }
  crt.value = String(profile.crt);
  crtLabel.append(crt);
  const exemptLabel = document.createElement("label");
  const exempt = document.createElement("input"); exempt.type = "checkbox"; exempt.name = "state_registration_exempt";
  exempt.checked = profile.state_registration_exempt === true;
  exemptLabel.append(exempt, document.createTextNode(" Isento de inscrição estadual"));
  const syncExempt = () => {
    fields.state_registration.disabled = exempt.checked;
    fields.state_registration.required = !exempt.checked;
    if (exempt.checked) fields.state_registration.value = "";
  };
  exempt.addEventListener("change", syncExempt); syncExempt();
  const confirmLabel = document.createElement("label");
  const confirm = document.createElement("input"); confirm.type = "checkbox"; confirm.required = true; confirm.name = "confirm_profile_edit";
  confirmLabel.append(confirm, " Confirmo os dados cadastrais conforme a documentação do emitente.");
  const submit = document.createElement("button"); submit.type = "submit"; submit.className = "primary";
  submit.textContent = "Salvar nova versão do perfil";
  const statusLine = document.createElement("p"); statusLine.setAttribute("role", "status"); statusLine.className = "form-error";
  form.append(crtLabel, exemptLabel, confirmLabel, submit, statusLine);
  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    /** @type {Record<string, unknown>} */
    const payload = {
      unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment, expected_version: version,
      legal_name: fields.legal_name.value.trim(), crt: Number(crt.value),
      primary_cnae: fields.primary_cnae.value.trim(),
      state_registration: fields.state_registration.value.trim(), state_registration_exempt: exempt.checked,
      municipal_registration: fields.municipal_registration.value.trim(),
      street: fields.street.value.trim(), number: fields.number.value.trim(), district: fields.district.value.trim(),
      municipality_name: fields.municipality_name.value.trim(), state_code: fields.state_code.value.trim().toUpperCase(),
      municipality_ibge_code: fields.municipality_ibge_code.value.trim(), postal_code: fields.postal_code.value.trim(),
    };
    if (issuerCnpj) payload.cnpj = issuerCnpj;
    const fingerprint = JSON.stringify(payload);
    if (!attempt || attempt.fingerprint !== fingerprint) attempt = {fingerprint, key: crypto.randomUUID()};
    submit.disabled = true; statusLine.textContent = "Registrando a nova versão do perfil fiscal...";
    try {
      await api("/v1/portal/operations/updateFiscalProfile", {
        method: "POST", headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key}, body: fingerprint,
      });
      attempt = null;
      fiscalProfileCache.clear();
      await after();
    } catch (error) {
      statusLine.textContent = error instanceof Error ? error.message : "A edição do perfil foi recusada.";
      submit.disabled = false;
    }
  });
  section.append(form);
}

/** RTC-02: explicit, dated federal regime declaration (never inferred from CRT).
 * @param {HTMLElement} section
 * @param {string} crt
 */
function appendFederalRegimeDeclaration(section, crt) {
  const form = document.createElement("form");
  form.className = "stacked-form";
  form.setAttribute("aria-label", "Declarar regime federal");
  const heading = document.createElement("h3");
  heading.textContent = "Declarar regime federal (IRPJ/CSLL)";
  const regimeLabel = document.createElement("label");
  regimeLabel.textContent = "Regime federal";
  const regime = document.createElement("select");
  regime.name = "federal_income_tax_regime";
  regime.required = true;
  const placeholder = document.createElement("option");
  placeholder.value = ""; placeholder.textContent = "Selecione o regime federal";
  placeholder.disabled = true; placeholder.selected = true;
  regime.append(placeholder);
  const simples = ["1", "2", "4"].includes(crt);
  const choices = simples
    ? [["simples_nacional", "Simples Nacional"]]
    : [["lucro_presumido", "Lucro Presumido"], ["lucro_real", "Lucro Real"]];
  for (const [value, text] of choices) {
    const option = document.createElement("option");
    option.value = value; option.textContent = text; regime.append(option);
  }
  regimeLabel.append(regime);
  const startLabel = document.createElement("label");
  startLabel.textContent = "Vigente desde";
  const start = document.createElement("input");
  start.type = "date"; start.required = true;
  startLabel.append(start);
  const sourceLabel = document.createElement("label");
  sourceLabel.textContent = "Referência da evidência do enquadramento (ex.: ECF, registro da opção, parecer do contador)";
  const source = document.createElement("input");
  source.required = true; source.maxLength = 1000; source.autocomplete = "off";
  sourceLabel.append(source);
  const submit = document.createElement("button");
  submit.type = "submit"; submit.className = "primary";
  submit.textContent = "Declarar regime federal";
  const statusLine = document.createElement("p");
  statusLine.setAttribute("role", "status");
  statusLine.className = "form-error";
  form.append(heading, regimeLabel, startLabel, sourceLabel, submit, statusLine);
  /** @type {{fingerprint:string,key:string}|null} */
  let attempt = null;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const payload = {
      unit_id: selectedFiscalUnit,
      environment: selectedFiscalEnvironment,
      federal_income_tax_regime: regime.value,
      effective_from: start.value,
      source_reference: source.value.trim(),
    };
    const fingerprint = JSON.stringify(payload);
    if (!attempt || attempt.fingerprint !== fingerprint) {
      attempt = {fingerprint, key: crypto.randomUUID()};
    }
    submit.disabled = true;
    statusLine.textContent = "Registrando a declaração do regime federal...";
    try {
      await api("/v1/portal/operations/declareFederalRegime", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attempt.key},
        body: JSON.stringify(payload),
      });
      attempt = null;
      fiscalProfileCache.clear();
      await renderSurface("tax-reform");
    } catch (error) {
      statusLine.textContent = error instanceof Error
        ? error.message : "A declaração foi rejeitada. Verifique os dados e as permissões.";
      submit.disabled = false;
    }
  });
  section.append(form);
}

/** Native fiscal administration; no consumer CRM or commercial-order interface. */
function renderFiscalRegistry() {
  workspace.replaceChildren();
  const article = panel("Cadastros e revisões fiscais", "Governança fiscal • Homologação");
  const intro = document.createElement("p");
  intro.textContent = "Use a unidade fiscal habilitada. Deixe o vínculo externo vazio para um cadastro próprio do NFCore. Uma proposta não autoriza emissão.";
  const units = bootstrapState?.projection.fiscal_registry_units;
  if (!Array.isArray(units) || !units.length) {
    article.append(intro); workspace.append(article); return;
  }
  const form = document.createElement("form");
  form.className = "form-grid";
  /** @param {string} labelText @param {HTMLElement} control */
  const field = (labelText, control) => {
    const label = document.createElement("label");
    const span = document.createElement("span");
    span.textContent = labelText; label.append(span, control); form.append(label);
  };
  /** @param {HTMLSelectElement} select @param {string} value @param {string} label */
  const option = (select, value, label) => {
    const opt = document.createElement("option");
    opt.value = value; opt.textContent = label; select.append(opt);
  };
  const unit = document.createElement("select");
  for (const value of units) if (typeof value === "string") option(unit, value, value);
  const binding = document.createElement("input"); binding.autocomplete = "off";
  binding.placeholder = "Vazio para cadastro nativo";
  const kind = document.createElement("select");
  for (const [value, label] of [
    ["recipient", "Destinatário"], ["product", "Vínculo de produto"], ["service", "Perfil de serviço"],
    ["review", "Revisão de operação"], ["policy", "Política vigente"],
  ]) option(kind, value, label);
  const externalId = document.createElement("input"); externalId.required = true;
  externalId.autocomplete = "off"; externalId.pattern = "[A-Za-z0-9_-]{1,128}";
  const action = document.createElement("select"); option(action, "query", "Consultar");
  if (bootstrapState?.permissions.includes("configuration.write")) {
    option(action, "propose", "Registrar proposta");
  }
  if (bootstrapState?.role === "accountant") {
    option(action, "approve", "Aprovar"); option(action, "reject", "Rejeitar");
    option(action, "revoke", "Revogar");
  }
  const version = document.createElement("input"); version.type = "number";
  version.min = "0"; version.step = "1"; version.max = "2147483646";
  const evidence = document.createElement("input"); evidence.autocomplete = "off";
  evidence.pattern = "[A-Za-z0-9_-]{1,128}";
  const expiry = document.createElement("input"); expiry.type = "datetime-local";
  const facts = document.createElement("textarea"); facts.rows = 9;
  facts.autocomplete = "off"; facts.spellcheck = false;
  facts.placeholder = "Fatos fiscais no formato JSON do contrato v1. Não inclua credenciais.";
  const confirmation = document.createElement("input"); confirmation.type = "checkbox";
  field("Unidade fiscal", unit); field("ID do vínculo externo (opcional)", binding);
  field("Tipo de cadastro", kind); field("Identificador fiscal/comercial opaco", externalId);
  field("Ação", action); field("Versão (vazia para consulta atual; 0 para novo)", version);
  field("Referência de evidência fiscal (para decisão)", evidence);
  field("Validade da proposta ou decisão", expiry);
  field("Fatos fiscais estruturados — somente para proposta", facts);
  field("Confirmo a ação e os dados fiscais exibidos", confirmation);
  const submit = document.createElement("button"); submit.type = "submit";
  submit.textContent = "Executar ação fiscal"; form.append(submit);
  const status = document.createElement("p"); status.setAttribute("role", "status");
  const result = document.createElement("pre"); result.setAttribute("aria-label", "Resultado fiscal");
  article.append(intro, form, status, result); workspace.append(article);
  let retryBody = "", retryKey = "";
  const sync = () => {
    const query = action.value === "query";
    const propose = action.value === "propose";
    version.required = !query; expiry.disabled = query; expiry.required = !query;
    evidence.disabled = query || propose; evidence.required = !query && !propose;
    facts.disabled = !propose; facts.required = propose;
    confirmation.disabled = query; confirmation.required = !query;
    if (query) { confirmation.checked = false; }
  };
  action.addEventListener("change", sync); sync();
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const query = action.value === "query";
    if (!query && kind.value === "policy") {
      status.textContent = "Políticas são instaladas pela autoridade fiscal; aqui são somente consultadas."; return;
    }
    try {
      /** @type {Record<string, unknown>} */
      const request = {contract_version: "nfcore.sales-governance/v1",
        kind: kind.value, external_id: externalId.value.trim()};
      if (query) {
        if (version.value && version.value !== "0") request.version = Number(version.value);
      } else {
        request.expected_version = Number(version.value);
        request.action = action.value;
        request.expires_at = new Date(expiry.value).toISOString();
        request.evidence = action.value === "propose" ? null : evidence.value.trim();
        request.data = action.value === "propose" ? JSON.parse(facts.value) : null;
      }
      const body = JSON.stringify({unit_id: unit.value,
        binding_id: binding.value.trim() || null, request});
      if (retryBody !== body) { retryBody = body; retryKey = crypto.randomUUID(); }
      submit.disabled = true; status.textContent = "Consultando a autoridade fiscal...";
      const response = await api("/v1/portal/fiscal-registry/" + (query ? "query" : "change"), {
        method: "POST", headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": retryKey}, body,
      });
      result.textContent = JSON.stringify(response, null, 2);
      if (typeof response?.version === "number") version.value = String(response.version);
      if (typeof response?.expires_at === "string") {
        const end = new Date(response.expires_at);
        if (Number.isFinite(end.getTime())) {
          expiry.value = new Date(end.getTime() - end.getTimezoneOffset() * 60000)
            .toISOString().slice(0, 16);
        }
      }
      retryBody = ""; retryKey = ""; facts.value = ""; confirmation.checked = false;
      status.textContent = query ? "Consulta concluída." : "Alteração registrada. Nenhuma emissão realizada.";
    } catch (error) {
      result.textContent = "";
      status.textContent = error instanceof SyntaxError ? "JSON inválido. Confira os fatos fiscais." : errorMessage(error);
    } finally { submit.disabled = false; }
  });
}

/* ---------------- Emissões: abas por documento e seções municipais condicionais ---------------- */
const cajamarIbge = "3509205";
/** Seções exclusivas de Cajamar (somente quando o perfil da unidade é de Cajamar). */
const cajamarSectionIds = ["cajamar-cancellation-form", "cajamar-substitution-review-form",
  "reviewed-municipal-inspectCajamarNfseCancellation"];
/** @type {Map<string, Promise<Record<string, unknown>|null>>} */
const fiscalProfileCache = new Map();

/** @param {HTMLElement} element */
function childSet(element) { return new Set(Array.from(element.children)); }
/** @param {Set<Element>} after @param {Set<Element>} before */
function newChildren(after, before) { return Array.from(after).filter((node) => !before.has(node)); }

/** Perfil fiscal vigente da unidade, lido da mesma superfície da Reforma Tributária (sem rota nova).
 * @param {string} unit @param {string} environment @returns {Promise<Record<string, unknown>|null>} */
function fiscalProfileFor(unit, environment) {
  if (!unit) return Promise.resolve(null);
  const key = `${unit}|${environment}`;
  let pending = fiscalProfileCache.get(key);
  if (!pending) {
    pending = api(`/v1/portal/surfaces/tax-reform?${new URLSearchParams({unit_id: unit, environment, limit: "100", offset: "0"})}`)
      .then((response) => {
        const rows = Array.isArray(response?.rows) ? response.rows : [];
        const issuer = rows.find((/** @type {any} */ row) => row && row.record_type === "rtc_issuer");
        return issuer && issuer.status === "profile_effective" ? /** @type {Record<string, unknown>} */ (issuer) : null;
      })
      .catch(() => { fiscalProfileCache.delete(key); return null; });
    fiscalProfileCache.set(key, pending);
  }
  return pending;
}

/** Código IBGE do município do perfil vigente, ou null quando não há perfil legível.
 * @param {string} unit @param {string} environment */
async function fiscalProfileMunicipality(unit, environment) {
  const profile = await fiscalProfileFor(unit, environment);
  const code = profile?.municipality_ibge_code;
  return typeof code === "string" ? code : null;
}

function cajamarOperationsConfigured() {
  const operations = bootstrapState?.projection.configured_fiscal_operations;
  return Array.isArray(operations) && ["cancelCajamarNfse", "reviewCajamarSubstitution", "inspectCajamarNfseCancellation"]
    .some((operation) => operations.includes(operation));
}

/** @param {HTMLElement} article */
function removeCajamarSections(article) {
  for (const id of cajamarSectionIds) article.querySelector(`#${CSS.escape(id)}`)?.remove();
}

/** Aba de documento escolhida nesta aba do navegador. @type {"nfse"|"nfe"|"nfce"} */
let selectedDocumentTab = "nfse";
const documentTabs = /** @type {Array<["nfse"|"nfe"|"nfce", string, string]>} */ ([
  ["nfse", "NFS-e", "Serviços: preparação pelo canal municipal ou nacional da unidade e eventos da NFS-e."],
  ["nfe", "NF-e (55)", "Venda de mercadorias com destinatário identificado, modelo 55."],
  ["nfce", "NFC-e (65)", "Venda ao consumidor final no varejo, modelo 65."],
]);

/** Reorganiza a área de preparação de Emissões em três abas, sem alterar formulários ou payloads.
 * @param {HTMLElement} article @param {Element[]} saleNodes @param {Element[]} nfseNodes */
function appendIssuanceTabs(article, saleNodes, nfseNodes) {
  const area = document.createElement("section");
  area.className = "nf-doc-tabs"; area.id = "issuance-document-tabs";
  area.setAttribute("aria-label", "Preparação e emissão por tipo de documento");
  const list = document.createElement("div");
  list.className = "nf-tablist"; list.setAttribute("role", "tablist");
  list.setAttribute("aria-label", "Tipo de documento");
  const context = document.createElement("p");
  context.className = "nf-tab-context"; context.id = "issuance-tab-context";
  const panels = /** @type {Record<"nfse"|"sale", HTMLElement>} */ ({
    nfse: document.createElement("div"), sale: document.createElement("div"),
  });
  for (const [key, panelNode] of Object.entries(panels)) {
    panelNode.className = "nf-tabpanel"; panelNode.id = `issuance-panel-${key}`;
    panelNode.setAttribute("role", "tabpanel");
  }
  panels.nfse.append(...nfseNodes);
  panels.sale.append(...saleNodes);
  if (!nfseNodes.length) {
    panels.nfse.append(nfui()?.ui?.emptyState("Preparação de NFS-e indisponível neste escopo",
      "Exige perfil de proprietário ou administrador, permissão de emissão e ambiente de homologação.") || document.createElement("p"));
  }
  const saleForm = panels.sale.querySelector("#native-sale-preparation");
  const saleModel = saleForm?.querySelector("select[name=document_kind]");
  if (saleModel instanceof HTMLSelectElement && saleModel.parentElement) saleModel.parentElement.hidden = true;
  const saleEmpty = document.createElement("div");
  saleEmpty.append(nfui()?.ui?.emptyState("Preparação de NF-e e NFC-e indisponível neste escopo",
    "Exige permissão de emissão e ambiente de homologação.") || document.createElement("p"));
  if (!saleForm) panels.sale.append(saleEmpty);
  /** @type {HTMLButtonElement[]} */
  const buttons = [];
  /** @param {"nfse"|"nfe"|"nfce"} tab @param {boolean} focus */
  const select = (tab, focus) => {
    selectedDocumentTab = tab;
    for (const button of buttons) {
      const active = button.dataset.tab === tab;
      button.setAttribute("aria-selected", String(active));
      button.tabIndex = active ? 0 : -1;
      if (active && focus) button.focus();
    }
    const sale = tab !== "nfse";
    panels.nfse.hidden = sale; panels.sale.hidden = !sale;
    panels.sale.setAttribute("aria-labelledby", `issuance-tab-${tab === "nfse" ? "nfe" : tab}`);
    context.textContent = documentTabs.find(([id]) => id === tab)?.[2] || "";
    if (sale && saleModel instanceof HTMLSelectElement && saleModel.value !== tab) {
      saleModel.value = tab;
      saleModel.dispatchEvent(new Event("change"));
    }
  };
  for (const [tab, label] of documentTabs) {
    const button = document.createElement("button");
    button.type = "button"; button.className = "nf-tab"; button.id = `issuance-tab-${tab}`;
    button.dataset.tab = tab; button.textContent = label;
    button.setAttribute("role", "tab");
    button.setAttribute("aria-controls", tab === "nfse" ? panels.nfse.id : panels.sale.id);
    button.addEventListener("click", () => select(tab, false));
    button.addEventListener("keydown", (event) => {
      const index = documentTabs.findIndex(([id]) => id === tab);
      const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
      if (event.key === "Home" || event.key === "End" || step) {
        event.preventDefault();
        const next = event.key === "Home" ? 0 : event.key === "End" ? documentTabs.length - 1
          : (index + step + documentTabs.length) % documentTabs.length;
        select(documentTabs[next][0], true);
      }
    });
    buttons.push(button); list.append(button);
  }
  panels.nfse.setAttribute("aria-labelledby", "issuance-tab-nfse");
  area.append(list, context, panels.nfse, panels.sale);
  // As abas ficam no topo da área de trabalho, logo abaixo dos filtros de unidade e ambiente.
  const environmentFilter = article.querySelector("#fiscal-environment-filter")?.parentElement;
  const anchor = environmentFilter?.nextElementSibling;
  if (anchor) anchor.after(area); else article.append(area);
  select(selectedDocumentTab, false);
}

/** @param {string} viewId */
async function renderSurface(viewId) {
  const generation = ++surfaceGeneration;
  workspace.setAttribute("aria-busy", "false");
  if (currentView !== viewId) {
    fiscalPageOffset = 0;
    // Switching modules must reveal their tools, not preserve a scrolled hero.
    window.scrollTo({ top: 0, behavior: "instant" });
  }
  currentView = viewId;
  // Branding belongs to the overview; backend readiness remains visible everywhere.
  appShell.classList.toggle("is-operational-view", viewId !== "overview");
  const label = navigation.flatMap((group) => group.items).find(([id]) => id === viewId)?.[1] || viewId;
  title.textContent = label;
  const groupLabel = navigation.find((group) => group.items.some(([id]) => id === viewId))?.label || "";
  nfui()?.shell?.setRoute(viewId, groupLabel, label);
  document.querySelectorAll(".nav-button").forEach((element) => {
    const button = /** @type {HTMLElement} */ (element);
    if (button.dataset.view === viewId) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  if (viewId === "overview") {
    renderOverview();
    return;
  }
  if (viewId === "fiscal-economy") {
    renderEconomyCenter();
    return;
  }
  if (viewId === "webhook-egress") {
    workspace.replaceChildren();
    const egressPanel = panel(descriptions[viewId]);
    appendEgressReview(egressPanel); workspace.append(egressPanel); return;
  }
  if (viewId === "pricing-admin") {
    await renderPricingAdmin();
    return;
  }
  if (viewId === "commercial-release") {
    await renderCommercialRelease();
    return;
  }
  if (viewId === "checkout-admin") {
    await renderCheckoutAdmin();
    return;
  }
  if (viewId === "fiscal-registry") {
    renderFiscalRegistry();
    return;
  }
  if (viewId === "coverage") {
    workspace.replaceChildren();
    nfui()?.views?.coverage(workspace);
    return;
  }
  if (nfuiModuleViews.has(viewId)) {
    workspace.replaceChildren();
    const article = panel(descriptions[viewId] || label);
    if (!["core", "cognitive", "payroll"].includes(viewId)) appendFiscalFilters(article, viewId);
    workspace.append(article);
    await nfui()?.modules?.screen(viewId, {article, helpers: nfuiModuleHelpers(viewId, generation)});
    return;
  }
  workspace.replaceChildren();
  const article = panel(descriptions[viewId] || label);
  if (scopedViews.has(viewId)) appendFiscalFilters(article, viewId);
  const loading = document.createElement("p");
  loading.textContent = "Carregando dados autorizados...";
  loading.setAttribute("role", "status");
  workspace.setAttribute("aria-busy", "true");
  article.append(loading);
  workspace.append(article);
  try {
    const filters = scopedViews.has(viewId) ? `?${new URLSearchParams({
      ...(selectedFiscalUnit ? {unit_id: selectedFiscalUnit} : {}),
      environment: selectedFiscalEnvironment, limit: "100", offset: String(fiscalPageOffset),
    })}` : "";
    const response = await api(`/v1/portal/surfaces/${encodeURIComponent(viewId)}${filters}`);
    // A prior request cannot overwrite a newer navigation or unit selection.
    if (generation !== surfaceGeneration) return;
    const grid = document.createElement("div");
    grid.className = "grid-list";
    const rows = Array.isArray(response.rows) ? response.rows : [];
    if (!rows.length) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = scopedViews.has(viewId) ? "Nenhum registro nesta página do escopo autorizado." : "Nenhum registro disponível neste escopo autorizado.";
      grid.append(empty);
    } else if (viewId === "plans") {
      for (const row of rows) grid.append(planPriceRow(row));
    } else if (viewId === "billing") {
      for (const row of rows) grid.append(billingRow(row));
    } else if (viewId === "users") {
      for (const row of rows) grid.append(userRow(row));
    } else if (viewId === "onboarding") {
      for (const row of rows) {
        for (const [key, value] of Object.entries(row)) {
          if (key !== "available_surfaces") grid.append(projectionFieldRow(key, value));
        }
      }
    } else {
      for (const row of rows) {
        const entry = scopedViews.has(viewId) || viewId === "support"
          ? fiscalRowElement(row)
          : ["companies", "units", "environments", "audit", "usage"].includes(viewId)
            ? appendRecordDetails(rowElement(row), row)
            : rowElement(row);
        grid.append(entry);
      }
    }
    loading.remove();
    if (viewId === "tax-reform") {
      appendRtcIssuerSummary(article, rows);
      /** @type {Array<[string, Element[]]>} */
      const consultive = [];
      if (bootstrapState?.permissions.includes("audit.read")) {
        let before = childSet(article);
        const take = (/** @type {string} */ id) => { const after = childSet(article); consultive.push([id, newChildren(after, before)]); before = after; };
        appendOpportunityRadar(article); take("radar");
        appendQuarterlySimulation(article); take("simulator");
        appendAnnualRegimeComparison(article); take("comparator");
        appendAccountingReviewLookup(article); take("review");
        appendHistoricalAudit(article); take("audit60");
        if (bootstrapState?.role === "accountant") appendAccountingDossier(article);
      }
      appendConsultiveHighlights(article, rows, consultive);
    } else {
      article.append(grid);
    }
    syncFiscalOperationPermissions();
    nfui()?.views?.enhance(viewId, {article, anchor: grid.isConnected ? grid : null, rows, helpers: nfuiHelpers()});
    nfui()?.modules?.enhance(viewId, {article, anchor: grid.isConnected ? grid : null, rows, helpers: nfuiHelpers()});
    if (viewId === "support") {
      const notice = document.createElement("p"); notice.className = "empty-state";
      notice.textContent = "Esta página mostra configuração do escopo autorizado. Atendimento, SLA, incidentes e saúde operacional externa ainda não estão certificados. Não envie senha, token, certificado ou conteúdo fiscal em solicitações de suporte.";
      article.append(notice);
    }
    if (["billing", "plans", "usage"].includes(viewId)) {
      const notice = document.createElement("p");
      notice.className = "empty-state";
      notice.textContent = "Estado lido das autoridades comerciais canônicas do NFCore. Provedores externos permanecem adaptadores e não definem assinatura, plano, direitos de acesso ou uso.";
      article.append(notice);
    }
    if (configurationViews.has(viewId)) {
      const notice = document.createElement("p");
      notice.className = "form-error";
      notice.textContent = "Referência cadastrada não comprova segredo resolvido, entrega, homologação ou produção."
        + (viewId === "webhooks" ? " Webhooks exigem aprovação vigente da plataforma." : "");
      if (viewId === "certificates" || viewId === "providers") {
        // O caminho principal fica à vista; o formulário técnico vai para a configuração avançada.
        if (viewId === "certificates") appendA1UploadForm(article);
        appendAdvancedConfiguration(article, viewId, rows);
      } else appendCustomerConfiguration(article, viewId, rows);
      if (viewId === "integrations") appendErpCenter(article);
      if (viewId === "settings" && selectedFiscalUnit) appendFiscalSettingsPanel(article, selectedFiscalUnit, selectedFiscalEnvironment);
      article.append(notice);
    }
    if (viewId === "companies") appendClientHub(article);
    if (viewId === "onboarding" || viewId === "units") appendOnboardingControls(article);
    if (viewId === "units" && bootstrapState?.permissions.includes("payroll.manage")) appendPayroll(article);
    if (viewId === "documents") appendArchiveLookup(article);
    if (viewId === "users") appendUserAdministration(article, rows);
    if (viewId === "errors" || viewId === "reconciliation") appendCognitiveAdvisor(article, viewId);
    if (["inutilizations", "documents", "issuances", "reconciliation"].includes(viewId)) await appendFiscalRecovery(article);
    // O município do perfil fiscal da unidade decide se as seções de Cajamar existem nesta tela.
    // Só lê o perfil quando alguma operação de Cajamar está configurada (sem leitura extra nos demais casos).
    const profileMunicipality = (viewId === "issuances" || viewId === "reconciliation") && cajamarOperationsConfigured()
      ? await fiscalProfileMunicipality(selectedFiscalUnit, selectedFiscalEnvironment) : null;
    if (generation !== surfaceGeneration) return;
    const beforeSalePreparation = childSet(article);
    if (viewId === "issuances") appendNativeSalePreparation(article);
    const afterSalePreparation = childSet(article);
    if (viewId === "issuances") appendNativeNfsePreparation(article);
    if (viewId === "issuances") appendNationalNfseCancellation(article);
    if (viewId === "issuances") appendNationalNfseCancellationRecovery(article);
    if (generation !== surfaceGeneration) return;
    if (viewId === "issuances") await appendExtremaNfsePreparation(article);
    if (generation !== surfaceGeneration) return;
    if (viewId === "issuances") appendExtremaCancellation(article);
    if (viewId === "issuances") appendCajamarCancellation(article);
    if (viewId === "issuances") appendJundiaiFiscalEvent(article, "cancelJundiaiNfse");
    if (viewId === "issuances") appendJundiaiFiscalEvent(article, "substituteJundiaiNfse");
    if (viewId === "issuances") appendJundiaiFiscalEvent(article, "cancelGuarulhosNfse");
    if (viewId === "issuances") appendJundiaiFiscalEvent(article, "substituteGuarulhosNfse");
    if (viewId === "issuances") appendBarueriFiscalEvent(article, "cancelBarueriNfse");
    if (viewId === "issuances") appendBarueriFiscalEvent(article, "substituteBarueriNfse");
    if (viewId === "issuances" || viewId === "reconciliation") appendBarueriEventReconciliation(article);
    if (viewId === "issuances") {
      appendReviewedMunicipalWebAction(article, "cancelOsascoNfse");
      appendReviewedMunicipalWebAction(article, "substituteOsascoNfse");
      appendReviewedMunicipalWebAction(article, "cancelSantanaNfse");
      appendReviewedMunicipalWebAction(article, "substituteSantanaNfse");
    }
    if (viewId === "issuances" || viewId === "reconciliation") {
      appendReviewedMunicipalWebAction(article, "inspectCajamarNfseCancellation");
      appendReviewedMunicipalWebAction(article, "reconcileSantanaNfseCancellation");
      appendReviewedMunicipalWebAction(article, "reconcileSantanaNfseSubstitution");
      appendReviewedMunicipalWebAction(article, "reconcileJundiaiNfseCancellation");
      appendReviewedMunicipalWebAction(article, "reconcileGuarulhosNfseCancellation");
    }
    if (viewId === "issuances") appendExtremaSubstitution(article);
    if (viewId === "issuances") appendCajamarSubstitutionReview(article);
    if (viewId === "inutilizations") appendInutilizationForm(article);
    if (viewId === "issuances" || viewId === "reconciliation") {
      if (profileMunicipality !== cajamarIbge) removeCajamarSections(article);
    }
    if (viewId === "issuances") {
      const afterNfsePreparation = childSet(article);
      appendIssuanceTabs(article,
        newChildren(afterSalePreparation, beforeSalePreparation),
        newChildren(afterNfsePreparation, afterSalePreparation));
    }
    if (["documents", "issuances", "reconciliation"].includes(viewId)) appendFiscalActions(article);
    if (scopedViews.has(viewId) && viewId !== "capabilities") {
      const previous = document.createElement("button");
      previous.type = "button"; previous.textContent = "Página anterior"; previous.disabled = fiscalPageOffset === 0;
      previous.addEventListener("click", () => { fiscalPageOffset = Math.max(0, fiscalPageOffset - 100); void renderSurface(viewId); });
      const next = document.createElement("button");
      next.type = "button"; next.textContent = "Próxima página";
      next.addEventListener("click", () => { fiscalPageOffset += 100; void renderSurface(viewId); });
      next.disabled = fiscalPageOffset >= 10000;
      article.append(previous, next);
    }
  } catch (error) {
    if (generation !== surfaceGeneration) return;
    loading.textContent = error instanceof Error ? error.message : "Falha ao carregar superfície";
    loading.className = "form-error";
    loading.setAttribute("role", "alert");
    const retry = document.createElement("button"); retry.type = "button";
    retry.textContent = "Tentar carregar novamente";
    retry.addEventListener("click", () => void renderSurface(viewId));
    article.append(retry);
  } finally {
    if (generation === surfaceGeneration) workspace.setAttribute("aria-busy", "false");
  }
}

/* ---------------- Configuração avançada (Certificados e Provedores) ---------------- */
/** O formulário técnico continua disponível, recolhido num bloco opcional.
 * @param {HTMLElement} article @param {string} viewId @param {Record<string, unknown>[]} rows */
function appendAdvancedConfiguration(article, viewId, rows) {
  const details = document.createElement("details");
  details.className = "nf-advanced"; details.id = "advanced-configuration";
  const summary = document.createElement("summary");
  summary.textContent = viewId === "providers" ? "Configuração avançada (edição manual de vínculos)" : "Configuração avançada (opcional)";
  const hint = document.createElement("p");
  hint.className = "form-hint";
  hint.textContent = viewId === "providers"
    ? "Edição campo a campo do vínculo de provedor. Para um cliente novo, o assistente em Empresas gera os vínculos a partir do perfil fiscal."
    : "Referência governada de certificado, CSC ou credencial do provedor (versão, identificador, tipo e provedor). O envio do arquivo A1 acima não depende deste bloco.";
  details.append(summary, hint);
  appendCustomerConfiguration(details, viewId, rows);
  if (!details.querySelector("form")) return;
  if (viewId === "providers") {
    const shortcut = document.createElement("button");
    shortcut.type = "button"; shortcut.className = "ghost"; shortcut.id = "providers-open-client-hub";
    shortcut.textContent = "Gerar vínculos pelo assistente em Empresas";
    shortcut.addEventListener("click", () => openClientHub("existing", 3));
    article.append(shortcut);
  }
  article.append(details);
}

/* ---------------- Reforma Tributária: módulos consultivos em destaque ---------------- */
const consultiveModules = /** @type {Array<[string, string, string]>} */ ([
  ["simulator", "Simulador", "Lucro Presumido e Lucro Real por trimestre de 2026."],
  ["comparator", "Comparador 2026", "Simples Nacional, Lucro Presumido e Lucro Real lado a lado."],
  ["radar", "Radar de Oportunidades", "Benefícios e programas aplicáveis à competência."],
  ["audit60", "Auditoria 60 meses", "Indícios de pagamento indevido nos últimos 60 meses."],
]);

/** @param {HTMLElement} article @param {Record<string, unknown>[]} rows @param {Array<[string, Element[]]>} modules */
function appendConsultiveHighlights(article, rows, modules) {
  const issuer = rows.find((row) => row.record_type === "rtc_issuer");
  if (!issuer || issuer.status !== "profile_effective") return;
  const box = document.createElement("section");
  box.className = "nf-consultive"; box.id = "rtc-consultive-modules";
  box.setAttribute("aria-label", "Módulos consultivos da Reforma Tributária");
  const head = document.createElement("div"); head.className = "nf-consultive-head";
  const heading = document.createElement("div");
  const title = document.createElement("h3"); title.textContent = "Perfil fiscal cadastrado: módulos consultivos liberados";
  const note = document.createElement("p"); note.className = "form-hint";
  note.textContent = "Resultados consultivos, sem apuração oficial nem opção fiscal. Os dados cadastrais da empresa ficam em Empresas.";
  heading.append(title, note);
  const edit = document.createElement("button");
  edit.type = "button"; edit.className = "ghost"; edit.id = "rtc-edit-company";
  edit.textContent = "Editar dados cadastrais em Empresas";
  edit.addEventListener("click", () => openClientHub("existing", 1));
  head.append(heading, edit);
  box.append(head);
  const tiles = document.createElement("div"); tiles.className = "nf-consultive-grid";
  for (const [id, label, description] of consultiveModules) {
    const nodes = modules.find(([key]) => key === id)?.[1] || [];
    const target = nodes.find((node) => node instanceof HTMLElement);
    if (!(target instanceof HTMLElement)) continue;
    target.id = `rtc-module-${id}`;
    target.classList.add("nf-consultive-target");
    const tile = document.createElement("button");
    tile.type = "button"; tile.className = "nf-consultive-tile"; tile.dataset.module = id;
    const name = document.createElement("strong"); name.textContent = label;
    const text = document.createElement("span"); text.textContent = description;
    tile.append(name, text);
    tile.addEventListener("click", () => {
      target.scrollIntoView({behavior: "smooth", block: "start"});
      const field = target.querySelector("input, select, button");
      if (field instanceof HTMLElement) field.focus({preventScroll: true});
    });
    tiles.append(tile);
  }
  if (tiles.childElementCount) box.append(tiles);
  const overview = article.querySelector(".rtc-overview");
  if (overview) overview.before(box); else article.append(box);
}

/* ---------------- Empresas: hub "+ Novo Cliente / Empresa" ----------------
 * Orquestra, em sequência, comandos que o portal já usa (onboardUnit, registerFiscalProfile,
 * upload do A1, configureProviders) e leituras existentes. Nenhuma rota nova. */
/** @typedef {{step:number, mode:"new"|"existing", unit:string, cnpj:string, keys:Record<string,string>}} ClientWizardState */
/** @type {ClientWizardState|null} */
let clientWizard = null;
/** Aviso único exibido em Empresas depois que uma troca de escopo fechou o assistente. */
let clientWizardClosedNotice = "";
const clientWizardSteps = ["Dados e perfil fiscal", "Certificado A1", "Documentos e provedores", "Prontidão"];

function canCreateUnit() {
  const stage = bootstrapState?.projection.onboarding_stage;
  return typeof stage === "string" && ["unit_setup_required", "basic_setup_complete"].includes(stage)
    && bootstrapState?.permissions.includes("configuration.write") === true
    && bootstrapState?.projection.unit_scope === "all";
}

/** Contratos de provedor que o servidor aceita em homologação (mesmos identificadores do backend).
 * Fora destes casos o assistente não inventa provedor: a edição manual fica em Provedores. */
const saleProviders = /** @type {Record<string, Record<string, string>>} */ ({
  nfe: {SP: "sefaz-sp-homologacao-nfe4", MG: "sefaz-mg-homologacao-nfe4"},
  nfce: {SP: "sefaz-sp-homologacao-nfce4", MG: "sefaz-mg-homologacao-nfce4"},
});
const municipalNfseProviders = /** @type {Record<string, [string, string]>} */ ({
  "3125101": ["webiss-extrema-mg-homologation", "WebISS de Extrema"],
  "3170107": ["webiss-uberaba-mg-homologation", "WebISS de Uberaba"],
  "3525904": ["jundiai-giss-v2-homologation", "GISS de Jundiaí"],
  "3518800": ["guarulhos-giss-v2-homologation", "GISS de Guarulhos"],
  "3547304": ["santana-simpliss-v1-homologation", "SimplISS de Santana de Parnaíba"],
  "3534401": ["osasco-rtc-homologation", "Prefeitura de Osasco"],
  "3505708": ["barueri-pmb004-homologation", "Prefeitura de Barueri"],
  "3509205": ["cajamar-geisweb-homologation", "GeisWeb de Cajamar"],
});
const nationalNfseProvider = "nfse-nacional-producao-restrita";
const providerOperationLabels = /** @type {Record<string, string>} */ ({
  authorize: "Autorização", query: "Consulta", cancel: "Cancelamento", inutilize: "Inutilização", status: "Situação do serviço",
});
const providerOperations = /** @type {Record<string, string[]>} */ ({
  nfse: ["authorize", "query", "cancel"],
  nfe: ["authorize", "query", "cancel", "inutilize", "status"],
  nfce: ["authorize", "query", "cancel", "inutilize", "status"],
});

/** @param {"nfse"|"nfe"|"nfce"} kind @param {Record<string, unknown>|null} profile
 * @returns {{provider:string, label:string}|{provider:null, reason:string}} */
function providerPlanFor(kind, profile) {
  if (!profile) return {provider: null, reason: "Cadastre o perfil fiscal na etapa 1."};
  const state = String(profile.state_code || "");
  const ibge = String(profile.municipality_ibge_code || "");
  if (kind === "nfse") {
    if (["1", "2", "4"].includes(String(profile.crt))) {
      return {provider: nationalNfseProvider, label: "NFS-e Nacional (produção restrita), para Simples Nacional e MEI"};
    }
    const municipal = municipalNfseProviders[ibge];
    return municipal ? {provider: municipal[0], label: municipal[1]}
      : {provider: null, reason: "Sem contrato municipal automático para este município e regime. Use a configuração avançada em Provedores."};
  }
  const provider = saleProviders[kind]?.[state];
  return provider ? {provider, label: `SEFAZ ${state} (homologação, modelo ${kind === "nfe" ? "55" : "65"})`}
    : {provider: null, reason: `Sem contrato de ${kind === "nfe" ? "NF-e" : "NFC-e"} para a UF ${state || "não informada"}; hoje o servidor cobre SP e MG.`};
}

/** Recarrega a sessão sem trocar a tela aberta (após cadastrar unidade). */
async function reloadBootstrapQuietly() {
  /** @type {BootstrapState} */
  const state = await api("/v1/portal/bootstrap");
  bootstrapState = state;
  authorityContext.textContent = `${state.tenant_id} · ${shown(state.role)}`;
  renderProductionBanner();
  buildNavigation();
  document.querySelectorAll(".nav-button").forEach((element) => {
    const button = /** @type {HTMLElement} */ (element);
    if (button.dataset.view === currentView) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  normalizeFiscalScope();
  syncGlobalScope();
}

/** @param {"new"|"existing"} mode @param {number} step */
function openClientHub(mode, step) {
  const unit = mode === "existing" ? selectedFiscalUnit : "";
  clientWizard = {step: mode === "existing" && unit ? step : 1, mode, unit, cnpj: "", keys: {}};
  if (unit) setFiscalScope(unit, "homologation", {render: false});
  void renderSurface("companies");
}

/** @param {HTMLElement} article */
function appendClientHub(article) {
  if (!bootstrapState?.permissions.includes("configuration.write")) return;
  const hub = document.createElement("section");
  hub.className = "nf-client-hub"; hub.id = "client-hub";
  hub.setAttribute("aria-label", "Cadastro guiado de clientes");
  const head = document.createElement("div"); head.className = "nf-client-hub-head";
  const copy = document.createElement("div");
  const title = document.createElement("h3"); title.textContent = "Clientes e empresas";
  const note = document.createElement("p"); note.className = "form-hint";
  note.textContent = "Cadastre um CNPJ em quatro etapas: dados e perfil fiscal, certificado A1, documentos e provedores, prontidão. Tudo em homologação.";
  copy.append(title, note);
  const actions = document.createElement("div"); actions.className = "nf-client-hub-actions";
  const create = document.createElement("button");
  create.type = "button"; create.className = "primary"; create.id = "client-hub-new";
  create.append(scopeIcon("plus"), document.createTextNode(" Novo Cliente / Empresa"));
  create.addEventListener("click", () => openClientHub(canCreateUnit() ? "new" : "existing", 1));
  actions.append(create);
  if (authorizedFiscalUnits().length) {
    const review = document.createElement("button");
    review.type = "button"; review.className = "ghost"; review.id = "client-hub-review";
    review.textContent = "Revisar cliente selecionado";
    review.addEventListener("click", () => openClientHub("existing", 1));
    actions.append(review);
  }
  head.append(copy, actions);
  hub.append(head);
  if (clientWizardClosedNotice && !clientWizard) {
    const closed = document.createElement("p");
    closed.className = "form-hint"; closed.id = "client-wizard-closed"; closed.setAttribute("role", "status");
    closed.textContent = clientWizardClosedNotice;
    hub.append(closed);
  }
  clientWizardClosedNotice = "";
  if (clientWizard) hub.append(renderClientWizard());
  const header = article.querySelector(".panel-header");
  if (header) header.after(hub); else article.prepend(hub);
}

/** @returns {HTMLElement} */
function renderClientWizard() {
  const state = /** @type {ClientWizardState} */ (clientWizard);
  const box = document.createElement("div");
  box.className = "nf-wizard"; box.id = "client-wizard";
  const steps = document.createElement("ol"); steps.className = "nf-wizard-steps";
  clientWizardSteps.forEach((label, index) => {
    const number = index + 1;
    const item = document.createElement("li");
    item.className = number < state.step ? "is-done" : number === state.step ? "is-current" : "is-todo";
    if (number === state.step) item.setAttribute("aria-current", "step");
    const mark = document.createElement("span"); mark.className = "nf-wizard-mark"; mark.setAttribute("aria-hidden", "true");
    if (number < state.step) mark.append(scopeIcon("check")); else mark.textContent = String(number);
    const caption = document.createElement("span"); caption.textContent = `Etapa ${number} — ${label}`;
    item.append(mark, caption);
    steps.append(item);
  });
  const body = document.createElement("div"); body.className = "nf-wizard-body";
  body.setAttribute("role", "region"); body.setAttribute("aria-live", "polite");
  body.setAttribute("aria-label", `Etapa ${state.step}: ${clientWizardSteps[state.step - 1]}`);
  box.append(steps, body);
  const close = document.createElement("button");
  close.type = "button"; close.className = "ghost nf-wizard-close"; close.textContent = "Fechar assistente";
  close.addEventListener("click", () => { clientWizard = null; void renderSurface("companies"); });
  box.append(close);
  if (state.step === 1) void wizardStepProfile(body, state);
  else if (state.step === 2) void wizardStepCertificate(body, state);
  else if (state.step === 3) void wizardStepProviders(body, state);
  else void wizardStepReadiness(body, state);
  return box;
}

/** @param {number} step */
function goToWizardStep(step) {
  if (!clientWizard) return;
  clientWizard.step = step;
  void renderSurface("companies");
}

/** @param {HTMLElement} body @param {Array<[string, string, ()=>void]>} buttons */
function wizardNavigation(body, buttons) {
  const bar = document.createElement("div"); bar.className = "nf-wizard-nav";
  for (const [label, kind, action] of buttons) {
    const button = document.createElement("button");
    button.type = "button"; button.className = kind; button.textContent = label;
    button.addEventListener("click", action);
    bar.append(button);
  }
  body.append(bar);
}

/** Configuração fiscal self-service da unidade: padrões de NFS-e (ISS) e CSC da NFC-e.
 * O CSC nunca volta em texto claro: a leitura traz só o identificador e o final mascarado.
 * @param {HTMLElement} container @param {string} unit @param {string} environment */
function appendFiscalSettingsPanel(container, unit, environment) {
  const permissions = bootstrapState?.permissions || [];
  if (!unit || !permissions.includes("configuration.write")) return;
  const section = document.createElement("section");
  section.className = "panel-form nf-fiscal-settings"; section.id = "fiscal-settings-panel";
  const heading = document.createElement("h3");
  heading.textContent = "Configuração fiscal da unidade";
  const hint = document.createElement("p"); hint.className = "form-hint";
  hint.textContent = `Unidade ${unit} · ${environment === "production" ? "produção" : "homologação"}. `
    + "Os padrões de NFS-e só preenchem o formulário de preparação; cada nota continua revisada por você antes de transmitir.";
  const status = document.createElement("p"); status.id = "fiscal-settings-status"; status.setAttribute("role", "status");
  status.textContent = "Lendo a configuração fiscal salva...";
  section.append(heading, hint, status);
  container.append(section);
  /** @type {Record<string,string>} */
  const keys = {};
  /** @param {string} operation @param {number} expectedVersion @param {Record<string, unknown>} values */
  const save = async (operation, expectedVersion, values) => {
    const body = JSON.stringify({unit_id: unit, environment, expected_version: expectedVersion, values});
    const key = keys[`${operation}:${body}`] ||= crypto.randomUUID();
    return api(`/v1/portal/operations/${operation}`, {
      method: "POST", headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": key}, body,
    });
  };
  const load = async () => {
    /** @type {Record<string, any>} */
    let settings;
    try {
      settings = await api(`/v1/portal/fiscal-settings?${new URLSearchParams({unit_id: unit, environment})}`);
    } catch (error) {
      if (!section.isConnected) return;
      status.textContent = `Configuração fiscal indisponível: ${errorMessage(error)}`;
      return;
    }
    if (!section.isConnected) return;
    section.querySelectorAll("form").forEach((item) => item.remove());
    const nfse = /** @type {Record<string, unknown>} */ (settings?.nfse || {});
    const nfce = /** @type {Record<string, unknown>} */ (settings?.nfce || {});
    status.textContent = settings?.vault_available === false
      ? "O cofre de configuração fiscal ainda não está ativo neste servidor. Os valores não podem ser salvos."
      : "";
    section.append(nfseForm(nfse), nfceForm(nfce));
  };
  /** @param {Record<string, unknown>} nfse */
  const nfseForm = (nfse) => {
    const form = document.createElement("form"); form.id = "fiscal-settings-nfse"; form.className = "panel-form";
    const title = document.createElement("h4"); title.textContent = "NFS-e — padrões de ISS e serviço";
    const version = Number(nfse.version || 0);
    const current = document.createElement("p"); current.className = "form-hint"; current.id = "fiscal-settings-nfse-current";
    current.textContent = nfse.configured
      ? `Salvo na versão ${version}: ISS ${text(nfse.iss_rate)}%, cTribNac ${text(nfse.national_taxation_code)}, ${nfse.iss_withheld ? "ISS retido" : "ISS não retido"}.`
      : "Ainda não configurado nesta unidade e ambiente.";
    form.append(title, current);
    /** @type {Array<[string, string, string, string, boolean]>} */
    const specs = [
      ["iss_rate", "Alíquota de ISS (%) — entre 2 e 5", "[0-9](\\.[0-9]{1,2})?", text(nfse.iss_rate || ""), true],
      ["national_taxation_code", "Código de tributação nacional padrão — cTribNac (6 dígitos)", "[0-9]{6}", text(nfse.national_taxation_code || ""), true],
      ["municipal_service_code", "Código municipal de serviço (opcional)", "", text(nfse.municipal_service_code || ""), false],
    ];
    /** @type {Record<string, HTMLInputElement>} */
    const inputs = {};
    for (const [name, labelText, pattern, value, required] of specs) {
      const label = document.createElement("label"); label.textContent = labelText;
      const input = document.createElement("input");
      input.type = "text"; input.name = name; input.id = "fiscal-settings-" + name.replaceAll("_", "-");
      if (pattern) input.pattern = pattern;
      input.required = required; input.autocomplete = "off"; input.maxLength = 64;
      input.value = value === "—" ? "" : value;
      label.append(input); form.append(label); inputs[name] = input;
    }
    const withheldLabel = document.createElement("label"); withheldLabel.textContent = "Retenção do ISS padrão";
    const withheld = document.createElement("select"); withheld.name = "iss_withheld"; withheld.id = "fiscal-settings-iss-withheld"; withheld.required = true;
    for (const [value, caption] of [["", "Selecione"], ["false", "ISS não retido"], ["true", "ISS retido pelo tomador"]]) {
      const option = document.createElement("option"); option.value = value; option.textContent = caption; withheld.append(option);
    }
    if (nfse.configured) withheld.value = nfse.iss_withheld ? "true" : "false";
    withheldLabel.append(withheld); form.append(withheldLabel);
    const submit = document.createElement("button"); submit.type = "submit"; submit.className = "primary";
    submit.textContent = "Salvar padrões de NFS-e";
    const result = document.createElement("p"); result.id = "fiscal-settings-nfse-result"; result.setAttribute("role", "status");
    form.append(submit, result);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      submit.disabled = true; result.textContent = "Salvando padrões de NFS-e...";
      try {
        const saved = await save("configureNfseDefaults", version, {
          iss_rate: inputs.iss_rate.value.trim(),
          national_taxation_code: inputs.national_taxation_code.value.trim(),
          municipal_service_code: inputs.municipal_service_code.value.trim(),
          iss_withheld: withheld.value === "true",
        });
        result.textContent = `Padrões de NFS-e salvos (versão ${Number(saved?.version || version + 1)}).`;
        await load();
        const after = document.getElementById("fiscal-settings-status");
        if (after) after.textContent = result.textContent;
      } catch (error) {
        result.textContent = errorMessage(error);
        submit.disabled = false;
      }
    });
    return form;
  };
  /** @param {Record<string, unknown>} nfce */
  const nfceForm = (nfce) => {
    const form = document.createElement("form"); form.id = "fiscal-settings-nfce"; form.className = "panel-form";
    const title = document.createElement("h4"); title.textContent = "NFC-e — CSC (código de segurança do contribuinte)";
    const version = Number(nfce.version || 0);
    const current = document.createElement("p"); current.className = "form-hint"; current.id = "fiscal-settings-nfce-current";
    current.textContent = nfce.csc_configured
      ? `CSC salvo na versão ${version}: identificador ${text(nfce.csc_id)}, ${text(nfce.csc_masked)}. O valor completo não é exibido; para trocar, informe o novo CSC.`
      : "Nenhum CSC salvo nesta unidade e ambiente.";
    form.append(title, current);
    const canManage = permissions.includes("certificate.manage");
    const idLabel = document.createElement("label"); idLabel.textContent = "Identificador do CSC — idToken (até 6 dígitos)";
    const cscId = document.createElement("input");
    cscId.type = "text"; cscId.name = "csc_id"; cscId.id = "fiscal-settings-csc-id"; cscId.pattern = "[0-9]{1,6}";
    cscId.required = true; cscId.autocomplete = "off"; cscId.maxLength = 6; cscId.inputMode = "numeric";
    idLabel.append(cscId);
    const cscLabel = document.createElement("label"); cscLabel.textContent = "CSC (16 a 36 letras ou números)";
    const csc = document.createElement("input");
    // Campo de segredo: nunca preenchido com o valor salvo e limpo logo após o envio.
    csc.type = "password"; csc.name = "csc"; csc.id = "fiscal-settings-csc"; csc.pattern = "[A-Za-z0-9]{16,36}";
    csc.required = true; csc.autocomplete = "new-password"; csc.maxLength = 36; csc.spellcheck = false;
    cscLabel.append(csc);
    const submit = document.createElement("button"); submit.type = "submit"; submit.className = "primary";
    submit.textContent = nfce.csc_configured ? "Substituir CSC" : "Salvar CSC";
    const result = document.createElement("p"); result.id = "fiscal-settings-nfce-result"; result.setAttribute("role", "status");
    if (!canManage) {
      cscId.disabled = true; csc.disabled = true; submit.disabled = true;
      result.textContent = "Salvar o CSC exige a permissão de gestão de certificados.";
    }
    form.append(idLabel, cscLabel, submit, result);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      submit.disabled = true; result.textContent = "Selando o CSC no cofre...";
      const values = {csc_id: cscId.value.trim(), csc: csc.value.trim()};
      csc.value = "";
      try {
        const saved = await save("configureNfceCsc", version, values);
        const message = `CSC salvo (versão ${Number(saved?.version || version + 1)}): ${text(saved?.csc_masked)}.`;
        await load();
        const after = document.getElementById("fiscal-settings-status");
        if (after) after.textContent = message;
      } catch (error) {
        result.textContent = errorMessage(error);
        submit.disabled = false;
      }
    });
    return form;
  };
  void load();
}

/** Lê os padrões de NFS-e salvos para preencher o formulário de preparação (somente sugestão).
 * @param {string} unit @param {string} environment @returns {Promise<Record<string, unknown>|null>} */
async function nfseDefaultsFor(unit, environment) {
  try {
    const settings = await api(`/v1/portal/fiscal-settings?${new URLSearchParams({unit_id: unit, environment})}`);
    const nfse = settings?.nfse;
    return nfse && typeof nfse === "object" && nfse.configured === true ? /** @type {Record<string, unknown>} */ (nfse) : null;
  } catch { return null; }
}

/** @param {string} title @param {string} [hint] */
function wizardHeading(title, hint) {
  const wrap = document.createElement("div");
  const h = document.createElement("h4"); h.textContent = title; wrap.append(h);
  if (hint) { const p = document.createElement("p"); p.className = "form-hint"; p.textContent = hint; wrap.append(p); }
  return wrap;
}

/** @param {string} unit */
function unitHasHomologation(unit) {
  return authorizedFiscalUnits().some((item) => item.unit_id === unit && item.environments.includes("homologation"));
}

/** Etapa 1 — cria a unidade em homologação (ou escolhe uma existente) e registra o perfil fiscal.
 * @param {HTMLElement} body @param {ClientWizardState} state */
async function wizardStepProfile(body, state) {
  if (!state.unit) {
    if (state.mode === "new") {
      body.append(wizardHeading("Nova unidade em homologação", "Código interno e nome que a contabilidade usa para este cliente. A unidade nasce só em homologação."));
      const form = document.createElement("form"); form.className = "panel-form"; form.id = "client-wizard-unit";
      const code = configurationInput(form, "wizard_unit_id", "Código da unidade (ex.: cliente-001)", "text");
      code.pattern = "[A-Za-z0-9][A-Za-z0-9._-]{0,63}"; code.maxLength = 64;
      const name = configurationInput(form, "wizard_display_name", "Nome do cliente / unidade", "text");
      name.maxLength = 160; name.autocomplete = "organization";
      const submit = document.createElement("button"); submit.type = "submit"; submit.className = "primary";
      submit.textContent = "Criar unidade em homologação";
      const status = document.createElement("p"); status.setAttribute("role", "status"); status.className = "form-error";
      form.append(submit, status);
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!form.reportValidity()) return;
        const payload = {unit_id: code.value.trim(), display_name: name.value.trim()};
        const fingerprint = JSON.stringify(payload);
        const key = state.keys[`unit:${fingerprint}`] ||= crypto.randomUUID();
        submit.disabled = true; status.textContent = "Cadastrando a unidade...";
        try {
          await api("/v1/portal/operations/onboardUnit", {
            method: "POST", headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": key}, body: fingerprint,
          });
          await reloadBootstrapQuietly();
          if (!unitHasHomologation(payload.unit_id)) throw new Error("A unidade foi registrada, mas ainda não aparece com homologação nesta sessão. Recarregue a página.");
          state.unit = payload.unit_id;
          setFiscalScope(payload.unit_id, "homologation", {render: false});
          void renderSurface("companies");
        } catch (error) {
          status.textContent = errorMessage(error); submit.disabled = false;
        }
      });
      body.append(form);
      if (authorizedFiscalUnits().length) {
        wizardNavigation(body, [["Usar uma unidade já cadastrada", "ghost", () => { state.mode = "existing"; void renderSurface("companies"); }]]);
      }
      return;
    }
    body.append(wizardHeading("Unidade já cadastrada", "Escolha a unidade do cliente para revisar o perfil, o A1 e os vínculos."));
    const label = document.createElement("label"); label.textContent = "Unidade";
    const select = document.createElement("select"); select.id = "client-wizard-existing-unit";
    for (const unit of authorizedFiscalUnits()) {
      const option = document.createElement("option"); option.value = unit.unit_id; option.textContent = unit.display_name;
      select.append(option);
    }
    select.value = selectedFiscalUnit;
    label.append(select); body.append(label);
    wizardNavigation(body, [
      ["Usar esta unidade", "primary", () => {
        if (!unitHasHomologation(select.value)) return;
        state.unit = select.value;
        setFiscalScope(select.value, "homologation", {render: false});
        void renderSurface("companies");
      }],
      ...(canCreateUnit() ? /** @type {Array<[string,string,()=>void]>} */ ([["Criar unidade nova", "ghost", () => { state.mode = "new"; void renderSurface("companies"); }]]) : []),
    ]);
    return;
  }
  if (!unitHasHomologation(state.unit)) {
    body.append(wizardHeading("Homologação indisponível", "Esta unidade não tem o ambiente de homologação habilitado. O assistente só opera em homologação."));
    return;
  }
  setFiscalScope(state.unit, "homologation", {render: false});
  const loading = document.createElement("p"); loading.setAttribute("role", "status");
  loading.textContent = "Lendo o perfil fiscal da unidade...";
  body.append(loading);
  const profile = await fiscalProfileFor(state.unit, "homologation");
  if (!body.isConnected) return;
  loading.remove();
  if (!profile) {
    body.append(wizardHeading("Dados e perfil fiscal", "CNPJ, razão social, CNAE, inscrições, endereço e CRT do emitente. O CNPJ segue para o certificado A1 na etapa 2."));
    appendRtcProfileRegistration(body, {onRegistered: (payload) => {
      state.cnpj = String(payload.cnpj || "");
      state.step = 2;
      void renderSurface("companies");
    }});
    if (!body.querySelector("form")) body.append(wizardHeading("Sem permissão para cadastrar o perfil", "O cadastro do perfil fiscal exige permissão de configuração."));
    return;
  }
  const rawCnpj = profile.cnpj;
  const apiCnpj = typeof rawCnpj === "string" && /^[0-9A-Z]{14}$/.test(rawCnpj) ? rawCnpj : "";
  if (apiCnpj) state.cnpj = apiCnpj;
  body.append(wizardHeading("Perfil fiscal vigente", apiCnpj
    ? "Lido da fonte fiscal canônica, com o CNPJ do emitente. O CNPJ segue para o certificado A1 na etapa 2."
    : "Lido da fonte fiscal canônica. Este servidor não devolve o CNPJ; informe-o abaixo para conferir o A1."));
  /** @type {Record<string,string>} */
  const crtLabels = {"1": "Simples Nacional", "2": "Simples com sublimite", "3": "Regime normal (Lucro Presumido ou Lucro Real)", "4": "MEI"};
  const grid = document.createElement("div"); grid.className = "grid-list";
  grid.append(
    ...(apiCnpj ? [rowElement({item: "CNPJ do emitente", value: apiCnpj})] : []),
    rowElement({item: "Razão social", value: profile.legal_name}),
    rowElement({item: "CRT", value: crtLabels[String(profile.crt)] || "Não reconhecido"}),
    rowElement({item: "CNAE principal", value: profile.primary_cnae}),
    rowElement({item: "UF / Município IBGE", value: `${profile.state_code || "—"} / ${profile.municipality_ibge_code || "—"}`}),
    rowElement({item: "Versão do perfil", value: profile.profile_version}),
  );
  body.append(grid);
  /** @type {HTMLInputElement|null} */
  let cnpj = null;
  if (!apiCnpj) {
    const cnpjLabel = document.createElement("label"); cnpjLabel.textContent = "CNPJ do emitente (14 dígitos)";
    const input = document.createElement("input"); input.id = "client-wizard-cnpj"; input.inputMode = "numeric";
    input.pattern = "[0-9]{14}"; input.maxLength = 14; input.value = state.cnpj; input.autocomplete = "off";
    input.addEventListener("input", () => { state.cnpj = input.value.trim(); });
    cnpjLabel.append(input); body.append(cnpjLabel);
    cnpj = input;
  }
  if (bootstrapState?.permissions.includes("configuration.write") && ["owner", "admin"].includes(String(bootstrapState?.role))
      && Number.isInteger(Number(profile.profile_version))) {
    if (profileEditable(profile)) {
      const editBox = document.createElement("details"); editBox.className = "nf-advanced"; editBox.id = "client-wizard-profile-edit";
      const editSummary = document.createElement("summary"); editSummary.textContent = "Editar cadastro do emitente (cria nova versão do perfil)";
      editBox.append(editSummary);
      appendProfileEdit(editBox, profile, () => renderSurface("companies"));
      body.append(editBox);
    } else {
      const crtBox = document.createElement("details"); crtBox.className = "nf-advanced";
      const crtSummary = document.createElement("summary"); crtSummary.textContent = "Alterar CRT (cria nova versão do perfil)";
      crtBox.append(crtSummary);
      appendCrtChange(crtBox, String(profile.crt), Number(profile.profile_version), () => renderSurface("companies"));
      const limits = document.createElement("p"); limits.className = "form-hint";
      limits.textContent = "Este servidor ainda não devolve os demais campos do perfil; o regime federal é declarado em Reforma Tributária.";
      crtBox.append(limits);
      body.append(crtBox);
    }
  }
  wizardNavigation(body, [["Continuar para o certificado A1", "primary", () => {
    if (cnpj) {
      if (cnpj.value && !cnpj.checkValidity()) { cnpj.reportValidity(); return; }
      state.cnpj = cnpj.value.trim();
    }
    goToWizardStep(2);
  }]]);
}

/** Etapa 2 — A1 (.pfx/.p12) no cofre da unidade, com o CNPJ herdado da etapa 1.
 * @param {HTMLElement} body @param {ClientWizardState} state */
async function wizardStepCertificate(body, state) {
  setFiscalScope(state.unit, "homologation", {render: false});
  body.append(wizardHeading("Certificado A1", "Arquivo .pfx ou .p12 e a senha, enviados só por HTTPS para o cofre criptografado desta unidade."));
  if (!bootstrapState?.permissions.includes("certificate.manage")) {
    body.append(wizardHeading("Sem permissão para certificados", "O envio do A1 exige a permissão de gestão de certificados."));
  } else {
    appendA1UploadForm(body, {issuerCnpj: state.cnpj, onStored: (_evidence, cnpj) => {
      state.cnpj = cnpj;
      const next = body.querySelector("#client-wizard-next");
      if (next) next.textContent = "Continuar para documentos";
    }});
  }
  wizardNavigation(body, [
    ["Voltar", "ghost", () => goToWizardStep(1)],
    ["Continuar sem confirmar o A1", "primary", () => goToWizardStep(3)],
  ]);
  const next = body.querySelector(".nf-wizard-nav .primary");
  if (next) next.id = "client-wizard-next";
}

/** Vínculos de provedor já gravados na unidade (sem segredo).
 * @param {string} unit */
async function providerRows(unit) {
  const response = await api(`/v1/portal/surfaces/providers?${new URLSearchParams({unit_id: unit, environment: "homologation", limit: "100", offset: "0"})}`);
  return /** @type {Record<string, unknown>[]} */ ((Array.isArray(response?.rows) ? response.rows : []).filter((/** @type {any} */ row) => row && row.record_type === "providers"));
}

/** Etapa 3 — documentos marcados viram vínculos de provedor pelos contratos que o servidor aceita.
 * @param {HTMLElement} body @param {ClientWizardState} state */
async function wizardStepProviders(body, state) {
  setFiscalScope(state.unit, "homologation", {render: false});
  body.append(wizardHeading("Documentos e provedores", "Marque o que este cliente emite. O NFCore grava os vínculos de provedor em homologação para cada operação aplicável."));
  const profile = await fiscalProfileFor(state.unit, "homologation");
  if (!body.isConnected) return;
  const configured = bootstrapState?.projection.customer_configuration_operations;
  const allowed = bootstrapState?.permissions.includes("integration.manage") === true
    && Array.isArray(configured) && configured.includes("configureProviders");
  const form = document.createElement("form"); form.className = "panel-form"; form.id = "client-wizard-documents";
  /** @type {Array<[HTMLInputElement, "nfse"|"nfe"|"nfce", string|null]>} */
  const choices = [];
  for (const [kind, label] of /** @type {Array<["nfse"|"nfe"|"nfce", string]>} */ ([["nfse", "NFS-e"], ["nfe", "NF-e (55)"], ["nfce", "NFC-e (65)"]])) {
    const plan = providerPlanFor(kind, profile);
    const row = document.createElement("label"); row.className = "nf-check-row";
    const box = document.createElement("input"); box.type = "checkbox"; box.name = `wizard_${kind}`; box.id = `client-wizard-doc-${kind}`;
    box.disabled = !allowed || !plan.provider;
    const caption = document.createElement("span");
    const strong = document.createElement("strong"); strong.textContent = label;
    const detail = document.createElement("small");
    detail.textContent = plan.provider ? `Provedor: ${"label" in plan ? plan.label : ""} · operações: ${providerOperations[kind].map((item) => providerOperationLabels[item] || item).join(", ")}` : ("reason" in plan ? plan.reason : "");
    caption.append(strong, detail);
    row.append(box, caption); form.append(row);
    choices.push([box, kind, plan.provider]);
  }
  const submit = document.createElement("button"); submit.type = "submit"; submit.className = "primary";
  submit.textContent = "Gerar vínculos em homologação"; submit.disabled = !allowed;
  const results = document.createElement("ul"); results.className = "nf-wizard-results"; results.id = "client-wizard-provider-results";
  const status = document.createElement("p"); status.setAttribute("role", "status");
  if (!allowed) status.textContent = "Gerar vínculos exige a permissão de integrações e o comando de configuração de provedores no servidor.";
  form.append(submit, status, results);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const selected = choices.filter(([box, , provider]) => box.checked && provider);
    if (!selected.length || !profile) { status.textContent = "Marque ao menos um documento com contrato disponível."; return; }
    submit.disabled = true; results.replaceChildren(); status.textContent = "Gravando vínculos de provedor...";
    try {
      const existing = await providerRows(state.unit);
      let created = 0, updated = 0, kept = 0, failed = 0;
      for (const [, kind, provider] of selected) {
        for (const operation of providerOperations[kind]) {
          // O identificador do vínculo é único em todo o servidor: unidade + documento + operação + sufixo estável.
          const bindingKey = `bind:${state.unit}:${kind}:${operation}`;
          const bindingId = state.keys[bindingKey] ||= `${state.unit.toLowerCase().replace(/[^a-z0-9._-]/g, "-").slice(0, 48)}-${kind}-${operation}-${crypto.randomUUID().slice(0, 8)}`;
          const values = {
            binding_id: bindingId, document_kind: kind,
            state_code: String(profile.state_code || ""), municipality_ibge_code: String(profile.municipality_ibge_code || ""),
            operation, provider_id: String(provider), enabled: true,
          };
          const item = document.createElement("li");
          const same = existing.find((row) => row.document_kind === kind && row.operation === operation
            && row.state_code === values.state_code && String(row.municipality_ibge_code || "") === values.municipality_ibge_code);
          const clash = !same && existing.find((row) => row.binding_id === values.binding_id);
          if (clash) {
            failed += 1;
            item.textContent = `${shown(kind)} · ${providerOperationLabels[operation]}: identificador já usado por outro vínculo; ajuste em Provedores.`;
            results.append(item); continue;
          }
          if (same && text(same.provider_id) === String(provider) && same.enabled === true) {
            kept += 1;
            item.textContent = `${shown(kind)} · ${providerOperationLabels[operation]}: já vinculado a ${text(same.provider_id)} (versão ${Number(same.version || 0)}); mantido.`;
            results.append(item); continue;
          }
          // Vínculo existente com outro provedor (ex.: perfil mudou de regime) ou desligado:
          // atualiza o MESMO vínculo, com a versão lida agora (o servidor recusa versão desatualizada).
          const expectedVersion = same ? Number(same.version || 0) : 0;
          if (same) values.binding_id = text(same.binding_id);
          const payload = {unit_id: state.unit, environment: "homologation", expected_version: expectedVersion, values};
          const fingerprint = JSON.stringify(payload);
          const key = state.keys[`provider:${fingerprint}`] ||= crypto.randomUUID();
          try {
            const saved = await api("/v1/portal/operations/configureProviders", {
              method: "POST", headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": key}, body: fingerprint,
            });
            const savedVersion = Number(saved?.version || expectedVersion + 1);
            if (same) {
              updated += 1;
              item.textContent = `${shown(kind)} · ${providerOperationLabels[operation]}: vínculo atualizado de ${text(same.provider_id)} para ${provider} (versão ${savedVersion}).`;
            } else {
              created += 1;
              item.textContent = `${shown(kind)} · ${providerOperationLabels[operation]}: vínculo gravado com ${provider}.`;
            }
          } catch (error) {
            failed += 1;
            item.textContent = `${shown(kind)} · ${providerOperationLabels[operation]}: não gravado (${errorMessage(error)}). Ajuste na configuração avançada de Provedores.`;
          }
          results.append(item);
        }
      }
      status.textContent = `${created} vínculo(s) gravado(s), ${updated} atualizado(s), ${kept} já existente(s), ${failed} com falha. Vínculo gravado não comprova homologação.`;
    } catch (error) {
      status.textContent = errorMessage(error);
    } finally { submit.disabled = !allowed; }
  });
  body.append(form);
  appendFiscalSettingsPanel(body, state.unit, "homologation");
  wizardNavigation(body, [
    ["Voltar", "ghost", () => goToWizardStep(2)],
    ["Configuração avançada em Provedores", "ghost", () => { setFiscalScope(state.unit, "homologation", {render: false}); void renderSurface("providers"); }],
    ["Continuar para prontidão", "primary", () => goToWizardStep(4)],
  ]);
}

/** Etapa 4 — checklist consolidado, lido das superfícies existentes.
 * @param {HTMLElement} body @param {ClientWizardState} state */
async function wizardStepReadiness(body, state) {
  setFiscalScope(state.unit, "homologation", {render: false});
  body.append(wizardHeading("Prontidão do cliente", "Estado lido agora do servidor. Pronto para homologação não libera produção."));
  const holder = document.createElement("div"); holder.id = "client-wizard-readiness";
  holder.append(document.createTextNode("Conferindo unidade, perfil, A1, vínculos e capacidades..."));
  body.append(holder);
  wizardNavigation(body, [
    ["Voltar", "ghost", () => goToWizardStep(3)],
    ["Ir para Emissões com esta unidade", "primary", () => {
      setFiscalScope(state.unit, "homologation", {render: false});
      clientWizard = null;
      void renderSurface("issuances");
    }],
  ]);
  const goButton = body.querySelector(".nf-wizard-nav .primary");
  if (goButton) goButton.id = "client-wizard-go-issuances";
  /** @type {{title:string, text:string, state:"success"|"warning"|"neutral"}[]} */
  const items = [];
  const unit = authorizedFiscalUnits().find((item) => item.unit_id === state.unit);
  items.push({title: "Unidade", text: unit ? `${unit.display_name} com homologação habilitada.` : "Unidade fora do escopo desta sessão.", state: unit && unitHasHomologation(state.unit) ? "success" : "warning"});
  const profile = await fiscalProfileFor(state.unit, "homologation");
  items.push({title: "Perfil fiscal", text: profile ? `${text(profile.legal_name)} · versão ${text(profile.profile_version)}.` : "Perfil fiscal vigente não encontrado.", state: profile ? "success" : "warning"});
  if (/^[0-9]{14}$/.test(state.cnpj) && bootstrapState?.permissions.includes("certificate.manage")) {
    try {
      const evidence = await api(`/v1/portal/certificates/a1/status?${new URLSearchParams({unit_id: state.unit, environment: "homologation", issuer_cnpj: state.cnpj})}`);
      items.push({title: "Certificado A1", text: evidence.status === "stored" ? `Recuperável no cofre, válido até ${displayField("expires_at", evidence.expires_at)}.` : "Nenhum A1 deste CNPJ no cofre da unidade.", state: evidence.status === "stored" ? "success" : "warning"});
    } catch (error) {
      items.push({title: "Certificado A1", text: `Não foi possível conferir o cofre (${errorMessage(error)}).`, state: "warning"});
    }
  } else {
    items.push({title: "Certificado A1", text: "Informe o CNPJ na etapa 1 para conferir o cofre.", state: "neutral"});
  }
  try {
    const rows = await providerRows(state.unit);
    const enabled = rows.filter((row) => row.enabled === true);
    const kinds = Array.from(new Set(enabled.map((row) => shown(row.document_kind))));
    items.push({title: "Vínculos de provedor", text: enabled.length ? `${enabled.length} habilitado(s): ${kinds.join(", ")}.` : "Nenhum vínculo habilitado.", state: enabled.length ? "success" : "warning"});
  } catch (error) {
    items.push({title: "Vínculos de provedor", text: `Leitura indisponível (${errorMessage(error)}).`, state: "warning"});
  }
  if (bootstrapState?.projection.capability_readiness_configured === false) {
    items.push({title: "Capacidades", text: "A autoridade de capacidades não está configurada neste servidor.", state: "warning"});
  } else {
    try {
      const response = await api(`/v1/portal/surfaces/capabilities?${new URLSearchParams({unit_id: state.unit, environment: "homologation", limit: "100", offset: "0"})}`);
      const rows = /** @type {Record<string, unknown>[]} */ (Array.isArray(response?.rows) ? response.rows : []);
      const ready = rows.filter((row) => /ready|approved/i.test(String(row.readiness ?? row.status ?? "")));
      const detail = rows.map((row) => `${shown(row.document_kind)}: ${shown(row.readiness ?? row.status)}`).join("; ");
      items.push({title: "Capacidades", text: rows.length ? `${ready.length} de ${rows.length} prontas para homologação (${detail}).` : "Nenhuma capacidade declarada para esta unidade.", state: rows.length && ready.length === rows.length ? "success" : "warning"});
    } catch (error) {
      items.push({title: "Capacidades", text: `Leitura indisponível (${errorMessage(error)}).`, state: "warning"});
    }
  }
  if (!holder.isConnected) return;
  holder.replaceChildren(nfui()?.ui?.checklist(items) || document.createElement("ul"));
}

/** @param {HTMLElement} article */
function appendErpCenter(article) {
  const area = document.createElement("section");
  area.className = "erp-center";
  const title = document.createElement("h3"); title.textContent = "Central de integrações";
  const guide = document.createElement("p");
  guide.textContent = "Vincule a unidade fiscal, conecte a empresa e revise as situações antes de sincronizar. A autorização acontece no provedor. Não cole senhas ou chaves no Portal.";
  const status = document.createElement("p"); status.setAttribute("role", "status");
  const filters = document.createElement("div"); filters.className = "erp-filters";
  const cards = document.createElement("div"); cards.className = "erp-cards";
  area.append(title, guide, status, filters, cards); article.append(area);
  const unit = selectedFiscalUnit || authorizedFiscalUnits()[0]?.unit_id;
  if (!unit || selectedFiscalEnvironment !== "homologation") {
    status.textContent = "Selecione uma unidade em homologação para acessar os conectores.";
    if (!unit && selectedFiscalEnvironment === "homologation") appendBlingReview(article);
    return;
  }
  status.textContent = "Conferindo contratos de integração…";
  void (async () => {
    try {
      const result = await api("/v1/portal/integrations/catalog?" + new URLSearchParams({unit_id: unit}));
      if (!Array.isArray(result.rows) || !result.rows.length) throw new Error();
      /** @type {Array<{name:string,version:string,kind:string,capabilities:string[]}>} */
      const rows = result.rows;
      /** @param {string} kind */
      function show(kind) {
        cards.replaceChildren();
        for (const control of filters.querySelectorAll("button")) {
          control.setAttribute("aria-pressed", String(control.dataset.kind === kind));
        }
        for (const row of rows.filter(item => item.kind === kind)) {
          const card = document.createElement("section");
          const heading = document.createElement("h4");
          heading.textContent = row.name + " · " + row.version;
          const detail = document.createElement("p"); detail.textContent = row.capabilities.join(" · ");
          const state = document.createElement("small");
          state.textContent = kind === "file" ? "Exige modelo aprovado e revisão contábil" : "Simulação interna · sem acesso externo";
          card.append(heading, detail, state); cards.append(card);
        }
        status.textContent = "Contratos disponíveis para consulta. A lista não indica conexão ativa.";
      }
      for (const [key, label] of [["sandbox","Conectores em teste"],["file","Arquivos contábeis"]]) {
        const control = document.createElement("button"); control.type = "button";
        control.dataset.kind = key; control.textContent = label;
        control.addEventListener("click", () => show(key)); filters.append(control);
      }
      show("sandbox");
    } catch {
      filters.replaceChildren(); cards.replaceChildren();
      status.textContent = "Não foi possível validar o catálogo. Nenhuma conexão foi presumida.";
    }
  })();
  appendBlingReview(article);
}

/**
 * Operational Bling dashboard using the authenticated portal authority.
 * @param {HTMLElement} article
 * @param {(installationId: string, orderId: number) => void} onReview
 */
function appendBlingOperationsPanel(article, onReview) {
  const panel = document.createElement("section"); panel.className = "bling-operations";
  const heading = document.createElement("h3"); heading.textContent = "Centro de Operações Bling";
  const summary = document.createElement("p"); summary.className = "empty-state";
  summary.textContent = "Consultando instalações da unidade autorizada...";
  summary.setAttribute("role", "status");
  const setup = document.createElement("div"); setup.className = "bling-setup";
  const setupTitle = document.createElement("h4");
  setupTitle.textContent = "Conectar empresa Bling";
  const bindingLabel = document.createElement("label");
  bindingLabel.textContent = "Vínculo fiscal Bling da unidade";
  const bindingSelect = document.createElement("select");
  bindingSelect.setAttribute("aria-label", "Vínculo fiscal Bling da unidade");
  bindingLabel.append(bindingSelect);
  const companyLabel = document.createElement("label");
  companyLabel.textContent = "ID da empresa no Bling";
  const companyInput = document.createElement("input");
  companyInput.type = "text"; companyInput.maxLength = 96;
  companyInput.required = true; companyLabel.append(companyInput);
  const createBinding = document.createElement("button");
  createBinding.type = "button"; createBinding.textContent = "Criar vínculo fiscal Bling";
  const addInstallation = document.createElement("button");
  addInstallation.type = "button"; addInstallation.textContent = "Cadastrar empresa Bling";
  const oauthConnect = document.createElement("button");
  oauthConnect.type = "button"; oauthConnect.textContent = "Conectar / reautorizar no Bling";
  const webhookLabel = document.createElement("label");
  webhookLabel.textContent = "URL do webhook Bling (cadastrar no aplicativo do provedor)";
  const webhookUrl = document.createElement("input");
  webhookUrl.type = "url"; webhookUrl.readOnly = true;
  webhookUrl.setAttribute("aria-label", "URL do webhook Bling");
  webhookLabel.append(webhookUrl);
  const mappingLabel = document.createElement("label");
  mappingLabel.textContent = "ID da situação autorizada no Bling";
  const authorizedStatus = document.createElement("input");
  authorizedStatus.type = "number"; authorizedStatus.min = "1"; authorizedStatus.step = "1";
  mappingLabel.append(authorizedStatus);
  const rejectedLabel = document.createElement("label");
  rejectedLabel.textContent = "ID da situação rejeitada no Bling";
  const rejectedStatus = document.createElement("input");
  rejectedStatus.type = "number"; rejectedStatus.min = "1"; rejectedStatus.step = "1";
  rejectedLabel.append(rejectedStatus);
  const policy = document.createElement("p"); policy.setAttribute("role","status");
  const mappingSave = document.createElement("button");
  mappingSave.type = "button"; mappingSave.textContent = "Salvar mapeamento de situações";
  const setupMessage = document.createElement("p"); setupMessage.setAttribute("role", "status");
  if (new URLSearchParams(window.location.search).get("bling") === "connected") {
    setupMessage.textContent = "Autorização do Bling recebida. Confira a situação da conexão da instalação.";
    const location = new URL(window.location.href);
    location.searchParams.delete("bling");
    window.history.replaceState({}, "", `${location.pathname}${location.search}${location.hash}`);
  }
  setup.append(setupTitle, bindingLabel, createBinding, companyLabel, addInstallation, oauthConnect,
    webhookLabel, mappingLabel, rejectedLabel, policy, mappingSave, setupMessage);
  const controls = document.createElement("div"); controls.className = "bling-operations-controls";
  const installationLabel = document.createElement("label");
  installationLabel.textContent = "Instalação Bling vinculada à unidade";
  const installation = document.createElement("select");
  installation.setAttribute("aria-label", "Instalação Bling vinculada à unidade");
  installationLabel.append(installation); controls.append(installationLabel);
  const refresh = document.createElement("button"); refresh.type = "button";
  refresh.textContent = "Atualizar fila";
  controls.append(refresh);
  const metrics = document.createElement("p"); metrics.setAttribute("role", "status");
  const list = document.createElement("div"); list.className = "bling-operations-queue";
  const jobs = document.createElement("div"); jobs.className = "bling-operations-jobs";
  const provider = document.createElement("div"); provider.className = "bling-provider-recovery";
  panel.append(heading, summary, setup, controls, metrics, list, jobs, provider); article.prepend(panel);
  let active = "";
  /** @type {string | null} */
  let cursor = null;
  /** @type {string | null} */
  let next = null;
  /** @type {string | null} */
  let providerCursor = null;
  let selectionEpoch = 0;
  let generation = 0;
  let connected = false;
  const canMutate = bootstrapState?.permissions?.includes("document.issue") === true;

  // Invalidate outstanding queue reads and remove stale or empty operational panels.
  function clearOperationalProjection() {
    authorizedStatus.value = ""; rejectedStatus.value = ""; policy.textContent = "";
    selectionEpoch++; generation++; active = ""; connected = false; cursor = null; next = null; providerCursor = null;
    installation.replaceChildren(); webhookUrl.value = ""; metrics.textContent = "";
    list.replaceChildren(); jobs.replaceChildren(); provider.replaceChildren();
    controls.hidden = true; oauthConnect.disabled = true; mappingSave.disabled = true;
  }

  /** @param {HTMLElement} box @param {string} value */
  const notice = (box, value) => {
    box.replaceChildren();
    const line = document.createElement("p"); line.textContent = value;
    line.setAttribute("role", "status"); box.append(line);
  };
  /** @param {string} path @param {Record<string, unknown>} body */
  const callMutation = async (path, body) => {
    return api(path, {method: "POST", headers: {"X-CSRF-Token": csrfToken()}, body: JSON.stringify(body)});
  };
  const requestId = () => {
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") return crypto.randomUUID();
    return `bling-operator-${Date.now()}-${Math.random().toString(36).slice(2)}`;
  };
  /**
   * @param {string} label
   * @param {(element: HTMLButtonElement) => void | Promise<void>} action
   * @param {boolean} [disabled]
   */
  const button = (label, action, disabled = false) => {
    const element = document.createElement("button");
    element.type = "button"; element.textContent = label; element.disabled = disabled;
    element.addEventListener("click", () => { void action(element); });
    return element;
  };

  async function loadQueue(current = cursor, jobOffset = 0) {
    if (!active) return;
    const currentGeneration = ++generation;
    const prefix = `/v1/portal/integrations/bling/installations/${encodeURIComponent(active)}`;
    notice(list, "Carregando fila operacional...");
    jobs.replaceChildren(); metrics.textContent = "";
    try {
      const [page, health, jobPage] = await Promise.all([
        api(`${prefix}/orders?limit=25${current ? `&cursor=${encodeURIComponent(current)}` : ""}`),
        api(`${prefix}/metrics`),
        api(`${prefix}/jobs?limit=25&offset=${jobOffset}`),
      ]);
      if (generation !== currentGeneration) return;
      cursor = current; next = page.next_cursor || null;
      const pageRows = Array.isArray(page.rows) ? page.rows : [];
      list.replaceChildren();
      const title = document.createElement("h4");
      title.textContent = "Fila fiscal Bling"; list.append(title);
      if (!pageRows.length) notice(list, "Nenhum pedido capturado nesta instalação.");
      for (const row of pageRows) {
        const entry = document.createElement("article"); entry.className = "surface-row bling-operation-row";
        const title = document.createElement("strong");
        title.textContent = `Pedido #${row.order_id} · ${row.state}`;
        const detail = document.createElement("p");
        detail.textContent = `Revisão: ${row.review_required ? "necessária" : "não pendente"} · Documento: ${row.document_id || "não preparado"}`;
        entry.append(title, detail, button("Revisar pedido", () => onReview(active, row.order_id)));
        if (row.retryable && connected && canMutate) {
          entry.append(button("Reprocessar retorno ao Bling", async (element) => {
            element.disabled = true;
            try {
              await callMutation(`${prefix}/orders/${row.order_id}/retry-status`, {request_id: requestId()});
              await loadQueue();
            } catch (error) {
              detail.textContent = error instanceof Error ? error.message : "Reprocessamento bloqueado";
              element.disabled = false;
            }
          }));
        }
        list.append(entry);
      }
      const pages = document.createElement("div"); pages.className = "bling-operations-pages";
      pages.append(
        button("Primeira página", () => loadQueue(null), !cursor),
        button("Próxima página de pedidos", () => loadQueue(next), !next),
      );
      list.append(pages);
      const orderStates = Object.entries(health.order_states || {}).map(([state, count]) => `${state}: ${count}`).join(" · ");
      metrics.textContent = `Visão amostral (${health.sample_limit} registros por consulta)${health.partial ? " · há mais páginas" : ""}: ${orderStates || "sem pedidos"}.`;
      jobs.replaceChildren();
      const jobTitle = document.createElement("h4"); jobTitle.textContent = "Processamento e falhas";
      jobs.append(jobTitle);
      const jobRows = Array.isArray(jobPage.rows) ? jobPage.rows : [];
      if (!jobRows.length) notice(jobs, "Nenhum processamento registrado nesta instalação.");
      for (const job of jobRows) {
        const line = document.createElement("p");
        line.textContent = `${job.operation} · ${job.status} · tentativas ${job.attempt_count}`;
        const available = Date.parse(job.available_at);
        if (Number.isFinite(available)) line.append(" · Disponível em " + new Date(available).toLocaleString("pt-BR"));
        jobs.append(line);
      }
      if (jobOffset) jobs.append(button("Início do histórico", () => loadQueue(current, 0)));
      if (Number.isSafeInteger(jobPage.next_offset) && jobPage.next_offset > jobOffset && jobPage.next_offset <= 10000) {
        jobs.append(button("Mais registros do histórico", () => loadQueue(current, jobPage.next_offset)));
      }
      if (health.has_dead_letter) {
        const alert = document.createElement("p"); alert.className = "form-error";
        alert.setAttribute("role", "alert");
        alert.textContent = "Há eventos em falha definitiva. Revise as causas antes de qualquer reprocessamento.";
        jobs.prepend(alert);
      }
    } catch (error) {
      if (generation === currentGeneration) notice(list, error instanceof Error ? error.message : "Fila indisponível");
    }
  }

  async function discoverProvider(currentCursor = providerCursor) {
    if (!active || !connected) return;
    const prefix = `/v1/portal/integrations/bling/installations/${encodeURIComponent(active)}`;
    const epoch = selectionEpoch;
    notice(provider, "Consultando página no Bling...");
    try {
      const page = await api(`${prefix}/provider-orders?limit=5${currentCursor ? `&cursor=${encodeURIComponent(currentCursor)}` : ""}`);
      if (epoch !== selectionEpoch) return;
      providerCursor = currentCursor;
      provider.replaceChildren();
      const h = document.createElement("h4"); h.textContent = "Pedidos ausentes — recuperação controlada"; provider.append(h);
      for (const row of Array.isArray(page.rows) ? page.rows : []) {
        const line = document.createElement("div"); line.className = "bling-operation-row";
        const detail = document.createElement("span");
        detail.textContent = `Pedido #${row.order_id}: ${row.recorded ? "já capturado" : "ausente no NFCore"}`;
        line.append(detail);
        if (!row.recorded && canMutate) line.append(button("Recuperar para revisão", async (element) => {
          element.disabled = true;
          try {
            await callMutation(`${prefix}/orders/${row.order_id}/recover`, {request_id: requestId()});
            if (epoch !== selectionEpoch) return;
            await loadQueue(null);
            if (epoch === selectionEpoch) onReview(active, row.order_id);
          } catch (error) {
            detail.textContent = error instanceof Error ? error.message : "Recuperação bloqueada";
            element.disabled = false;
          }
        }));
        provider.append(line);
      }
      provider.append(button("Próxima página no Bling", () => discoverProvider(page.next_cursor), !page.next_cursor));
    } catch (error) {
      if (epoch !== selectionEpoch) return;
      notice(provider, error instanceof Error ? error.message : "Consulta ao Bling indisponível");
    }
  }

  /** @param {string} [preferred] */
  async function loadInstallations(preferred = "") {
    const epoch = selectionEpoch;
    const data = await api(`/v1/portal/integrations/bling/installations/available?unit_id=${encodeURIComponent(unitId)}`);
    /** @type {Array<{installation_id: string, state: string, revision: number, company_id: string, mapping?: {authorized:number,rejected:number}}> } */
    const records = Array.isArray(data.rows) ? data.rows : [];
    if (selectionEpoch !== epoch) return;
    installation.replaceChildren();
    for (const item of records) {
      const option = document.createElement("option");
      option.value = item.installation_id;
      option.dataset.state = item.state;
      option.dataset.revision = String(item.revision);
      if (item.mapping && Number.isSafeInteger(item.mapping.authorized) && Number.isSafeInteger(item.mapping.rejected)) {
        option.dataset.authorized = String(item.mapping.authorized);
        option.dataset.rejected = String(item.mapping.rejected);
      }
      option.textContent = `Empresa ${item.company_id} · ${item.state}`;
      installation.append(option);
    }
    if (!records.length) {
      clearOperationalProjection();
      summary.textContent = "Nenhuma empresa Bling cadastrada. Selecione o vínculo fiscal e cadastre a empresa para conectar.";
      return;
    }
    controls.hidden = false;
    if (preferred && records.some((item) => item.installation_id === preferred)) {
      installation.value = preferred;
    }
    installation.dispatchEvent(new Event("change"));
  }
  createBinding.addEventListener("click", () => { void (async () => {
    createBinding.disabled = true;
    setupMessage.textContent = "Criando vínculo no escopo da unidade autorizada...";
    try {
      const created = await callMutation("/v1/portal/integrations/bling/bindings", {unit_id: unitId});
      const bindings = await api(
        `/v1/portal/integrations/bling/bindings/available?unit_id=${encodeURIComponent(unitId)}`,
      );
      bindingSelect.replaceChildren();
      for (const binding of Array.isArray(bindings.rows) ? bindings.rows : []) {
        const option = document.createElement("option");
        option.value = binding.binding_id;
        option.textContent = `Vínculo fiscal ${binding.binding_id}`;
        bindingSelect.append(option);
      }
      bindingSelect.value = created.binding_id;
      addInstallation.disabled = !bindingSelect.value;
      setupMessage.textContent = "Vínculo fiscal criado no escopo desta unidade.";
    } catch (error) {
      setupMessage.textContent = error instanceof Error ? error.message : "Criação bloqueada";
    } finally {
      createBinding.disabled = false;
    }
  })(); });
  addInstallation.addEventListener("click", () => { void (async () => {
    if (!bindingSelect.value || !companyInput.value.trim()) {
      setupMessage.textContent = "Selecione um vínculo fiscal e informe o ID da empresa.";
      return;
    }
    addInstallation.disabled = true; setupMessage.textContent = "Cadastrando empresa...";
    try {
      const created = await callMutation("/v1/portal/integrations/bling/installations", {
        binding_id: bindingSelect.value, company_id: companyInput.value.trim(),
      });
      await loadInstallations(created.installation_id);
      setupMessage.textContent = "Empresa cadastrada. Conecte a conta Bling para autorizar os pedidos.";
    } catch (error) {
      setupMessage.textContent = error instanceof Error ? error.message : "Cadastro bloqueado";
    } finally {
      addInstallation.disabled = false;
    }
  })(); });
  oauthConnect.addEventListener("click", () => { void (async () => {
    if (!active) return;
    const epoch = selectionEpoch;
    oauthConnect.disabled = true;
    setupMessage.textContent = "Preparando autorização segura no Bling...";
    try {
      const result = await callMutation(
        `/v1/portal/integrations/bling/installations/${encodeURIComponent(active)}/connect`, {},
      );
      const target = new URL(result.authorization_url);
      if (target.origin !== "https://www.bling.com.br"
        || target.pathname !== "/Api/v3/oauth/authorize") {
        throw new Error("Destino OAuth não autorizado");
      }
      setupMessage.textContent = "Após autorizar no Bling, retorne às Integrações e atualize a lista.";
      if (selectionEpoch === epoch && article.isConnected) window.location.assign(target.href);
    } catch (error) {
      setupMessage.textContent = error instanceof Error ? error.message : "Autorização indisponível";
      oauthConnect.disabled = false;
    }
  })(); });
  mappingSave.addEventListener("click", () => { void (async () => {
    if (!active || !connected) return;
    const authorized = Number(authorizedStatus.value);
    const rejected = Number(rejectedStatus.value);
    const revision = Number(installation.selectedOptions[0]?.dataset.revision);
    if (!Number.isSafeInteger(authorized) || authorized <= 0
      || !Number.isSafeInteger(rejected) || rejected <= 0 || authorized === rejected
      || !Number.isSafeInteger(revision) || revision < 1) {
      setupMessage.textContent = "Informe dois IDs de situação válidos e diferentes.";
      return;
    }
    const epoch = selectionEpoch;
    const target = active;
    mappingSave.disabled = true;
    try {
      await callMutation(
        `/v1/portal/integrations/bling/installations/${encodeURIComponent(active)}/status-mapping`,
        {authorized_status_id: authorized, rejected_status_id: rejected, expected_revision: revision},
      );
      if (epoch !== selectionEpoch) return;
      await loadInstallations(target);
      if (active !== target) return;
      setupMessage.textContent = "Mapeamento salvo na instalação autorizada.";
    } catch (error) {
      setupMessage.textContent = error instanceof Error ? error.message : "Mapeamento bloqueado";
    } finally {
      mappingSave.disabled = !connected;
    }
  })(); });

  installation.addEventListener("change", () => {
    selectionEpoch++; active = installation.value;
    onReview(active, 0);
    webhookUrl.value = active
      ? `${window.location.origin}/webhooks/bling/installations/${encodeURIComponent(active)}`
      : "";
    const selected = installation.selectedOptions[0];
    connected = selected?.dataset.state === "connected";
    authorizedStatus.value = selected?.dataset.authorized || "";
    rejectedStatus.value = selected?.dataset.rejected || "";
    setupMessage.textContent = "";
    metrics.textContent = ""; jobs.replaceChildren(); list.replaceChildren();
    policy.textContent = !connected ? "Conecte a empresa antes de revisar as situações."
      : authorizedStatus.value && rejectedStatus.value
        ? `Revisão ${selected.dataset.revision} · Autorizada ${authorizedStatus.value} · Rejeitada ${rejectedStatus.value}`
        : "Sem mapeamento confirmado. O retorno da situação depende da configuração.";
    providerAction.disabled = !connected || !canMutate;
    oauthConnect.disabled = !active; mappingSave.disabled = !connected;
    cursor = null; next = null; providerCursor = null;
    provider.replaceChildren();
    summary.textContent = connected
      ? "Conexão disponível para recuperação com revisão humana. Emissão fiscal real depende de A1 e homologação."
      : "Instalação desconectada ou pendente de reautorização. Novas operações permanecem bloqueadas.";
    void loadQueue(null);
  });
  refresh.addEventListener("click", () => { void loadQueue(null); });
  const providerAction = button("Localizar pedidos que não chegaram pelo webhook", () => discoverProvider(null));
  controls.append(providerAction);
  const units = authorizedFiscalUnits();
  const unitId = selectedFiscalUnit || units[0]?.unit_id;
  if (!unitId) {
    summary.textContent = "Selecione uma unidade fiscal autorizada para consultar o Bling.";
    setup.hidden = true; clearOperationalProjection();
    return;
  }
  void (async () => {
    try {
      const bindings = await api(
        `/v1/portal/integrations/bling/bindings/available?unit_id=${encodeURIComponent(unitId)}`,
      );
      const rows = Array.isArray(bindings.rows) ? bindings.rows : [];
      bindingSelect.replaceChildren();
      for (const binding of rows) {
        const option = document.createElement("option");
        option.value = binding.binding_id;
        option.textContent = `Vínculo fiscal ${binding.binding_id}`;
        bindingSelect.append(option);
      }
      addInstallation.disabled = rows.length === 0;
      if (!rows.length) {
        setupMessage.textContent = "Não há vínculo fiscal Bling nesta unidade. Use Criar vínculo fiscal Bling para registrar a autoridade exata.";
      }
    } catch {
      // Binding administration can be unavailable independently of the
      // already-authorized installation operations. Fail closed for setup,
      // but preserve the read-only queue for existing installations.
      bindingSelect.replaceChildren();
      createBinding.disabled = true;
      addInstallation.disabled = true;
      setup.hidden = true;
    }
    try {
      await loadInstallations();
    } catch {
      clearOperationalProjection();
      summary.textContent = "Painel de várias empresas indisponível. A revisão legada permanece sujeita às permissões e à configuração existentes.";
    }
  })();
}

/** @returns {Set<string>|null} */
/** @param {HTMLElement} article */
function appendBlingReview(article) {
  let selectedInstallationId = "";
  const form = document.createElement("form");
  const heading = document.createElement("h3"); heading.textContent = "Revisão de pedidos Bling";
  const label = document.createElement("label"); label.textContent = "Número interno do pedido no Bling";
  const order = document.createElement("input"); order.type = "text"; order.inputMode = "numeric";
  order.required = true; order.pattern = "[1-9][0-9]*"; label.append(order);
  const lookup = document.createElement("button"); lookup.type = "submit"; lookup.textContent = "Consultar pedido";
  const output = document.createElement("div"); output.setAttribute("aria-live", "polite");
  form.append(heading, label, lookup, output); article.append(form);
  let generation = 0;
  appendBlingOperationsPanel(article, (installationId, orderId) => {
    selectedInstallationId = installationId;
    if (!orderId) { generation++; output.replaceChildren(); order.value = ""; lookup.disabled = false; return; }
    order.value = String(orderId);
    form.requestSubmit();
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault(); const current = ++generation;
    const path = selectedInstallationId
      ? `/v1/portal/integrations/bling/installations/${encodeURIComponent(selectedInstallationId)}/orders/${encodeURIComponent(order.value)}`
      : `/v1/portal/integrations/bling/orders/${encodeURIComponent(order.value)}`;
    lookup.disabled = true; output.textContent = "Consultando pedido...";
    try {
      const result = await api(path);
      if (current !== generation) return;
      output.replaceChildren();
      const state = document.createElement("p");
      state.textContent = `Situação: ${shown(result.order?.state || "indisponível")}`; output.append(state);
      for (const snapshot of Array.isArray(result.snapshots) ? result.snapshots : []) {
        const details = document.createElement("details");
        const summary = document.createElement("summary");
        summary.textContent = snapshot.sha256 === result.order?.snapshot_sha256 ? "Pedido selecionado" : "Atualização aguardando revisão";
        const content = document.createElement("pre"); content.textContent = JSON.stringify(snapshot.content, null, 2);
        details.append(summary, content); output.append(details);
        if (snapshot.sha256 !== result.order?.snapshot_sha256 && !result.order?.document_id && !result.order?.deleted) {
          const select = document.createElement("button"); select.type = "button"; select.textContent = "Selecionar esta atualização";
          select.addEventListener("click", async () => {
            select.disabled = true;
            try {
              await api(`${path}/select-snapshot`, {method: "POST", headers: {"X-CSRF-Token": csrfToken()}, body: JSON.stringify({snapshot_sha256: snapshot.sha256})});
              form.requestSubmit();
            } catch (error) { state.textContent = (error instanceof Error ? error.message : "Falha ao revisar pedido Bling."); select.disabled = false; }
          }); details.append(select);
        }
      }
      if (!result.order?.document_id && !result.order?.changed_snapshot_sha256 && !result.order?.deleted) {
        if (result.preparation?.configured) {
          appendBlingPreparation(output, result, path, () => form.requestSubmit());
        } else {
          const pendingPolicy = document.createElement("p");
          pendingPolicy.textContent = "Política fiscal desta empresa e unidade ainda não configurada. A preparação de NF-e fica bloqueada até o cadastro de uma política aprovada; nenhuma regra de outro estabelecimento será reutilizada.";
          output.append(pendingPolicy);
        }
        const documentLabel = document.createElement("label"); documentLabel.textContent = "Documento fiscal preparado no NFCore";
        const documentId = document.createElement("input"); documentId.type = "text"; documentLabel.append(documentId);
        const confirmLabel = document.createElement("label");
        const confirm = document.createElement("input"); confirm.type = "checkbox";
        confirmLabel.append(confirm, "Revisei o pedido e a correspondência com o documento fiscal preparado.");
        const approve = document.createElement("button"); approve.type = "button"; approve.textContent = "Aprovar envio";
        approve.addEventListener("click", async () => {
          if (!confirm.checked || !documentId.value.trim()) { state.textContent = "Informe o documento e confirme a revisão."; return; }
          approve.disabled = true;
          try {
            await api(`${path}/approve-prepared`, {method: "POST", headers: {"X-CSRF-Token": csrfToken()}, body: JSON.stringify({snapshot_sha256: result.order.snapshot_sha256, document_id: documentId.value.trim()})});
            form.requestSubmit();
          } catch (error) { state.textContent = (error instanceof Error ? error.message : "Falha ao revisar pedido Bling."); approve.disabled = false; }
        }); output.append(documentLabel, confirmLabel, approve);
      }
    } catch (error) { if (current === generation) output.textContent = (error instanceof Error ? error.message : "Falha ao revisar pedido Bling."); }
    finally { if (current === generation) lookup.disabled = false; }
  });
  order.addEventListener("input", () => { generation++; output.replaceChildren(); lookup.disabled = false; });
}

/** @param {HTMLElement} output @param {any} result @param {string} path @param {()=>void} refresh */
function appendBlingPreparation(output, result, path, refresh) {
  const box = document.createElement("fieldset");
  const legend = document.createElement("legend"); legend.textContent = "Preparar NF-e a partir do pedido"; box.append(legend);
  const notice = document.createElement("p"); notice.textContent = `Política fiscal ${result.preparation.policy_id}, versão ${result.preparation.version}. Confira o destinatário antes de preparar e enviar.`; box.append(notice);
  const raw = result.snapshots?.find((/** @type {any} */ snapshot) => snapshot.sha256 === result.order.snapshot_sha256)?.content?.raw || {};
  const contact = raw.contato || {}; const address = contact.endereco || {};
  /** @type {Record<string, unknown>} */
  const defaults = {document: contact.numeroDocumento, name: contact.nome, street: address.endereco,
    number: address.numero, district: address.bairro, municipality_name: address.municipio,
    municipality_ibge_code: address.codigoMunicipio, state: address.uf, postal_code: address.cep,
    complement: address.complemento, state_registration: contact.ie};
  /** @type {Record<string, HTMLInputElement>} */
  const inputs = {};
  for (const [key, label] of [["document", "CPF/CNPJ do destinatário"], ["name", "Nome do destinatário"],
    ["street", "Logradouro"], ["number", "Número do endereço"], ["district", "Bairro"],
    ["municipality_name", "Município"], ["municipality_ibge_code", "Código IBGE do município"],
    ["state", "UF"], ["postal_code", "CEP"], ["complement", "Complemento (opcional)"],
    ["state_registration", "Inscrição estadual (quando aplicável)"]]) {
    const wrapper = document.createElement("label"); wrapper.textContent = label;
    const input = document.createElement("input"); input.type = "text";
    input.value = String(defaults[key] || ""); inputs[key] = input;
    wrapper.append(input); box.append(wrapper);
  }
  const ieLabel = document.createElement("label"); ieLabel.textContent = "Condição da inscrição estadual";
  const ie = document.createElement("select"); ie.setAttribute("aria-label", "Condição da inscrição estadual");
  for (const [value, text] of [["", "Selecione"], ["1", "Contribuinte"], ["2", "Isento"], ["9", "Não contribuinte"]]) {
    const option = document.createElement("option"); option.value = value; option.textContent = text; ie.append(option);
  } ieLabel.append(ie); box.append(ieLabel);
  const finalLabel = document.createElement("label"); finalLabel.textContent = "Consumidor final";
  const final = document.createElement("select"); final.setAttribute("aria-label", "Consumidor final");
  for (const [value, text] of [["", "Selecione"], ["true", "Sim"], ["false", "Não"]]) {
    const option = document.createElement("option"); option.value = value; option.textContent = text; final.append(option);
  } finalLabel.append(final); box.append(finalLabel);
  /** @type {Record<string, Record<string, HTMLInputElement>>} */
  const cardInputs = {};
  for (const index of result.preparation.integrated_card_indexes || []) {
    const group = document.createElement("fieldset");
    const title = document.createElement("legend"); title.textContent = `Pagamento ${index + 1}: cartão integrado`; group.append(title);
    cardInputs[String(index)] = {};
    for (const [key, label] of [["acquirer_cnpj", "CNPJ da instituição de pagamento"], ["brand", "Código da bandeira"], ["authorization", "Autorização da operação"]]) {
      const wrapper = document.createElement("label"); wrapper.textContent = `${label} — pagamento ${index + 1}`;
      const input = document.createElement("input"); input.type = "text"; input.autocomplete = "off";
      cardInputs[String(index)][key] = input; wrapper.append(input); group.append(wrapper);
    }
    box.append(group);
  }
  const confirmLabel = document.createElement("label"); const confirm = document.createElement("input"); confirm.type = "checkbox";
  confirmLabel.append(confirm, "Revisei o pedido, o destinatário e a política fiscal indicada."); box.append(confirmLabel);
  const status = document.createElement("p"); status.setAttribute("role", "status");
  const prepare = document.createElement("button"); prepare.type = "button"; prepare.textContent = "Preparar e enviar NF-e";
  prepare.addEventListener("click", async () => {
    if (!confirm.checked || !ie.value || !final.value || Object.entries(inputs).some(([key, input]) => !["complement", "state_registration"].includes(key) && !input.value.trim()) || Object.values(cardInputs).some(fields => Object.values(fields).some(input => !input.value.trim()))) {
      status.textContent = "Preencha os dados do destinatário e confirme a revisão."; return;
    }
    const recipient = {...Object.fromEntries(Object.entries(inputs).map(([key, input]) => [key, input.value.trim()])), ie_indicator: Number(ie.value), final_consumer: final.value === "true"};
    const cardPayments = Object.fromEntries(Object.entries(cardInputs).map(([index, fields]) => [index, Object.fromEntries(Object.entries(fields).map(([key, input]) => [key, input.value.trim()]))]));
    prepare.disabled = true; status.textContent = "Preparando documento fiscal...";
    try {
      const cardReview = Object.keys(cardPayments).length ? {card_payments: cardPayments} : {};
      await api(`${path}/prepare`, {method: "POST", headers: {"X-CSRF-Token": csrfToken()}, body: JSON.stringify({snapshot_sha256: result.order.snapshot_sha256, policy_sha256: result.preparation.sha256, issued_at: result.preparation.issued_at, recipient, ...cardReview})});
      refresh();
    } catch (error) { status.textContent = error instanceof Error ? error.message : "Falha na preparação fiscal."; prepare.disabled = false; }
  }); box.append(prepare, status); output.append(box);
}

function availableSurfaces() {
  const value = bootstrapState?.projection.available_surfaces;
  if (!Array.isArray(value) || !value.every((item) => typeof item === "string")) return null;
  return new Set(["overview", ...value]);
}

/** Telas que o menu lateral mostra para esta sessão (mesma lista do KPI "Telas disponíveis"). */
let navigationScreenCount = 0;

function buildNavigation() {
  nav.replaceChildren();
  navigationScreenCount = 0;
  const allowed = availableSurfaces();
  for (const group of navigation) {
    const visibleItems = group.items.filter(([id]) =>
      (allowed === null || allowed.has(id) || nfuiSurfaceGate(id, allowed)) && (!["fiscal-economy", "sentinel", "benefits", "recovery"].includes(id) ||
        (bootstrapState?.projection.economy_center_available === true &&
         bootstrapState.permissions.includes("audit.read"))) &&
      (id !== "payroll" || bootstrapState?.permissions.includes("payroll.manage") === true));
    if (!visibleItems.length) continue;
    const section = document.createElement("section");
    section.className = "nav-group";
    const label = document.createElement("span");
    label.className = "nav-group-label";
    label.textContent = group.label;
    section.append(label);
    for (const [id, itemLabel] of visibleItems) {
      navigationScreenCount += 1;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "nav-button";
      button.dataset.view = id;
      button.textContent = itemLabel;
      button.addEventListener("click", () => void renderSurface(id));
      section.append(button);
    }
    nav.append(section);
  }
  nfui()?.shell?.afterNavigation({nav, navigate: (/** @type {string} */ id) => void renderSurface(id)});
}

/** @param {unknown} value */
function productionStateLabel(value) {
  const labels = {
    HUMAN_APPROVAL_REQUIRED: "Aguardando aprovação humana",
    BLOCKED_EXTERNAL: "Bloqueado por dependência externa",
    READY: "Pronto",
    APPROVED: "Aprovado",
  };
  const key = text(value);
  return /** @type {Record<string,string>} */ (labels)[key] || key;
}

/** @param {BootstrapState} state */
function applyBootstrap(state) {
  bootstrapState = state;
  showApp();
  authorityContext.textContent = `${state.tenant_id} · ${shown(state.role)}`;
  runtimeState.textContent = "API autenticada conectada";
  renderProductionBanner();
  buildNavigation();
  restoreFiscalScope();
  syncGlobalScope();
  appShell.classList.remove("is-operational-view");
  const routed = nfui()?.shell?.initialRoute(nav);
  if (typeof routed === "string") void renderSurface(routed);
  else renderOverview();
}

async function bootstrap() {
  try {
    /** @type {BootstrapState} */
    const state = await api("/v1/portal/bootstrap");
    applyBootstrap(state);
  } catch (error) {
    const status = error instanceof Error && "status" in error ? error.status : null;
    if (passwordResetErrorCode(error) === "MFA_ENROLLMENT_REQUIRED") await showMfa(null, "enroll");
    else if (status === 401) showLogin();
    else showLogin(error instanceof Error ? error.message : "Portal indisponível");
  }
}

/** @type {{challenge: string|null, purpose: "enroll"|"verify"}|null} */
let mfaState = null;

/** @param {unknown} error */
function errorMessage(error) {
  return error instanceof Error ? error.message : "Não foi possível concluir.";
}

/** Code typed by the user: digits for the app, or a recovery code. @param {string} value */
function cleanCode(value) {
  return value.trim().replace(/\s+/g, "");
}

/** @param {string|null} challenge @param {"enroll"|"verify"} purpose */
async function showMfa(challenge, purpose) {
  mfaState = {challenge, purpose};
  loginView.hidden = false;
  appShell.hidden = true;
  loginForm.hidden = true;
  passwordResetRequestForm.hidden = true;
  passwordResetCompleteForm.hidden = true;
  mfaRecovery.hidden = true;
  mfaForm.hidden = false;
  mfaStatus.textContent = "";
  mfaCode.value = "";
  const enrolling = purpose === "enroll";
  mfaEnroll.hidden = !enrolling;
  mfaRecoveryHint.hidden = enrolling;
  const rememberRow = mfaRemember.closest("label");
  if (rememberRow) rememberRow.hidden = challenge === null;
  mfaIntro.textContent = enrolling
    ? "Para proteger certificados e emissões, ative o app autenticador. É rápido e só precisa ser feito uma vez."
    : "Digite o código de 6 dígitos do seu app autenticador.";
  if (enrolling) {
    mfaQr.hidden = true;
    mfaSecret.textContent = "…";
    try {
      const setup = await api("/v1/auth/mfa/enroll/start", {
        method: "POST",
        headers: challenge ? {} : {"X-CSRF-Token": csrfToken()},
        body: JSON.stringify(challenge ? {challenge} : {}),
      });
      mfaSecret.textContent = String(setup.secret_base32 || "").replace(/(.{4})/g, "$1 ").trim();
      if (typeof setup.qr_data_uri === "string" && setup.qr_data_uri.startsWith("data:image/svg+xml")) {
        mfaQr.src = setup.qr_data_uri;
        mfaQr.hidden = false;
      }
    } catch (error) {
      mfaStatus.textContent = errorMessage(error);
    }
  }
  mfaCode.focus();
}

/** @param {HTMLElement} list @param {unknown} codes */
function renderRecoveryCodes(list, codes) {
  list.replaceChildren(...(Array.isArray(codes) ? codes : []).map((code) => {
    const item = document.createElement("li");
    item.textContent = String(code);
    return item;
  }));
}

async function finishMfa() {
  mfaState = null;
  mfaForm.hidden = true;
  mfaRecovery.hidden = true;
  loginForm.hidden = false;
  await bootstrap();
}

mfaForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!mfaState) return;
  mfaStatus.textContent = "";
  const code = cleanCode(mfaCode.value);
  const {challenge, purpose} = mfaState;
  try {
    if (purpose === "enroll") {
      const result = await api("/v1/auth/mfa/enroll/confirm", {
        method: "POST",
        headers: challenge ? {} : {"X-CSRF-Token": csrfToken()},
        body: JSON.stringify(challenge
          ? {challenge, code, remember_device: mfaRemember.checked}
          : {code}),
      });
      mfaForm.hidden = true;
      renderRecoveryCodes(mfaRecoveryList, result.recovery_codes);
      mfaRecovery.hidden = false;
      mfaRecoveryDone.focus();
    } else {
      await api("/v1/auth/mfa/verify", {
        method: "POST",
        body: JSON.stringify({challenge, code, remember_device: mfaRemember.checked}),
      });
      await finishMfa();
    }
  } catch (error) {
    mfaStatus.textContent = errorMessage(error);
    if (passwordResetErrorCode(error) === "MFA_CHALLENGE_INVALID") {
      mfaState = null;
      mfaForm.hidden = true;
      showRegularLogin();
      showLogin(errorMessage(error));
    }
  }
});

mfaRecoveryDone.addEventListener("click", () => { void finishMfa(); });
mfaCancel.addEventListener("click", () => {
  mfaState = null;
  mfaForm.hidden = true;
  showRegularLogin();
  showLogin();
});

/** Ask for a fresh code before a sensitive action. @returns {Promise<boolean>} */
function requestStepUp() {
  return new Promise((resolve) => {
    stepUpCode.value = "";
    stepUpStatus.textContent = "";
    /** @param {boolean} confirmed */
    const done = (confirmed) => {
      stepUpForm.removeEventListener("submit", submit);
      stepUpCancel.removeEventListener("click", cancel);
      stepUpDialog.removeEventListener("cancel", cancel);
      if (stepUpDialog.open) stepUpDialog.close();
      resolve(confirmed);
    };
    /** @param {Event} event */
    const submit = async (event) => {
      event.preventDefault();
      try {
        await api("/v1/auth/mfa/step-up", {
          method: "POST",
          headers: {"X-CSRF-Token": csrfToken()},
          body: JSON.stringify({code: cleanCode(stepUpCode.value)}),
          stepUpRetried: true,
        });
        done(true);
      } catch (error) {
        stepUpStatus.textContent = errorMessage(error);
      }
    };
    const cancel = () => done(false);
    stepUpForm.addEventListener("submit", submit);
    stepUpCancel.addEventListener("click", cancel);
    stepUpDialog.addEventListener("cancel", cancel);
    stepUpDialog.showModal();
    stepUpCode.focus();
  });
}

async function refreshSecurity() {
  securityStatus.textContent = "";
  for (const button of [securityEnroll, securityCodes, securityDevices, securityPolicy]) button.hidden = true;
  try {
    const [status, me] = await Promise.all([api("/v1/auth/mfa/status"), api("/v1/auth/me")]);
    const enrolled = status.enrolled === true;
    securitySummary.textContent = enrolled
      ? `App autenticador ativo. Códigos de recuperação restantes: ${Number(status.recovery_codes_remaining) || 0}.`
      : status.required
        ? "O app autenticador é obrigatório para o seu perfil e ainda não foi ativado."
        : "O app autenticador é opcional para o seu perfil, mas recomendado.";
    securityEnroll.hidden = enrolled;
    securityCodes.hidden = !enrolled;
    securityDevices.hidden = !enrolled;
    const owner = me && me.account && me.account.role === "owner";
    securityPolicy.hidden = !owner || !enrolled;
    securityPolicy.dataset.requireAll = status.tenant_requires_all ? "true" : "false";
    securityPolicy.textContent = status.tenant_requires_all
      ? "Deixar o app opcional para quem não emite nem gerencia"
      : "Exigir app autenticador de todos";
  } catch (error) {
    const status = error instanceof Error && "status" in error ? error.status : null;
    securitySummary.textContent = status === 404
      ? "O app autenticador ainda não foi ativado neste ambiente."
      : errorMessage(error);
  }
}

securityAction.addEventListener("click", async () => {
  securityCodesList.hidden = true;
  securityDialog.showModal();
  await refreshSecurity();
});
securityClose.addEventListener("click", () => securityDialog.close());
securityEnroll.addEventListener("click", async () => {
  securityDialog.close();
  await showMfa(null, "enroll");
});
securityCodes.addEventListener("click", async () => {
  try {
    const result = await api("/v1/auth/mfa/recovery-codes", {method: "POST", headers: {"X-CSRF-Token": csrfToken()}});
    renderRecoveryCodes(securityCodesList, result.recovery_codes);
    securityCodesList.hidden = false;
    securityStatus.textContent = "Novos códigos gerados. Os anteriores deixaram de valer. Guarde estes em local seguro.";
  } catch (error) {
    securityStatus.textContent = errorMessage(error);
  }
});
securityDevices.addEventListener("click", async () => {
  try {
    await api("/v1/auth/mfa/forget-devices", {method: "POST", headers: {"X-CSRF-Token": csrfToken()}});
    securityStatus.textContent = "Pronto: os navegadores lembrados vão pedir o código no próximo acesso.";
  } catch (error) {
    securityStatus.textContent = errorMessage(error);
  }
});
securityPolicy.addEventListener("click", async () => {
  const requireAll = securityPolicy.dataset.requireAll !== "true";
  try {
    await api("/v1/auth/mfa/policy", {
      method: "POST", headers: {"X-CSRF-Token": csrfToken()},
      body: JSON.stringify({require_all: requireAll}),
    });
    await refreshSecurity();
    securityStatus.textContent = requireAll
      ? "Agora todos da empresa precisam do app autenticador."
      : "O app voltou a ser opcional para quem não emite nem gerencia (dono, administradores e quem emite continuam obrigados).";
  } catch (error) {
    securityStatus.textContent = errorMessage(error);
  }
});

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";
  const email = loginEmail.value;
  const password = loginPassword.value;
  try {
    const result = await api("/v1/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
    loginPassword.value = "";
    if (result && typeof result === "object" && result.mfa && typeof result.mfa.challenge === "string") {
      await showMfa(result.mfa.challenge, result.mfa.purpose === "enroll" ? "enroll" : "verify");
      return;
    }
    await bootstrap();
  } catch (error) {
    showLogin(error instanceof Error ? error.message : "Falha ao autenticar");
  }
});

document.querySelectorAll("[data-password-toggle]").forEach((element) => {
  if (!(element instanceof HTMLButtonElement)) return;
  const button = element;
  button.addEventListener("click", () => {
    const targetId = button.getAttribute("data-password-toggle");
    if (!targetId) return;
    const input = document.getElementById(targetId);
    if (!(input instanceof HTMLInputElement)) return;
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.setAttribute("aria-pressed", String(show));
    button.setAttribute("aria-label", show ? "Ocultar senha" : "Mostrar senha");
    button.title = show ? "Ocultar senha" : "Mostrar senha";
  });
});

forgotPasswordAction.addEventListener("click", showPasswordResetRequest);
passwordResetRequestCancel.addEventListener("click", showRegularLogin);
passwordResetRequestForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  passwordResetRequestStatus.textContent = "";
  try {
    await api("/v1/auth/password-reset/request", {
      method: "POST",
      body: JSON.stringify({ email: passwordResetEmail.value }),
    });
    passwordResetRequestStatus.textContent = "Se a conta for elegível, as instruções de recuperação serão enviadas pelo canal configurado.";
  } catch (error) {
    passwordResetRequestStatus.textContent = error instanceof Error ? error.message : "Falha ao solicitar recuperação";
  }
});

passwordResetCompleteForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  passwordResetCompleteStatus.textContent = "";
  const resetToken = pendingPasswordResetToken;
  if (!resetToken) {
    passwordResetCompleteStatus.textContent = "Link de recuperação inválido.";
    return;
  }
  try {
    await api("/v1/auth/password-reset/complete", {
      method: "POST",
      body: JSON.stringify({
        reset_token: resetToken,
        new_password: passwordResetNewPassword.value,
      }),
    });
    passwordResetNewPassword.value = "";
    pendingPasswordResetToken = null;
    showRegularLogin();
    showLogin("Senha alterada. Entre novamente com a nova senha.");
  } catch (error) {
    if (passwordResetErrorCode(error) === "PASSWORD_RESET_NOT_USABLE") {
      pendingPasswordResetToken = null;
    }
    passwordResetCompleteStatus.textContent = passwordResetErrorMessage(error);
  }
});

logoutAction.addEventListener("click", async () => {
  try {
    await api("/v1/auth/logout", { method: "POST", headers: { "X-CSRF-Token": csrfToken() } });
  } finally {
    bootstrapState = null;
    pendingFiscalRequest = null; selectedFiscalIntent = null;
    showLogin();
  }
});

operationId.addEventListener("change", configureOperationForm);
operationCancel.addEventListener("click", () => operationDialog.close());
operationForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = operationForm.querySelector('button[type="submit"]');
  if (!(submit instanceof HTMLButtonElement) || submit.disabled) return;
  submit.disabled = true;
  operationError.textContent = "";
  try {
    const selected = operationId.value;
    const unitId = operationUnit.value.trim();
    const prepared = usesPreparedReference();
    if (prepared && !operationDocument.value.trim()) {
      throw new Error("Informe a referência do documento preparado.");
    }
    const parsed = operationPayloadForSelection();
    const payload = { ...parsed, unit_id: unitId, environment: selectedFiscalEnvironment };
    const fingerprint = `${selected}:${JSON.stringify(payload)}`;
    const mutation = selected !== "queryFiscalDocument";
    /** @type {Record<string,string>} */
    const headers = { "X-CSRF-Token": csrfToken() };
    if (mutation) {
      if (pendingFiscalRequest && pendingFiscalRequest.fingerprint !== fingerprint) {
        throw new Error("Há uma tentativa pendente com outro conteúdo. Preserve o pedido original até confirmar seu resultado.");
      }
      pendingFiscalRequest ||= {fingerprint, key: crypto.randomUUID()};
      headers["Idempotency-Key"] = pendingFiscalRequest.key;
    }
    const submittedView = currentView;
    const submittedGeneration = surfaceGeneration;
    const result = mutation ? await sendFiscalMutation(selected, payload)
      : await api(`/v1/portal/operations/${encodeURIComponent(selected)}`, {
      method: "POST", headers, body: JSON.stringify(payload),
    });
    operationDialog.close();
    if (submittedGeneration !== surfaceGeneration) return;
    const rendering = renderSurface(submittedView);
    const resultGeneration = surfaceGeneration;
    await rendering;
    if (resultGeneration !== surfaceGeneration) return;
    const status = document.createElement("p");
    status.id = prepared ? "prepared-document-result" : "fiscal-operation-result";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    if (mutation) {
      status.textContent = "Resposta registrada. O recibo do pedido não confirma autorização fiscal. Confira o estado do documento em Emissões.";
      if (typeof result.reference_id === "string") status.textContent += ` Referência: ${result.reference_id}.`;
      const evidence = result.operation_result;
      if (evidence && typeof evidence === "object") {
        if (typeof evidence.status === "string") status.textContent += ` Estado fiscal: ${evidence.status}.`;
        if (typeof evidence.rejection_reason === "string") status.textContent += ` Código de rejeição: ${evidence.rejection_reason}.`;
        if (typeof evidence.rejection_message === "string") status.textContent += ` Motivo: ${evidence.rejection_message}.`;
        if (evidence.recovery_required === true) status.textContent += " Resultado incerto: reconcilie antes de retransmitir.";
      }
    } else {
      status.textContent = `Resultado da consulta: ${typeof result.status === "string" ? result.status : "não informado"}.`;
      if (typeof result.access_key === "string") status.textContent += ` Chave: ${result.access_key}.`;
      if (typeof result.protocol_reference === "string") status.textContent += ` Protocolo: ${result.protocol_reference}.`;
      else status.textContent += " Nenhum protocolo informado na resposta.";
    }
    workspace.prepend(status);
  } catch (error) {
    operationError.textContent = error instanceof Error ? error.message : "Operação rejeitada";
  } finally {
    submit.disabled = false;
  }
});

if (pendingPasswordResetToken) {
  showPasswordResetCompletion();
} else {
  void bootstrap();
}

const COGNITIVE_CAPABILITIES = {
  errors: {capability: "cognitive.explain_rejection", button: "Explicar estas falhas"},
  reconciliation: {capability: "cognitive.explain_reconciliation", button: "Explicar esta conciliação"},
};
const COGNITIVE_KIND_LABELS = {fact: "Fato", hypothesis: "Hipótese", action: "Ação sugerida", source: "Fonte"};
const COGNITIVE_ERRORS = {
  COGNITIVE_NOT_CONFIGURED: "O assistente consultivo não está configurado neste ambiente.",
  UNIT_REQUIRED: "Selecione uma unidade autorizada antes de pedir a explicação.",
};

/**
 * Advisory panel: shows deterministic facts first and clearly separates model hypotheses.
 * It never executes an operation; every suggested action needs a human decision.
 * @param {HTMLElement} article
 * @param {"errors"|"reconciliation"} viewId
 */
function appendCognitiveAdvisor(article, viewId) {
  const spec = COGNITIVE_CAPABILITIES[viewId];
  const box = document.createElement("section");
  box.className = "cognitive-advisor";
  box.setAttribute("aria-label", "Assistente fiscal consultivo");
  const heading = document.createElement("h3");
  heading.textContent = "Assistente fiscal consultivo";
  const intro = document.createElement("p");
  intro.className = "empty-state";
  intro.textContent = "Explica o que aconteceu com base nos registros acima. Apenas orienta: não emite, cancela, reenvia nem altera impostos. Qualquer ação exige decisão de uma pessoa.";
  const ask = document.createElement("button");
  ask.type = "button";
  ask.textContent = spec.button;
  const result = document.createElement("div");
  result.setAttribute("role", "status");
  result.setAttribute("aria-live", "polite");
  box.append(heading, intro, ask, result);
  article.append(box);
  /** @type {string|null} */
  let attemptKey = null;
  ask.addEventListener("click", async () => {
    if (!selectedFiscalUnit) {
      result.textContent = COGNITIVE_ERRORS.UNIT_REQUIRED;
      return;
    }
    // A network interruption must not mint a new key; a completed answer always does.
    attemptKey = attemptKey || crypto.randomUUID();
    ask.disabled = true;
    result.textContent = "Analisando registros autorizados...";
    try {
      const answer = await api("/v1/portal/cognitive/advise", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken(), "Idempotency-Key": attemptKey},
        body: JSON.stringify({capability: spec.capability, unit_id: selectedFiscalUnit}),
      });
      attemptKey = null;
      renderCognitiveAnswer(result, answer);
    } catch (error) {
      const message = error instanceof Error ? error.message : "";
      result.textContent = message || "O assistente está indisponível. As telas e operações continuam funcionando normalmente.";
      result.className = "form-error";
      return;
    } finally {
      ask.disabled = false;
    }
    result.className = "";
  });
}

/**
 * @param {HTMLElement} target
 * @param {any} answer
 */
function renderCognitiveAnswer(target, answer) {
  target.replaceChildren();
  const sections = Array.isArray(answer?.sections) ? answer.sections : [];
  const banner = document.createElement("p");
  banner.className = "empty-state";
  if (answer?.status === "insufficient_basis") {
    banner.textContent = "Não há registros suficientes para explicar com segurança. Nada foi presumido.";
  } else if (answer?.status === "denied") {
    banner.textContent = "Acesso negado a este conteúdo no seu escopo.";
  } else {
    banner.textContent = answer?.aiEnabled
      ? "Resposta com apoio de IA, validada contra os registros. Revise antes de agir."
      : "Resposta determinística a partir do catálogo e dos registros (IA desligada).";
  }
  target.append(banner);
  for (const section of sections) {
    if (typeof section?.text !== "string") continue;
    const block = document.createElement("div");
    block.className = `cognitive-section cognitive-${String(section.kind)}`;
    const tag = document.createElement("strong");
    tag.textContent = COGNITIVE_KIND_LABELS[/** @type {keyof typeof COGNITIVE_KIND_LABELS} */ (section.kind)] || "Informação";
    const text = document.createElement("p");
    text.textContent = section.text;
    block.append(tag, text);
    const ids = Array.isArray(section.evidenceIds) ? section.evidenceIds.filter((/** @type {unknown} */ id) => typeof id === "string") : [];
    if (ids.length) {
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = "Evidências usadas";
      const list = document.createElement("small");
      list.textContent = ids.join(", ");
      details.append(summary, list);
      block.append(details);
    }
    target.append(block);
  }
  if (typeof answer?.disclaimer === "string") {
    const note = document.createElement("p");
    note.className = "empty-state";
    note.textContent = `${answer.disclaimer} Requer aprovação humana.`;
    target.append(note);
  }
}

/** @param {HTMLElement} article */
function appendOpportunityRadar(article) {
  const form = document.createElement("form");
  const heading = document.createElement("h3");
  heading.textContent = "Radar de oportunidades fiscais";
  const label = document.createElement("label");
  label.textContent = "Competência";
  const month = document.createElement("input");
  month.type = "month";
  month.required = true;
  label.append(month);
  const submit = document.createElement("button");
  submit.textContent = "Consultar oportunidades da unidade";
  const result = document.createElement("div");
  result.setAttribute("role", "status");
  form.append(heading, label, submit, result);
  article.append(form);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!selectedFiscalUnit) { result.textContent = "Selecione uma unidade."; return; }
    submit.disabled = true;
    month.disabled = true;
    result.textContent = "Consultando catálogos e atos revisados…";
    try {
      const unit = selectedFiscalUnit;
      const environment = selectedFiscalEnvironment;
      const competence = month.value + "-01";
      const report = await api("/v1/portal/cognitive/economy/opportunity-radar", {
        method: "POST", headers: {"X-CSRF-Token": csrfToken()},
        body: JSON.stringify({unit_id: unit, environment, competence}),
      });
      if (unit !== selectedFiscalUnit || environment !== selectedFiscalEnvironment) return;
      const list = document.createElement("ul");
      for (const item of report.opportunities) {
        const row = document.createElement("li");
        const amount = item.estimated_cents === null ? "sem estimativa" :
          (item.estimated_cents / 100).toLocaleString("pt-BR", {style: "currency", currency: "BRL"});
        row.textContent = (item.legal_act || item.state_normative_reference || item.program_code || item.benefit_id) + " — " + amount;
        appendAccountingReview(row, {unit_id: unit, environment, competence,
          target: {kind: "benefit", source: item.source, benefit_id: item.benefit_id}},
        (/** @type {any} */ subject) => subject.benefit_digest === item.benefit_digest &&
          subject.snapshot_digest === item.snapshot_digest && subject.estimated_cents === item.estimated_cents);
        list.append(row);
      }
      const names = {federal: "Federal", state: "Estadual", municipal: "Municipal", public_signals: "Anistias e editais"};
      const statuses = {insufficient_basis: "faltam dados revisados", no_reviewed_catalog: "sem catálogo revisado",
        advisory: "consultado", review_required: "revisão necessária", unavailable: "indisponível",
        partial_or_unavailable: "fontes incompletas"};
      for (const [source, value] of Object.entries(report.coverage)) {
        const row = document.createElement("li");
        row.textContent = (Reflect.get(names, source) || source) + " — " +
          (Reflect.get(statuses, value.status) || value.status) + (value.coverage_truncated ? " (consulta limitada)" : "");
        list.append(row);
      }
      for (const signal of report.public_signals) {
        const row = document.createElement("li");
        row.textContent = signal.category + " — " + signal.source + " (publicação para revisão)";
        list.append(row);
      }
      result.replaceChildren(document.createTextNode(report.opportunities.length + " oportunidade(s) para revisão."), list);
    } catch (error) {
      result.textContent = error instanceof Error ? error.message : "Radar indisponível.";
    } finally { submit.disabled = false; month.disabled = false; }
  });
}

/** @param {HTMLElement} article */
function appendQuarterlySimulation(article) {
  const form = document.createElement("form");
  const heading = document.createElement("h3");
  heading.textContent = "Simulação de Lucro Presumido e Lucro Real";
  const label = document.createElement("label");
  label.textContent = "Trimestre de 2026";
  const quarter = document.createElement("select");
  for (const [i, start] of ["01", "04", "07", "10"].entries()) {
    quarter.add(new Option((i + 1) + "º trimestre", "2026-" + start + "-01"));
  }
  label.append(quarter);
  const action = document.createElement("button");
  action.textContent = "Simular trimestre";
  const result = document.createElement("div");
  result.setAttribute("role", "status");
  form.append(heading, label, action, result);
  article.append(form);
  const money = new Intl.NumberFormat("pt-BR", {style: "currency", currency: "BRL"});
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!selectedFiscalUnit) { result.textContent = "Selecione uma unidade."; return; }
    action.disabled = quarter.disabled = true;
    result.textContent = "Consultando a base revisada…";
    try {
      const report = await api("/v1/portal/cognitive/economy/quarterly-simulation", {
        method: "POST", headers: {"X-CSRF-Token": csrfToken()},
        body: JSON.stringify({unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
          competence: quarter.value}),
      });
      if (report.status === "insufficient_basis") {
        result.textContent = "Falta uma base contábil revisada para esta unidade e trimestre.";
        return;
      }
      const list = document.createElement("ul");
      for (const [name, values] of [["Lucro Presumido", report.lucro_presumido], ["Lucro Real", report.lucro_real]]) {
        const row = document.createElement("li");
        row.textContent = name + " · IRPJ " + money.format(values.irpj / 100) +
          " · Adicional " + money.format(values.additional_irpj / 100) + " · CSLL " + money.format(values.csll / 100);
        list.append(row);
      }
      for (const month of report.months) {
        const row = document.createElement("li");
        row.textContent = month.competence.slice(0, 7) + " · PIS/Cofins cumulativos " +
          money.format(month.cumulative.pis / 100) + " / " + money.format(month.cumulative.cofins / 100) +
          " · Saldos não cumulativos " + money.format(month.noncumulative.pis_balance / 100) + " / " +
          money.format(month.noncumulative.cofins_balance / 100) + " · Saldos simulados IBS/CBS " +
          money.format(month.regular_vat.ibs_balance / 100) + " / " + money.format(month.regular_vat.cbs_balance / 100);
        list.append(row);
      }
      result.replaceChildren(document.createTextNode("Cenários consultivos · Revisão " + report.review_reference), list);
    } catch (error) {
      result.textContent = error instanceof Error ? error.message : "Simulação indisponível.";
    } finally { action.disabled = quarter.disabled = false; }
  });
}

/** @param {HTMLElement} article */
function appendAnnualRegimeComparison(article) {
  const form = document.createElement("form");
  const heading = document.createElement("h3");
  heading.textContent = "Comparador anual de regimes tributários";
  const note = document.createElement("p");
  note.textContent = "Cenários revisados de 2026, não exercício encerrado: Simples Nacional, Lucro Presumido e Lucro Real trimestral. Valores consultivos, não apuração oficial nem opção fiscal.";
  const limits = document.createElement("details");
  const limitTitle = document.createElement("summary");
  limitTitle.textContent = "Limites do comparador";
  const limitText = document.createElement("p");
  limitText.textContent = "Empresa estabelecida até janeiro de 2025; receitas ordinárias nacionais por competência e abaixo do sublimite ICMS/ISS. Não contempla majoração de presunção, compensação de prejuízos, outras receitas tributáveis, benefícios automáticos nem Lucro Real anual. Evidências vinculadas não equivalem a aprovação contábil.";
  limits.append(limitTitle, limitText);
  const action = document.createElement("button");
  action.textContent = "Comparar regimes de 2026";
  const result = document.createElement("div");
  result.setAttribute("role", "status");
  form.append(heading, note, limits, action, result);
  article.append(form);
  const money = new Intl.NumberFormat("pt-BR", {style: "currency", currency: "BRL"});
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!selectedFiscalUnit) { result.textContent = "Selecione uma unidade."; return; }
    const unit = selectedFiscalUnit;
    const environment = selectedFiscalEnvironment;
    action.disabled = true;
    result.textContent = "Consultando cenários anuais revisados…";
    try {
      const report = await api("/v1/portal/cognitive/economy/annual-regime-comparison", {
        method: "POST", headers: {"X-CSRF-Token": csrfToken()},
        body: JSON.stringify({unit_id: unit, environment, competence: "2026-01-01"}),
      });
      if (unit !== selectedFiscalUnit || environment !== selectedFiscalEnvironment) {
        result.textContent = "";
        return;
      }
      if (report.status !== "compared") {
        result.textContent = "Falta base revisada comparável para o ano e a unidade.";
        appendAccountingReview(result, {unit_id: unit, environment, competence: "2026-01-01",
          target: {kind: "annual_comparison"}}, () => false);
        return;
      }
      const names = [
        ["simples_nacional", "Simples Nacional"],
        ["lucro_presumido", "Lucro Presumido"],
        ["lucro_real", "Lucro Real trimestral"],
      ];
      const list = document.createElement("ul");
      for (const [key, name] of names) {
        const row = document.createElement("li");
        row.textContent = name + " · Carga anual " +
          money.format(report.scenarios.baseline.annual_tax_cents[key] / 100) +
          " · Variação margem " + money.format(report.sensitivity_tax_delta_cents.margin[key] / 100) +
          " · Variação folha " + money.format(report.sensitivity_tax_delta_cents.payroll[key] / 100);
        list.append(row);
      }
      const candidate = names.filter(([key]) => report.recommendation.candidates.includes(key))
        .map(([, name]) => name).join(" / ");
      const baseline = report.scenarios.baseline;
      const summary = document.createElement("p");
      summary.textContent = (report.recommendation.status === "tie"
        ? "Empate técnico — revisão contábil obrigatória: " : "Menor carga estimada: ") + candidate +
        ". Sujeita a revisão contábil. Receita anual " + money.format(baseline.revenue_cents / 100) +
        " · Folha " + money.format(baseline.payroll_cents / 100) +
        " · Resultado contábil " + money.format(baseline.real_accounting_result_cents / 100) +
        " · Margem " + (baseline.accounting_margin_bps / 100).toLocaleString("pt-BR") + "%" +
        " · Folha qualificada " + (baseline.qualifying_payroll_bps / 100).toLocaleString("pt-BR") + "%";
      const registry = document.createElement("p");
      const registered = Object.entries(report.registered_regime_by_month);
      registry.textContent = "Regime cadastrado por competência: " + registered.map(([period, regime]) =>
        period.slice(0, 7) + " " + (names.find(([key]) => key === regime)?.[1] || regime)).join("; ");
      const snapshot = document.createElement("p");
      snapshot.textContent = "Snapshot revisado: versão " + report.snapshot.version +
        " · SHA-256 " + report.snapshot.digest + " · " + report.source_mode;
      const breakdown = document.createElement("details");
      const breakdownTitle = document.createElement("summary");
      breakdownTitle.textContent = "Tributos externos e RTC bruto por cenário";
      breakdown.append(breakdownTitle);
      const externalFields = [
        ["icms", "ICMS"], ["iss", "ISS"], ["employer_contributions", "Patronal"],
        ["other_mandatory_taxes", "Outros"], ["rtc_net_increment", "RTC líquido incremental"],
      ];
      for (const [scenarioKey, scenarioName] of [["baseline", "Base"], ["margin", "Margem"], ["payroll", "Folha"]]) {
        const scenario = report.scenarios[scenarioKey];
        const section = document.createElement("p");
        section.textContent = scenarioName + " · Margem " +
          (scenario.accounting_margin_bps / 100).toLocaleString("pt-BR") + "% · Folha qualificada " +
          (scenario.qualifying_payroll_bps / 100).toLocaleString("pt-BR") + "% · RTC bruto IBS " +
          money.format(scenario.months.reduce((/** @type {number} */ sum, /** @type {any} */ m) => sum + m.gross_rtc.ibs_balance, 0) / 100) +
          " / CBS " + money.format(scenario.months.reduce((/** @type {number} */ sum, /** @type {any} */ m) => sum + m.gross_rtc.cbs_balance, 0) / 100) +
          " (exibido separadamente, não somado novamente).";
        breakdown.append(section);
        for (const [key, name] of names) {
          const line = document.createElement("p");
          line.textContent = name + ": " + externalFields.map(([field, label]) =>
            label + " " + money.format(scenario.months.reduce((/** @type {number} */ sum, /** @type {any} */ m) => sum + m.outside[key][field], 0) / 100)).join(" · ");
          breakdown.append(line);
        }
      }
      const sensitivity = document.createElement("p");
      sensitivity.textContent = "Ranking nos cenários alternativos: " +
        (report.recommendation.sensitivity_stable ? "estável" : "variável — revisar margem e folha");
      result.replaceChildren(summary, registry, snapshot, sensitivity, list, breakdown);
      appendAccountingReview(result, {unit_id: unit, environment, competence: "2026-01-01",
        target: {kind: "annual_comparison"}},
      (/** @type {any} */ subject) => subject.snapshot?.digest === report.snapshot.digest);
    } catch (error) {
      if (unit !== selectedFiscalUnit || environment !== selectedFiscalEnvironment) {
        result.textContent = "";
        return;
      }
      result.textContent = error instanceof Error ? error.message : "Comparação indisponível.";
    } finally { action.disabled = false; }
  });
}

/**
 * T13 — decisions on the current server-resolved evidence, not fiscal execution.
 * @param {HTMLElement} parent
 * @param {{unit_id:string,environment:string,competence:string,target:Record<string,string>}} selection
 * @param {((subject:any)=>boolean)|null} matchesDisplayed
 */
function appendAccountingReview(parent, selection, matchesDisplayed) {
  const panel = document.createElement("section");
  const title = document.createElement("h4");
  title.textContent = "Aprovação contábil auditável";
  const note = document.createElement("p");
  note.textContent = "Parecer humano vinculado às evidências atuais. Não autoriza emissão, opção tributária ou pagamento.";
  const load = document.createElement("button");
  load.type = "button";
  load.textContent = "Consultar decisão contábil";
  const result = document.createElement("div");
  result.setAttribute("role", "status");
  panel.append(title, note, load, result);
  parent.append(panel);
  const active = () => panel.isConnected && selection.unit_id === selectedFiscalUnit &&
    selection.environment === selectedFiscalEnvironment;
  /** @param {Record<string,any>} body */
  const request = (body) => api("/v1/portal/cognitive/economy/accounting-review", {
    method: "POST", headers: {"X-CSRF-Token": csrfToken()}, body: JSON.stringify(body),
  });
  const labels = {pending: "Aguardando parecer", approved: "Aprovado pelo contador",
    rejected: "Rejeitado", revoked: "Revogado", stale: "Evidência alterada — novo parecer necessário",
    insufficient_basis: "Base insuficiente — nenhuma decisão válida"};
  /** @param {any} report */
  function render(report) {
    if (!active()) return;
    if (report.subject && matchesDisplayed && !matchesDisplayed(report.subject)) {
      result.textContent = "As evidências mudaram. Consulte novamente o resultado fiscal antes de decidir.";
      return;
    }
    const state = document.createElement("p");
    state.textContent = Reflect.get(labels, report.status) || "Estado indisponível";
    const evidence = document.createElement("p");
    evidence.textContent = "Versão da decisão: " + report.current_version + " · Evidência SHA-256 " +
      (report.subject_digest || "indisponível") + " · Resultado SHA-256 " +
      (report.subject?.result_digest || "indisponível");
    const history = document.createElement("ul");
    /** @param {any[]} events */
    function addEvents(events) {
      for (const item of events) {
        const row = document.createElement("li");
        row.textContent = "v" + item.event_version + " · " + Reflect.get(labels, item.decision) +
          " · " + new Date(item.recorded_at).toLocaleString("pt-BR") + " · Conta " + item.actor_id +
          " · Referência profissional declarada " + item.professional_reference +
          " · Parecer " + item.opinion_reference + " · " + item.rationale +
          " · SHA-256 " + item.event_digest;
        history.append(row);
      }
    }
    addEvents(report.history);
    result.replaceChildren(state, evidence, history);
    if (report.subject?.kind === "benefit") {
      const subject = report.subject;
      const references = document.createElement("p");
      references.textContent = "Benefício " + subject.benefit_id + " · versão " + subject.benefit_version +
        " · SHA-256 " + subject.benefit_digest + " · Snapshot " + subject.snapshot_id +
        " v" + subject.snapshot_version + " · SHA-256 " + subject.snapshot_digest;
      const sources = document.createElement("ul");
      const candidate = subject.candidate || {};
      const citations = candidate.legal_citations || (candidate.citation ? [candidate.citation] : []);
      for (const citation of citations) {
        const item = document.createElement("li");
        item.textContent = citation.act + " · " + citation.provision + " · " +
          citation.source_url + " · SHA-256 " + citation.source_sha256;
        sources.append(item);
      }
      const context = document.createElement("p");
      context.textContent = "Revisão dos fatos: " + (candidate.fact_review_reference || "consulte o dossiê") +
        " · Estimativa: " + (subject.estimated_cents === null ? "não quantificada" :
          (subject.estimated_cents / 100).toLocaleString("pt-BR", {style: "currency", currency: "BRL"}));
      result.prepend(references, context, sources);
      const terms = candidate.issuance_application;
      if (terms) {
        const box = document.createElement("section");
        const heading = document.createElement("h5");
        heading.textContent = "Termos revisados para aplicação ICMS na NF-e";
        const rule = terms.sale_rule, rates = rule.outcome.nfe_rates, benefit = rates.icms_benefit;
        const fields = [
          ["Código cBenef", benefit.code], ["Regra / versão", rule.rule_id + " / " + rule.version],
          ["Norma", rule.source_normative], ["CST / CFOP", rule.outcome.icms_code + " / " + rule.outcome.cfop],
          ["UF origem / destino", rule.selector.state_code + " / " + rule.selector.destination_state_code],
          ["NCM / perfil do destinatário", rule.selector.ncm_prefix + " / " + rule.selector.recipient_profile],
          ["Emissor / versão", terms.issuer_profile_id + " / " + terms.issuer_profile_version],
          ["Produto / perfil / versão", terms.product_id + " / " + terms.product_profile_id + " / " + terms.product_profile_version],
          ["Vigência", rule.effective_from + " até " + rule.effective_to],
          ["ICMS / redução da base (%)", rates.icms_rate + " / " + (rates.icms_reduction_rate ?? "não aplicável")],
          ["Desoneração / motivo / dedução", (benefit.deson_rate ?? "não aplicável") + " / " +
            (benefit.deson_reason ?? "não aplicável") + " / " + (benefit.deduct_deson === true ? "sim" : "não")],
          ["Diferimento (%)", benefit.deferral_rate ?? "não aplicável"],
          ["PIS / Cofins (%) e base", rates.pis_rate + " / " + rates.cofins_rate + " · " + rates.pis_base + " / " + rates.cofins_base],
          ["Referência de aplicação", terms.application_reference],
        ];
        const rows = document.createElement("ul");
        for (const [label, value] of fields) {
          const item = document.createElement("li");
          item.textContent = label + ": " + value;
          rows.append(item);
        }
        const limit = document.createElement("p");
        limit.textContent = "Somente NF-e em homologação, operação interna e produto nacional, sem limite acumulado declarado. Parecer não substitui os gates da emissão fiscal.";
        box.append(heading, rows, limit);
        result.prepend(box);
      }
    }
    if (report.next_before_version) {
      const older = document.createElement("button");
      older.type = "button";
      older.textContent = "Carregar decisões anteriores";
      let cursor = report.next_before_version;
      older.addEventListener("click", async () => {
        older.disabled = true;
        try {
          const page = await request({...selection, before_version: cursor});
          if (!active()) return;
          if (page.current_version !== report.current_version || page.subject_digest !== report.subject_digest) {
            result.textContent = "O histórico mudou. Consulte novamente.";
            return;
          }
          addEvents(page.history);
          cursor = page.next_before_version;
          if (!cursor) older.remove();
        } catch (error) {
          older.textContent = errorMessage(error);
        } finally { older.disabled = false; }
      });
      result.append(older);
    }
    if (!report.can_decide || !matchesDisplayed) return;
    const fields = document.createElement("fieldset");
    const legend = document.createElement("legend");
    legend.textContent = "Registrar parecer com confirmação MFA";
    const decision = document.createElement("select");
    decision.setAttribute("aria-label", "Decisão contábil");
    const choices = report.status === "approved" ? [["revoked", "Revogar aprovação"]] :
      [["approved", "Aprovar parecer"], ["rejected", "Rejeitar"]];
    for (const [value, label] of choices) decision.add(new Option(label, value));
    const professional = document.createElement("input");
    professional.maxLength = 128;
    professional.placeholder = "Ex.: CRC-SP/123456";
    const opinion = document.createElement("input");
    opinion.maxLength = 128;
    opinion.placeholder = "Identificador do parecer";
    const rationale = document.createElement("textarea");
    rationale.maxLength = 2000;
    rationale.minLength = 10;
    /** @param {string} text @param {HTMLElement} input */
    function labeled(text, input) {
      const label = document.createElement("label");
      label.textContent = text;
      label.append(input);
      return label;
    }
    const save = document.createElement("button");
    save.type = "button";
    save.textContent = "Registrar decisão";
    const feedback = document.createElement("p");
    feedback.setAttribute("role", "alert");
    fields.append(legend, labeled("Decisão", decision),
      labeled("Referência profissional (declarada, não verificada)", professional),
      labeled("Referência do parecer", opinion), labeled("Fundamentação", rationale), save, feedback);
    result.append(fields);
    let requestId = crypto.randomUUID();
    let lastCommand = "";
    save.addEventListener("click", async () => {
      if (!active()) return;
      if (!professional.value.trim() || !opinion.value.trim() || rationale.value.trim().length < 10) {
        feedback.textContent = "Informe a referência profissional, o parecer e a fundamentação (mínimo 10 caracteres).";
        return;
      }
      const command = {decision: decision.value, subject_digest: report.subject_digest,
        expected_version: report.current_version, opinion_reference: opinion.value.trim(),
        professional_reference: professional.value.trim(), rationale: rationale.value.trim()};
      const fingerprint = JSON.stringify(command);
      if (lastCommand && lastCommand !== fingerprint) requestId = crypto.randomUUID();
      lastCommand = fingerprint;
      save.disabled = load.disabled = true;
      try {
        const updated = await request({...selection, command: {...command, request_id: requestId}});
        if (active()) render(updated);
      } catch (error) {
        if (active()) feedback.textContent = errorMessage(error);
      } finally { save.disabled = load.disabled = false; }
    });
  }
  load.addEventListener("click", async () => {
    if (!active()) return;
    load.disabled = true;
    result.textContent = "Consultando decisão e evidências atuais…";
    try {
      render(await request(selection));
    } catch (error) {
      if (active()) result.textContent = errorMessage(error);
    } finally { load.disabled = false; }
  });
}

/** @param {HTMLElement} article */
function appendAccountingReviewLookup(article) {
  const form = document.createElement("form");
  const heading = document.createElement("h3");
  heading.textContent = "Histórico de pareceres contábeis";
  const competence = document.createElement("input");
  competence.type = "month";
  competence.required = true;
  competence.setAttribute("aria-label", "Competência do parecer");
  const source = document.createElement("select");
  source.setAttribute("aria-label", "Origem do parecer");
  for (const [value, label] of [["annual_comparison", "Comparador anual"], ["federal", "Federal"],
    ["state", "Estadual"], ["municipal", "Municipal"]]) source.add(new Option(label, value));
  const benefit = document.createElement("input");
  benefit.setAttribute("aria-label", "Identificador do benefício");
  benefit.maxLength = 128;
  benefit.hidden = true;
  source.addEventListener("change", () => {
    benefit.hidden = source.value === "annual_comparison";
    benefit.required = !benefit.hidden;
  });
  const button = document.createElement("button");
  button.textContent = "Localizar histórico";
  const result = document.createElement("div");
  form.append(heading, competence, source, benefit, button, result);
  article.append(form);
  form.addEventListener("submit", event => {
    event.preventDefault();
    if (!selectedFiscalUnit) { result.textContent = "Selecione uma unidade."; return; }
    result.replaceChildren();
    /** @type {Record<string,string>} */
    const target = source.value === "annual_comparison" ? {kind: "annual_comparison"} :
      {kind: "benefit", source: source.value, benefit_id: benefit.value.trim()};
    appendAccountingReview(result, {unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
      competence: competence.value + "-01", target}, null);
  });
}

/** @param {HTMLElement} article */
function appendAccountingDossier(article) {
  if (selectedFiscalEnvironment !== "homologation") return;
  if (bootstrapState?.projection?.accounting_dossier_available !== true) {
    const unavailable = document.createElement("p");
    unavailable.textContent = "Dossiê contábil indisponível neste ambiente.";
    unavailable.setAttribute("role", "status");
    article.append(unavailable);
    return;
  }
  const form = document.createElement("form");
  const heading = document.createElement("h3");
  heading.textContent = "Dossiê contábil para revisão";
  const note = document.createElement("p");
  note.textContent = "Simulação interna: PDF para assinatura humana, Excel, XMLs originais e manifesto de integridade. Não reconhece crédito nem autoriza operação fiscal.";
  const monthLabel = document.createElement("label");
  monthLabel.textContent = "Competência do dossiê";
  const month = document.createElement("input");
  month.type = "month";
  month.required = true;
  monthLabel.append(month);
  const consult = document.createElement("button");
  consult.type = "button";
  consult.textContent = "Consultar achados para dossiê";
  const choiceLabel = document.createElement("label");
  choiceLabel.textContent = "Achado para revisão";
  const choice = document.createElement("select");
  choice.required = true;
  choice.disabled = true;
  choiceLabel.append(choice);
  const submit = document.createElement("button");
  submit.textContent = "Exportar dossiê PDF/Excel/XML";
  submit.disabled = true;
  const feedback = document.createElement("p");
  feedback.setAttribute("role", "status");
  form.append(heading, note, monthLabel, consult, choiceLabel, submit, feedback);
  article.append(form);
  /** @type {{version: number, digest: string}|null} */
  let source = null;
  let generation = 0;
  const unit = selectedFiscalUnit;
  const active = () => form.isConnected && selectedFiscalUnit === unit
    && selectedFiscalEnvironment === "homologation";
  const clear = () => {
    source = null;
    choice.replaceChildren();
    choice.disabled = true;
    submit.disabled = true;
  };
  month.addEventListener("change", () => { generation++; clear(); feedback.textContent = ""; });
  consult.addEventListener("click", async () => {
    if (!active() || !month.reportValidity()) return;
    const request = ++generation;
    clear();
    consult.disabled = true;
    feedback.textContent = "Conferindo fontes revisadas...";
    try {
      const result = await api("/v1/portal/cognitive/economy/accounting-dossier/candidates", {
        method: "POST",
        headers: {"X-CSRF-Token": csrfToken()},
        body: JSON.stringify({unit_id: unit, environment: "homologation", competence: month.value + "-01"})
      });
      if (!active() || request !== generation) return;
      source = result.source;
      for (const finding of result.candidates) {
        const option = document.createElement("option");
        option.value = finding.finding_id;
        const cents = String(finding.estimated_cents);
        if (!/^\d+$/.test(cents)) throw new Error("Valor do achado inválido.");
        const amount = BigInt(cents);
        const reais = (amount / 100n).toLocaleString("pt-BR");
        const fraction = String(amount % 100n).padStart(2, "0");
        option.textContent = String(finding.tax).toUpperCase() + " | R$ " + reais + "," + fraction
          + " (" + cents + " centavos) | " + finding.finding_id.slice(0, 12);
        choice.append(option);
      }
      choice.disabled = submit.disabled = !choice.options.length;
      feedback.textContent = choice.options.length ? "Fonte revisada em " + result.as_of + ". Selecione o achado e exporte." : "Nenhum achado revisável nesta competência.";
    } catch (error) {
      if (active() && request === generation) {
        clear();
        feedback.textContent = error instanceof Error && "status" in error && error.status === 404
          ? "Dossiê indisponível neste ambiente." : errorMessage(error);
      }
    } finally {
      if (active()) consult.disabled = false;
    }
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!active() || !source || !choice.value || !month.reportValidity()) return;
    const request = ++generation;
    const body = JSON.stringify({
      unit_id: unit, environment: "homologation", competence: month.value + "-01",
      finding_id: choice.value, source_version: source.version, source_digest: source.digest
    });
    submit.disabled = consult.disabled = month.disabled = choice.disabled = true;
    feedback.textContent = "Gerando pacote e verificando integridade...";
    try {
      const send = () => fetch("/v1/portal/cognitive/economy/accounting-dossier/export", {
        credentials: "same-origin", method: "POST",
        headers: {"Content-Type": "application/json", "X-CSRF-Token": csrfToken()}, body
      });
      let response = await send();
      if (response.status === 403) {
        const detail = await response.json().catch(() => ({}));
        if (detail.detail?.code === "STEP_UP_REQUIRED") {
          if (!active() || request !== generation) return;
          if (!await requestStepUp()) {
            if (active() && request === generation) feedback.textContent = "Confirmação de segurança cancelada. Nenhum dossiê foi baixado.";
            return;
          }
          if (!active() || request !== generation) return;
          response = await send();
        }
      }
      if (!response.ok) {
        if (response.status === 409) {
          clear();
          throw new Error("Fonte desatualizada ou inválida. Atualize as fontes e consulte novamente.");
        }
        if (response.status === 503 || response.status === 404) {
          clear();
          throw new Error("Dossiê indisponível neste ambiente.");
        }
        if (response.status === 401) throw new Error("Sessão expirada. Entre novamente.");
        throw new Error("Dossiê bloqueado. Confira a autorização e a confirmação de segurança.");
      }
      if (response.headers.get("content-type")?.split(";")[0] !== "application/zip") {
        throw new Error("Formato de dossiê inválido. Nenhum arquivo foi baixado.");
      }
      const blob = await response.blob();
      if (!active() || request !== generation) return;
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url; link.download = "nfcore-dossie.zip";
      form.append(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      feedback.textContent = "Dossiê exportado. Revisão e assinatura do contador ainda pendentes.";
    } catch (error) {
      if (active() && request === generation) feedback.textContent = errorMessage(error);
    } finally {
      if (active() && request === generation) {
        consult.disabled = month.disabled = false;
        choice.disabled = submit.disabled = !source || !choice.options.length;
      }
    }
  });
}

/** @param {HTMLElement} article */
function appendHistoricalAudit(article) {
  const form = document.createElement("form");
  const heading = document.createElement("h3");
  heading.textContent = "Auditoria histórica de 60 meses";
  const note = document.createElement("p");
  note.textContent = "XMLs NF-e/NFC-e e apurações revisadas de PIS, Cofins e ICMS. Indícios de pagamento indevido não são créditos reconhecidos. Meses sem documentação permanecem indisponíveis.";
  const label = document.createElement("label");
  label.textContent = "Última competência encerrada";
  const end = document.createElement("input");
  end.type = "month";
  end.required = true;
  const now = new Date();
  const current = new Intl.DateTimeFormat("en-CA", {timeZone: "America/Sao_Paulo", year: "numeric", month: "2-digit"}).formatToParts(now);
  const year = Number(current.find(x => x.type === "year")?.value);
  const month = Number(current.find(x => x.type === "month")?.value);
  const previous = new Date(Date.UTC(year, month - 2, 1));
  end.max = previous.toISOString().slice(0, 7);
  end.value = end.max;
  label.append(end);
  const submit = document.createElement("button");
  submit.textContent = "Auditar histórico de 60 meses";
  const feedback = document.createElement("p");
  feedback.setAttribute("role", "status");
  const output = document.createElement("div");
  form.append(heading, note, label, submit, feedback, output);
  article.append(form);
  const formatter = new Intl.NumberFormat("pt-BR", {style:"currency", currency:"BRL"});
  /** @param {number|null|undefined} value */
  const money = value => value == null ? "Não disponível" : formatter.format(value / 100);
  const taxNames = {pis:"PIS", cofins:"Cofins", icms:"ICMS"};
  const states = {reviewed_scope:"Base revisada no recorte", partial_basis:"Cobertura parcial",
    issuer_history_unavailable:"Cadastro histórico indisponível", issuer_history_changed:"Cadastro histórico alterado",
    missing:"Sem evidências", insufficient_basis:"Base insuficiente", payment_unconfirmed:"Pagamento não conciliado",
    duplicate_receipt_in_window:"Comprovante duplicado na janela", mixed_difference:"Divergências mistas",
    potential_undue_payment:"Indício de pagamento indevido", no_difference:"Sem diferença no recorte",
    unresolved:"Tratamento não resolvido", possible_underassessment:"Possível insuficiência de apuração",
    assessment_difference_payment_unconfirmed:"Divergência sem pagamento comprovado",
    document_cancelled:"Documento cancelado", document_unresolved:"Situação documental não resolvida"};
  const reasons = {monophase_downstream:"Monofásico (revenda)", icms_substituted:"ICMS-ST substituído",
    icms_final_advance:"Antecipação final", pis_cofins_base_divergence:"Base de PIS/Cofins",
    reviewed_no_adjustment:"Sem ajuste no recorte revisado", unresolved_treatment:"Tratamento não resolvido",
    xml_assessment_mismatch:"XML e apuração divergentes", document_cancelled:"Documento cancelado",
    document_unresolved:"Situação não resolvida"};
  /** @param {string} value */
  const status = value => Reflect.get(states, value) || "Estado indisponível";
  /** @param {any} body */
  const query = body => api("/v1/portal/cognitive/economy/historical-audit", {
    method:"POST", headers:{"X-CSRF-Token":csrfToken()}, body:JSON.stringify(body),
  });
  let generation = 0;
  end.addEventListener("change", () => {
    generation++;
    output.replaceChildren();
    feedback.textContent = "Consulte a nova janela.";
  });
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!selectedFiscalUnit) { feedback.textContent = "Selecione uma unidade."; return; }
    const unit = selectedFiscalUnit, environment = selectedFiscalEnvironment;
    const competence = end.value + "-01";
    const token = ++generation;
    const active = () => token === generation && form.isConnected &&
      unit === selectedFiscalUnit && environment === selectedFiscalEnvironment;
    const body = {unit_id:unit, environment, competence};
    submit.disabled = end.disabled = true;
    feedback.textContent = "Consultando evidências revisadas…";
    output.replaceChildren();
    try {
      const report = await query(body);
      if (!active()) return;
      feedback.textContent = report.window_start.slice(0,7) + " a " + report.window_end.slice(0,7) +
        " · " + report.reviewed_months + "/60 competências reconciliadas no recorte · " + status(report.status);
      const totals = document.createElement("ul");
      for (const [tax, value] of Object.entries(/** @type {Record<string,any>} */ (report.partial_totals_by_tax))) {
        const li = document.createElement("li");
        li.textContent = Reflect.get(taxNames, tax) + " · Indícios em competências classificadas: " +
          money(value.paid_candidate_cents) + " · " + value.classified_months + "/60 meses. Não constitui saldo recuperável.";
        totals.append(li);
      }
      output.append(totals);
      const table = document.createElement("table");
      const caption = document.createElement("caption");
      caption.textContent = "Competências e evidências";
      table.append(caption);
      const head = document.createElement("thead"), hr = document.createElement("tr");
      for (const text of ["Competência", "Situação", "XMLs / itens", "Detalhes"]) {
        const th = document.createElement("th");
        th.scope = "col"; th.textContent = text; hr.append(th);
      }
      head.append(hr); table.append(head);
      const tbody = document.createElement("tbody");
      const detailBox = document.createElement("section");
      let detailGeneration = 0;
      for (const entry of report.months) {
        const tr = document.createElement("tr");
        for (const text of [entry.competence.slice(0,7), status(entry.status),
          entry.document_count == null ? "—" : entry.document_count + " / " + entry.item_count]) {
          const td = document.createElement("td"); td.textContent = text; tr.append(td);
        }
        const actionCell = document.createElement("td");
        if (entry.snapshot) {
          const button = document.createElement("button");
          button.type = "button";
          button.textContent = "Detalhar " + entry.competence.slice(0,7);
          actionCell.append(button);
          button.addEventListener("click", () => {
            if (!active()) return;
            const detailToken = ++detailGeneration;
            const title = document.createElement("h4");
            title.textContent = "Apuração " + entry.competence.slice(0,7);
            const evidence = document.createElement("p");
            evidence.textContent = "Versão " + entry.snapshot.version + " · SHA-256 " + entry.snapshot.digest +
              " · Revisão " + entry.review_reference + " · Evidência até " + entry.as_of;
            const groups = document.createElement("ul");
            for (const g of entry.groups) {
              const li = document.createElement("li");
              li.textContent = Reflect.get(taxNames,g.tax) + ": declarado " + money(g.declared_cents) +
                " · principal pago documentado " + money(g.observed_paid_cents) +
                " · devido no recorte revisado " + money(g.reviewed_due_cents) +
                " · indício " + money(g.paid_candidate_cents) + " · " + status(g.status) +
                " · " + (g.collection === "das_components" ? "Componente do DAS" : "Recolhimento direto");
              groups.append(li);
            }
            const pageBox = document.createElement("div");
            pageBox.setAttribute("role","status");
            const more = document.createElement("button");
            more.type = "button";
            more.textContent = "Próxima página de itens";
            more.hidden = true;
            detailBox.replaceChildren(title,evidence,groups,pageBox,more);
            /** @param {number} page */
            async function load(page) {
              more.disabled = true;
              pageBox.textContent = "Consultando itens e fontes…";
              try {
                const data = await query({...body, detail:{month:entry.competence,page,
                  snapshot_digest:entry.snapshot.digest,window_digest:report.window_digest}});
                if (!active() || detailToken !== detailGeneration) return;
                const list = document.createElement("ul");
                for (const item of data.rows) {
                  const li = document.createElement("li");
                  const text = document.createElement("p");
                  text.textContent = "Chave " + item.access_key + " · " +
                    (item.item_number == null ? (Reflect.get(reasons,item.reason) || item.reason) :
                      "Item " + item.item_number + " · NCM " + item.ncm + " · CFOP " + item.cfop +
                      " · " + Reflect.get(taxNames,item.tax) + " · " + (Reflect.get(reasons,item.reason) || item.reason) +
                      " · apurado " + money(item.declared_cents) + " · devido revisado " + money(item.reviewed_due_cents) +
                      " · diferença " + money(item.difference_cents) + " · " + status(item.status) +
                      " · indício " + money(item.paid_candidate_cents));
                  const ref = document.createElement("p");
                  ref.textContent = "XML SHA-256 " + item.xml_sha256 + " · Situação " + item.status_reference +
                    (item.assessment_reference ? " · Apuração " + item.assessment_reference : "");
                  li.append(text,ref);
                  for (const citation of [item.citation,item.base_citation]) {
                    if (!citation) continue;
                    const source = document.createElement("p");
                    source.textContent = citation.act + " · " + citation.provision + " · " +
                      citation.source_url + " · SHA-256 " + citation.source_sha256;
                    li.append(source);
                  }
                  list.append(li);
                }
                const pageLabel = document.createElement("p");
                pageLabel.textContent = "Página " + (data.page+1) + " de " + entry.pages;
                pageBox.replaceChildren(pageLabel,list);
                more.hidden = data.next_page == null;
                more.onclick = () => { if (data.next_page != null) void load(data.next_page); };
              } catch (error) {
                if (active() && detailToken === detailGeneration) {
                  pageBox.textContent = errorMessage(error) + " Consulte novamente a janela se as evidências mudaram.";
                  more.hidden = true;
                }
              } finally { more.disabled = false; }
            }
            if (entry.pages) void load(0);
            else pageBox.textContent = "Sem itens documentados nesta competência.";
          });
        } else actionCell.textContent = "—";
        tr.append(actionCell); tbody.append(tr);
      }
      table.append(tbody); output.append(table,detailBox);
    } catch (error) {
      if (active()) feedback.textContent = errorMessage(error);
    } finally { submit.disabled = end.disabled = false; }
  });
}


// T21 — a single workspace over the existing authenticated economy contracts.
let economyMonth = "";
let economyTab = "radar";

/** @param {unknown} value */
function economyMoney(value) {
  if (value === null || value === undefined ||
      (typeof value === "number" && !Number.isSafeInteger(value))) return "Não disponível";
  const raw = String(value);
  if (!/^-?\d+$/.test(raw)) return "Não disponível";
  const cents = BigInt(raw);
  const absolute = cents < 0n ? -cents : cents;
  return (cents < 0n ? "−" : "") + "R$ " + (absolute / 100n).toLocaleString("pt-BR") +
    "," + String(absolute % 100n).padStart(2, "0");
}

/** @param {any} amount */
function economyAmount(amount) {
  return "Principal " + economyMoney(amount?.principal_cents) +
    " · SELIC " + economyMoney(amount?.selic_cents);
}

/** @param {HTMLElement} parent @param {string} value @param {string} [className] */
function economyLine(parent, value, className = "") {
  const line = document.createElement("p");
  line.className = className;
  line.textContent = value;
  parent.append(line);
  return line;
}

/** @param {string} path @param {Record<string,unknown>} body @param {()=>boolean} [isCurrent] */
function economyRequest(path, body, isCurrent) {
  return api("/v1/portal/cognitive/economy/" + path, {
    method: "POST", headers: {"X-CSRF-Token": csrfToken()}, body: JSON.stringify(body),
    isCurrent,
  });
}

function renderEconomyCenter() {
  workspace.replaceChildren();
  const article = panel("Central de Economia Fiscal", "INTELIGÊNCIA FISCAL GOVERNADA");
  article.classList.add("economy-center");
  workspace.append(article);
  if (bootstrapState?.projection.economy_center_available !== true ||
      !bootstrapState.permissions.includes("audit.read")) {
    economyLine(article, "Esta área não está disponível no escopo autorizado.", "empty-state");
    return;
  }
  economyLine(article, "Resultados consultivos e simulações internas. Não constituem crédito reconhecido, autorização de emissão ou economia realizada.");
  const filters = document.createElement("section");
  filters.className = "economy-filters";
  appendFiscalFilters(filters, "fiscal-economy");
  const monthLabel = document.createElement("label");
  monthLabel.textContent = "Competência da Central";
  const period = document.createElement("input");
  period.type = "month";
  period.required = true;
  const parts = new Intl.DateTimeFormat("en-CA", {timeZone: "America/Sao_Paulo",
    year: "numeric", month: "2-digit"}).formatToParts(new Date());
  const year = Number(parts.find(p => p.type === "year")?.value);
  const month = Number(parts.find(p => p.type === "month")?.value);
  period.max = new Date(Date.UTC(year, month - 2, 1)).toISOString().slice(0, 7);
  period.value = economyMonth || period.max;
  economyMonth = period.value;
  monthLabel.append(period); filters.append(monthLabel); article.append(filters);
  if (!selectedFiscalUnit) {
    economyLine(article, "Nenhuma filial autorizada foi encontrada.", "empty-state");
    return;
  }
  const tabs = document.createElement("nav");
  tabs.className = "economy-tabs";
  tabs.setAttribute("aria-label", "Módulos da Central de Economia Fiscal");
  const section = document.createElement("section");
  section.className = "economy-section";
  const entries = [
    ["radar", "Radar de oportunidades"], ["recovery", "Recuperação e controle de créditos"],
    ["regimes", "Comparador de regimes"], ["reviews", "Governança contábil"],
    ["dossiers", "Dossiês contábeis"], ["icms-fund", "Fundo de Compensação do ICMS"],
    ["rtc-timeline", "Linha do tempo da reforma"],
    ["presumed-credit-review", "Revisão de crédito presumido"],
    ["cbenef-review", "Revisão de cBenef"],
  ];
  /** @param {string} id */
  function openTab(id) {
    economyTab = id;
    for (const button of tabs.querySelectorAll("button")) {
      button.setAttribute("aria-pressed", String(button.dataset.economyTab === id));
    }
    section.replaceChildren();
    const heading = document.createElement("h3");
    heading.textContent = entries.find(([key]) => key === id)?.[1] || "Central";
    section.append(heading);
    const scope = {unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment,
      competence: economyMonth + "-01"};
    economyLine(section, "Recorte: " + economyMonth + " · " +
      (scope.environment === "homologation" ? "Homologação" : "Produção — consulta de estado"));
    if (id === "radar") {
      appendOpportunityRadar(section);
    } else if (id === "recovery") {
      appendHistoricalAudit(section);
      appendPayrollRecovery(section, scope);
      appendRecoveryLedger(section, scope);
    } else if (id === "regimes") {
      if (economyMonth.slice(0, 4) !== "2026") {
        economyLine(section, "O comparador e simulador certificados cobrem 2026. Selecione uma competência de 2026.", "empty-state");
      } else {
        appendAnnualRegimeComparison(section);
        appendQuarterlySimulation(section);
        const quarter = section.querySelector("form:last-child select");
        if (quarter instanceof HTMLSelectElement) {
          const start = Math.floor((Number(economyMonth.slice(5)) - 1) / 3) * 3 + 1;
          quarter.value = "2026-" + String(start).padStart(2, "0") + "-01";
        }
      }
    } else if (id === "reviews") {
      economyLine(section, "Os pareceres de benefício também estão disponíveis diretamente no radar; os pareceres de regime, no comparador. Toda decisão é vinculada à evidência vigente.");
      appendAccountingReviewLookup(section);
    } else if (id === "dossiers") {
      if (scope.environment !== "homologation" || bootstrapState?.role !== "accountant" ||
          bootstrapState.projection.accounting_dossier_available !== true) {
        economyLine(section, "Dossiês disponíveis somente ao contador designado em homologação, com MFA.", "empty-state");
      } else {
        appendAccountingDossier(section);
        appendDossierLibrary(section, scope);
      }
    } else if (id === "icms-fund") {
      appendIcmsFund(section, scope);
    } else if (id === "rtc-timeline") {
      appendRtcTimeline(section, scope);
    } else if (id === "presumed-credit-review") {
      appendFiscalItemReview(section, scope);
    } else if (id === "cbenef-review") {
      appendFiscalItemReview(section, scope, true);
    }
    // The central filter sets all month controls. Existing individual screens
    // remain compatible; their query builders continue to use the same APIs.
    for (const control of section.querySelectorAll('input[type="month"]')) {
      if (control instanceof HTMLInputElement) {
        control.value = economyMonth;
        control.readOnly = true;
      }
    }
  }
  for (const [id, label] of entries) {
    const button = document.createElement("button");
    button.type = "button"; button.className = "ghost";
    button.dataset.economyTab = id; button.textContent = label;
    button.addEventListener("click", () => openTab(id));
    tabs.append(button);
  }
  period.addEventListener("change", () => {
    if (!period.reportValidity()) { period.value = economyMonth; return; }
    economyMonth = period.value;
    openTab(economyTab);
  });
  article.append(tabs, section);
  openTab(economyTab);
}

const ICMS_FUND_STATUS = {potential: "Indício de enquadramento (revisão humana obrigatória)",
  insufficient_basis: "Base insuficiente: faltam fatos revisados",
  not_applicable: "Fora do Fundo pelos fatos informados"};
const ICMS_FUND_FLAGS = [
  ["fixed_term", "Benefício por prazo certo"], ["conditioned", "Benefício oneroso (com condições)"],
  ["lc160_registration_deposit", "Registro e depósito da LC 160/2017"],
  ["lc160_art3_s2a", "Hipótese do § 2º-A do art. 3º da LC 160/2017"],
  ["conditions_met_timely", "Condições cumpridas no prazo"], ["zfm_alc", "Zona Franca ou ALC"],
  ["economic_repercussion_evidence", "Evidência de repercussão econômica"],
];

/** R1-RTC B9: jornada do Fundo de Compensação de Benefícios do ICMS (EC 132/2023, art. 12).
 * @param {HTMLElement} parent @param {{unit_id:string,environment:string,competence:string}} scope */
function appendIcmsFund(parent, scope) {
  const card = document.createElement("section");
  card.className = "economy-card";
  parent.append(card);
  economyLine(card, "Triagem e marcos registrados pelo contador. O NFCore não requer habilitação, não transmite nada à RFB e não estima valores do Fundo.");
  const feedback = document.createElement("p"); feedback.setAttribute("role", "status");
  const list = document.createElement("div"), detail = document.createElement("div");
  const load = document.createElement("button"); load.type = "button";
  load.textContent = "Consultar registros do Fundo";
  card.append(load, feedback, list, detail);
  const active = () => card.isConnected && selectedFiscalUnit === scope.unit_id &&
    selectedFiscalEnvironment === scope.environment && economyMonth + "-01" === scope.competence;
  /** @type {Record<string,string>} */
  let labels = {};
  /** @param {unknown} stage */
  const stageLabel = stage => labels[String(stage)] || "Etapa registrada: " + String(stage);
  /** @param {Record<string,unknown>} body */
  const call = body => economyRequest("icms-fund", {...scope, ...body}, active);

  /** @param {any} data */
  function show(data) {
    detail.replaceChildren();
    if (data.transmission_authorized !== false) throw new Error("Projeção do Fundo incompatível.");
    labels = data.stage_labels || labels;
    economyLine(detail, data.benefit_reference + " · " + data.uf, "economy-subtitle");
    economyLine(detail, Reflect.get(ICMS_FUND_STATUS, data.status) || "Situação: " + data.status);
    economyLine(detail, "Etapa atual: " + stageLabel(data.stage) + " · versão " + data.version +
      " · SHA-256 " + data.digest);
    const alert = data.result?.deadline_alert;
    if (alert) {
      economyLine(detail, "Prazo de habilitação até " + alert.deadline + " · " + alert.days_left +
        " dia(s) · fonte: material oficial da RFB", alert.level === "critical" ? "form-error" : "");
    }
    for (const reason of data.result?.reason_codes || []) economyLine(detail, "Motivo: " + reason);
    economyLine(detail, "Marcos", "economy-subtitle");
    if (!data.milestones.length) economyLine(detail, "Nenhum marco registrado.", "empty-state");
    for (const item of data.milestones) {
      economyLine(detail, stageLabel(item.stage) + " · " + item.on + " · evidência " +
        item.evidence_reference +
        (item.decision ? " · " + (item.decision === "granted" ? "deferida" : "indeferida") : "") +
        (item.amount_cents ? " · " + economyMoney(item.amount_cents) : ""));
    }
    const history = document.createElement("details"), summary = document.createElement("summary");
    summary.textContent = "Histórico de versões (" + data.history.length +
      (data.history_truncated ? ", mais recentes" : "") + ")";
    history.append(summary);
    for (const row of data.history) {
      economyLine(history, "v" + row.version + " · " + stageLabel(row.stage) + " · avaliado em " +
        row.assessed_on + " · SHA-256 " + row.digest);
    }
    detail.append(history);
    if (data.can_record === true && data.next_stage) appendMilestoneForm(data);
  }

  /** @param {any} data */
  function appendMilestoneForm(data) {
    const form = document.createElement("form");
    form.className = "economy-form";
    form.setAttribute("aria-label", "Registrar próximo marco do Fundo");
    economyLine(form, "Próximo marco: " + stageLabel(data.next_stage), "economy-subtitle");
    const on = document.createElement("input"); on.type = "date"; on.required = true;
    on.setAttribute("aria-label", "Data do marco");
    const evidence = document.createElement("input"); evidence.required = true;
    evidence.maxLength = 200; evidence.placeholder = "Referência da evidência (protocolo, despacho, extrato)";
    evidence.setAttribute("aria-label", "Referência da evidência do marco");
    form.append(on, evidence);
    /** @type {HTMLSelectElement|null} */
    let decision = null;
    /** @type {HTMLInputElement|null} */
    let amount = null;
    if (data.next_stage === "habilitation_decided") {
      decision = document.createElement("select");
      decision.setAttribute("aria-label", "Decisão da habilitação");
      for (const [value, text] of [["granted", "Deferida"], ["denied", "Indeferida"]]) {
        decision.append(new Option(text, value));
      }
      form.append(decision);
    }
    if (data.next_stage === "amount_received") {
      amount = document.createElement("input"); amount.required = true;
      amount.inputMode = "numeric"; amount.pattern = "[1-9][0-9]{0,14}";
      amount.placeholder = "Valor recebido em centavos";
      amount.setAttribute("aria-label", "Valor recebido em centavos");
      form.append(amount);
    }
    const submit = document.createElement("button"); submit.type = "submit";
    submit.textContent = "Registrar marco";
    form.append(submit);
    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (!active() || !form.reportValidity()) return;
      /** @type {Record<string,unknown>} */
      const milestone = {stage: data.next_stage, on: on.value,
        evidence_reference: evidence.value.trim()};
      if (decision) milestone.decision = decision.value;
      if (amount) milestone.amount_cents = Number(amount.value);
      submit.disabled = true;
      try {
        const updated = await call({action: "milestone", record_id: data.record_id, milestone});
        if (!active()) return;
        feedback.textContent = "Marco registrado com evidência. Nada foi transmitido.";
        show(updated); refresh();
      } catch (error) {
        if (active()) { feedback.textContent = errorMessage(error); submit.disabled = false; }
      }
    });
    detail.append(form);
  }

  /** @param {boolean} canRecord */
  function appendTriageForm(canRecord) {
    if (!canRecord) return;
    const form = document.createElement("form");
    form.className = "economy-form";
    form.setAttribute("aria-label", "Nova triagem do Fundo");
    economyLine(form, "Nova triagem de benefício de ICMS", "economy-subtitle");
    /** @param {string} label @param {HTMLElement} control */
    const field = (label, control) => {
      const wrap = document.createElement("label"); wrap.textContent = label;
      wrap.append(control); form.append(wrap); return control;
    };
    const uf = /** @type {HTMLInputElement} */ (field("UF", document.createElement("input")));
    uf.required = true; uf.maxLength = 2; uf.pattern = "[A-Za-z]{2}";
    const reference = /** @type {HTMLInputElement} */ (field("Ato do benefício", document.createElement("input")));
    reference.required = true; reference.maxLength = 200;
    const granted = /** @type {HTMLInputElement} */ (field("Concedido em", document.createElement("input")));
    granted.type = "date"; granted.required = true;
    /** @param {string} label */
    const triState = label => {
      const select = document.createElement("select");
      for (const [value, text] of [["", "Não informado"], ["true", "Sim"], ["false", "Não"]]) {
        select.append(new Option(text, value));
      }
      return /** @type {HTMLSelectElement} */ (field(label, select));
    };
    /** @type {Record<string,HTMLSelectElement>} */
    const flags = {};
    for (const [key, label] of ICMS_FUND_FLAGS) flags[key] = triState(label);
    /** @type {Record<string,HTMLSelectElement>} */
    const regularity = {rfb: triState("Regularidade RFB"), cadin: triState("Regularidade CADIN"),
      fgts: triState("Regularidade FGTS")};
    const review = /** @type {HTMLInputElement} */ (field("Referência da revisão", document.createElement("input")));
    review.required = true; review.maxLength = 200;
    /** @param {HTMLSelectElement} select */
    const value = select => select.value === "" ? null : select.value === "true";
    const submit = document.createElement("button"); submit.type = "submit";
    submit.textContent = "Registrar triagem";
    form.append(submit);
    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (!active() || !form.reportValidity()) return;
      /** @type {Record<string,unknown>} */
      const facts = {tax: "ICMS", uf: uf.value.toUpperCase(),
        benefit_reference: reference.value.trim(), granted_on: granted.value,
        review_reference: review.value.trim(),
        regularity: {rfb: value(regularity.rfb), cadin: value(regularity.cadin),
          fgts: value(regularity.fgts)}};
      for (const [key] of ICMS_FUND_FLAGS) facts[key] = value(flags[key]);
      submit.disabled = true;
      try {
        const saved = await call({action: "triage", facts});
        if (!active()) return;
        feedback.textContent = saved.created ? "Triagem registrada. Revisão humana obrigatória." :
          "Triagem idêntica já registrada; nada mudou.";
        show(saved); refresh();
      } catch (error) {
        if (active()) feedback.textContent = errorMessage(error);
      } finally { submit.disabled = false; }
    });
    list.append(form);
  }

  async function refresh() {
    try {
      const data = await call({action: "list"});
      if (!active()) return;
      if (data.transmission_authorized !== false || data.estimated_cents !== null) {
        throw new Error("Projeção do Fundo incompatível.");
      }
      list.replaceChildren();
      if (!data.records.length) economyLine(list, "Nenhuma triagem registrada para este emitente.", "empty-state");
      for (const row of data.records) {
        const open = document.createElement("button"); open.type = "button"; open.className = "ghost";
        open.textContent = row.benefit_reference + " · " + row.uf + " · " +
          (Reflect.get(ICMS_FUND_STATUS, row.status) || row.status) + " · " + stageLabel(row.stage);
        open.addEventListener("click", async () => {
          open.disabled = true;
          try {
            const view = await call({action: "view", record_id: row.record_id});
            if (active()) show(view);
          } catch (error) {
            if (active()) feedback.textContent = errorMessage(error);
          } finally { open.disabled = false; }
        });
        list.append(open);
      }
      if (data.truncated) economyLine(list, "Lista limitada aos registros mais recentes.");
      appendTriageForm(data.can_record === true);
    } catch (error) {
      if (active()) { list.replaceChildren(); feedback.textContent = errorMessage(error); }
    }
  }

  load.addEventListener("click", async () => {
    load.disabled = true; detail.replaceChildren();
    feedback.textContent = "Consultando registros do Fundo…";
    await refresh();
    if (active() && feedback.textContent === "Consultando registros do Fundo…") feedback.textContent = "";
    load.disabled = false;
  });
}

/** @param {HTMLElement} parent @param {{unit_id:string,environment:string,competence:string}} scope
 * @param {boolean} [cbenef] */
function appendFiscalItemReview(parent, scope, cbenef = false) {
  if (scope.environment !== "homologation") {
    economyLine(parent, "A revisão fiscal está disponível só em homologação.", "empty-state");
    return;
  }
  economyLine(parent, cbenef
    ? "Informe uma NF-e emitida pela unidade e um item. A consulta lê o cBenef e o CST do XML arquivado e confere a vigência no ES ou RS. Não autoriza emissão."
    : "Use o identificador de uma NF-e de aquisição arquivada e selecione o item. A consulta não reconhece crédito, não grava no controle de créditos e não transmite.");
  const form = document.createElement("form");
  form.className = "economy-card";
  const feedback = document.createElement("p");
  feedback.setAttribute("role", "status");
  const result = document.createElement("div");
  const active = () => form.isConnected && selectedFiscalUnit === scope.unit_id &&
    selectedFiscalEnvironment === scope.environment && economyMonth + "-01" === scope.competence;
  /** @param {string} label @param {HTMLInputElement | HTMLSelectElement} input */
  function field(label, input) {
    const wrapper = document.createElement("label");
    wrapper.append(label, input);
    form.append(wrapper);
    input.required = true;
  }
  const documentId = document.createElement("input");
  documentId.maxLength = 128;
  field("Identificador da NF-e no NFCore", documentId);
  const item = document.createElement("input");
  item.type = "number"; item.min = "1"; item.max = "990"; item.step = "1";
  field("Número do item", item);
  const code = document.createElement("input");
  code.pattern = "[0-9]{2}"; code.maxLength = 2; code.inputMode = "numeric";
  if (!cbenef) field("Código cCredPres", code);
  const tax = document.createElement("select");
  for (const taxId of ["CBS", "IBS"]) tax.add(new Option(taxId, taxId));
  if (!cbenef) field("Tributo", tax);
  const mode = document.createElement("select");
  mode.add(new Option("Por evento", "evento"));
  mode.add(new Option("Por documento", "documento"));
  if (!cbenef) field("Modalidade", mode);
  const submit = document.createElement("button");
  submit.type = "submit"; submit.textContent = "Conferir operação arquivada";
  form.append(submit);
  parent.append(form, feedback, result);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    feedback.textContent = "Consultando a prova da operação…";
    result.replaceChildren();
    submit.disabled = true;
    try {
      const data = await economyRequest(cbenef ? "cbenef-review" : "presumed-credit-review",
        {...scope, document_id: documentId.value.trim(), item_number: Number(item.value),
          ...(cbenef ? {} : {code: code.value, tax: tax.value, appropriation: mode.value}),
        }, active);
      if (!active()) return;
      if (cbenef) {
        if (data?.review_required !== true || data?.transmission_authorized !== false) {
          throw new Error("Resultado de revisão cBenef incompatível.");
        }
        economyLine(result, "Código, CST e vigência compatíveis com a tabela oficial consultada. Isso não autoriza emissão.");
        economyLine(result, data.uf + " · " + data.code + " · CST " + data.icms_cst +
          " · edição " + data.source_version + " · operação em " + data.operation_date);
        feedback.textContent = "";
        return;
      }
      if (data?.review_required !== true || data?.appropriation_authorized !== false ||
          data?.transmission_authorized !== false) throw new Error("Resultado de revisão incompatível.");
      economyLine(result, "NF-e e linha oficial compatíveis no recorte consultado. Crédito não reconhecido.");
      economyLine(result, "Item " + data.item_number + " · " + data.tax + " · cCredPres " +
        data.code + " · tabela " + data.table_version + " · operação em " + data.operation_date);
      economyLine(result, "Faltam prova do enquadramento legal, base e alíquota aprovadas.");
      if (data.payment_declaration_required !== false) {
        economyLine(result, "A comprovação do pagamento ou da sua exigência ainda precisa de revisão.");
      }
      feedback.textContent = "";
    } catch (error) {
      if (active()) feedback.textContent = errorMessage(error);
    } finally {
      submit.disabled = false;
    }
  });
}

const RTC_REGIME_LABELS = {SIMPLES: "Simples Nacional", MEI: "MEI", NORMAL: "Regime normal",
  LUCRO_PRESUMIDO: "Lucro Presumido", LUCRO_REAL: "Lucro Real"};
const RTC_SOURCE_LABELS = {federal_regime_declaration: "declaração do regime federal",
  profile_crt: "CRT do perfil (falta a declaração do regime federal)"};
const RTC_CELL_LABELS = {
  in_force: "Vigente", extinct: "Extinto", zero_rate_except_zfm: "Alíquota zero (exceto ZFM)",
  full_rate_fixed_in_law: "Alíquota integral da lei",
  "9/10_of_rate_fixed_in_law": "9/10 da alíquota da lei", "8/10_of_rate_fixed_in_law": "8/10 da alíquota da lei",
  "7/10_of_rate_fixed_in_law": "7/10 da alíquota da lei", "6/10_of_rate_fixed_in_law": "6/10 da alíquota da lei",
  das_share_transition_review_required: "Parcela no DAS: revisão do contador",
  simples_das_share_unchanged: "Parcela no DAS sem mudança",
  simei_fixed_amount_unchanged: "Valor fixo do SIMEI sem mudança",
  habilitation_window: "Prazo de habilitação", compensation_period: "Período de compensação",
  reference_rate_not_published: "Alíquota de referência ainda não publicada",
  not_effective_in_simples_2026: "Não se aplica ao Simples em 2026",
  mei_rules_not_modeled: "Regras do MEI ainda não modeladas",
  test_rate: "Alíquota de teste",
  regular: "Regime regular", election_evidence_required: "Falta a prova da opção do Simples",
  simples_unified: "Dentro do DAS", regular_separate: "Regime regular (opção do Simples)",
  mei_rules_not_modeled_mode: "Regras do MEI ainda não modeladas",
};
/** @param {unknown} value */
const rtcCell = value => value === null || value === undefined ? "—" :
  Reflect.get(RTC_CELL_LABELS, String(value)) || String(value);

/** R1-RTC C5: linha do tempo 2026–2033 da reforma para a empresa (EC 132/2023, ADCT 125–129).
 * @param {HTMLElement} parent @param {{unit_id:string,environment:string,competence:string}} scope */
function appendRtcTimeline(parent, scope) {
  const card = document.createElement("section");
  card.className = "economy-card";
  parent.append(card);
  economyLine(card, "Projeção informativa feita só com datas e fatores fixados na Constituição. Alíquotas ainda não publicadas aparecem como pendentes; nenhum valor é estimado. Revisão humana obrigatória.");
  const feedback = document.createElement("p"); feedback.setAttribute("role", "status");
  const result = document.createElement("div");
  const load = document.createElement("button"); load.type = "button";
  load.textContent = "Ver a linha do tempo da empresa";
  card.append(load, feedback, result);
  const active = () => card.isConnected && selectedFiscalUnit === scope.unit_id &&
    selectedFiscalEnvironment === scope.environment && economyMonth + "-01" === scope.competence;

  /** @param {any} data */
  function show(data) {
    result.replaceChildren();
    if (data.estimated_cents !== null || data.realized_cents !== null ||
        data.human_review_required !== true) throw new Error("Projeção da reforma incompatível.");
    economyLine(result, "Regime: " + (Reflect.get(RTC_REGIME_LABELS, data.regime) || data.regime) +
      " · fonte: " + (Reflect.get(RTC_SOURCE_LABELS, data.inputs.regime_source) || data.inputs.regime_source),
      "economy-subtitle");
    economyLine(result, "Tributos considerados pelo cadastro: " + data.inputs.taxes.join(", ") +
      ". O IPI não é presumido.");
    economyLine(result, data.status === "informative" ? "Situação: informativa." :
      "Situação: base insuficiente para concluir; veja as próximas providências.");
    const table = document.createElement("table");
    table.setAttribute("aria-label", "Linha do tempo da reforma por ano");
    const head = table.createTHead().insertRow();
    for (const title of ["Ano", "IBS/CBS", "IBS (UF / município)", "CBS", "PIS/Cofins", "ICMS", "ISS", "Fundo do ICMS"]) {
      const th = document.createElement("th"); th.scope = "col"; th.textContent = title; head.append(th);
    }
    const body = table.createTBody();
    for (const row of data.years) {
      const tr = body.insertRow();
      const ibs = row.ibs.state || row.ibs.municipal ?
        (row.ibs.state ? row.ibs.state + "%" : "—") + " / " + (row.ibs.municipal ? row.ibs.municipal + "%" : "—") :
        rtcCell(row.ibs.status);
      const cbs = row.cbs.rate ? row.cbs.rate + "% · " + rtcCell(row.cbs.status) : rtcCell(row.cbs.status);
      const mode = row.ibs_cbs_regime.mode === "mei_rules_not_modeled" ? "mei_rules_not_modeled_mode" :
        row.ibs_cbs_regime.mode;
      for (const cell of [String(row.year), rtcCell(mode), ibs, cbs, rtcCell(row.pis_cofins),
        rtcCell(row.icms), rtcCell(row.iss), rtcCell(row.icms_fund)]) {
        tr.insertCell().textContent = cell;
      }
    }
    result.append(table);
    economyLine(result, "Próximas providências", "economy-subtitle");
    if (!data.next_steps.length) economyLine(result, "Nenhuma providência pendente.", "empty-state");
    const list = document.createElement("ol");
    for (const step of data.next_steps) {
      const item = document.createElement("li"); item.textContent = step.text; list.append(item);
    }
    result.append(list);
    economyLine(result, "Fonte: " + data.source + " · versão " + data.engine_version);
  }

  load.addEventListener("click", async () => {
    load.disabled = true; result.replaceChildren();
    feedback.textContent = "Montando a linha do tempo…";
    try {
      const data = await economyRequest("rtc-timeline", {...scope}, active);
      if (!active()) return;
      show(data);
      feedback.textContent = "";
    } catch (error) {
      if (active()) feedback.textContent = errorMessage(error);
    } finally { load.disabled = false; }
  });
}

/** @param {HTMLElement} parent @param {{unit_id:string,environment:string,competence:string}} scope */
function appendPayrollRecovery(parent, scope) {
  if (scope.environment !== "homologation" || bootstrapState?.role !== "accountant" ||
      bootstrapState.projection.accounting_dossier_available !== true) return;
  const card = document.createElement("section");
  card.className = "economy-card";
  parent.append(card);
  const active = () => card.isConnected && selectedFiscalUnit === scope.unit_id &&
    selectedFiscalEnvironment === scope.environment && economyMonth + "-01" === scope.competence;
  const heading = document.createElement("h4");
  heading.textContent = "Auditoria previdenciária · INSS patronal";
  card.append(heading);
  economyLine(card, "Use a folha fechada de 2026 e o JSON revisado da competência. O lançamento é simulado e inclui o dossiê contábil. Apenas dados sintéticos.");
  const inputs = document.createElement("div");
  inputs.className = "economy-actions";
  const file = document.createElement("input"), review = document.createElement("input");
  file.type = "file"; file.accept = ".json,application/json"; file.style.maxWidth = "100%";
  file.setAttribute("aria-label", "Auditoria INSS em JSON");
  review.placeholder = "Referência do parecer"; review.required = true; review.maxLength = 128;
  review.setAttribute("aria-label", "Referência do parecer INSS");
  const preview = document.createElement("button"), post = document.createElement("button");
  preview.type = post.type = "button"; post.disabled = true;
  preview.textContent = "Conferir INSS"; post.textContent = "Registrar lote e dossiê";
  inputs.append(file, review, preview, post);
  const result = document.createElement("div"); result.setAttribute("aria-live","polite");
  card.append(inputs, result);
  /** @type {Record<string,unknown>|null} */
  let audit = null;
  let finding = "";
  file.onchange = () => { finding = ""; audit = null; post.disabled = true; result.replaceChildren(); };
  /** @param {boolean} commit */
  async function run(commit) {
    if (commit && (!finding || !audit || !review.reportValidity())) return;
    preview.disabled = post.disabled = file.disabled = review.disabled = true;
    try {
      if (!commit) {
        result.replaceChildren(); finding = ""; audit = null;
        const input = file.files?.[0];
        if (!input || input.size > 524288) throw new Error("Escolha o JSON da auditoria de até 512 KiB.");
        audit = JSON.parse(await input.text());
        if (!active()) return;
        if (audit?.competence !== scope.competence) throw new Error("A competência diverge do filtro da Central.");
      }
      const data = await economyRequest("payroll-recovery/" + (commit ? "post" : "preview"),
        {...scope, audit, ...(commit ? {selection:{finding_id:finding,review:review.value.trim()}} : {})}, active);
      if (!active()) return;
      if (data.simulation_only !== true || data.credit_recognized !== false) throw new Error("Resposta incompatível.");
      if (commit) {
        economyLine(result, (data.replay ? "Lote já registrado." : "Lote registrado.") +
          " Consulte a aba Dossiês contábeis e atualize o controle de créditos.");
        finding = ""; return;
      }
      economyLine(result, "Original " + economyMoney(data.original_cents) + " · Revisado " +
        economyMoney(data.corrected_cents) + " · Verbas excluídas " + economyMoney(data.excluded_cents));
      economyLine(result, "Diferença CPP " + economyMoney(data.cpp_delta) +
        " · Diferença RAT/FAP " + economyMoney(data.rat_delta));
      if (data.active_lots?.length) {
        economyLine(result, "A competência já tem lote de INSS. Consulte o controle de créditos e revise a necessidade de estorno antes de substituir o lote.");
        return;
      }
      if (data.status !== "potential") {
        economyLine(result, data.status === "payment_missing" ? "Falta o comprovante revisado." :
          data.status === "selic_unavailable" ? "SELIC indisponível para a data escolhida. Lançamento bloqueado." :
          "Sem recolhimento excedente comprovado.");
        return;
      }
      economyLine(result, "Principal " + economyMoney(data.principal_cents) + " · SELIC " +
        economyMoney(data.adjustment_cents) + " · Estimativa em " + data.as_of + " · " + economyMoney(data.estimated_cents));
      finding = data.finding_id; post.disabled = false;
    } catch (error) {
      finding = "";
      if (active()) economyLine(result, error instanceof SyntaxError ? "JSON inválido." : errorMessage(error), "form-error");
    } finally { preview.disabled = file.disabled = review.disabled = false; }
  }
  preview.onclick = () => void run(false);
  post.onclick = () => void run(true);
}

/** @param {HTMLElement} parent @param {{unit_id:string,environment:string,competence:string}} scope */
function appendRecoveryLedger(parent, scope) {
  const section = document.createElement("section");
  section.className = "economy-card";
  const heading = document.createElement("h4"); heading.textContent = "Créditos e restituições — controle T18/T19";
  section.append(heading); parent.append(section);
  if (scope.environment !== "homologation" ||
      bootstrapState?.projection.economy_recovery_available !== true) {
    economyLine(section, "Controle de créditos disponível somente em homologação interna.", "empty-state");
    return;
  }
  const load = document.createElement("button"); load.type = "button";
  load.textContent = "Consultar recuperação e controle de créditos";
  const feedback = document.createElement("p"); feedback.setAttribute("role", "status");
  const output = document.createElement("div");
  section.append(load, feedback, output);
  const active = () => section.isConnected && scope.unit_id === selectedFiscalUnit &&
    scope.environment === selectedFiscalEnvironment && scope.competence === economyMonth + "-01";
  const names = {identified:"Identificado", available:"Disponível no controle de créditos",
    reserved:"Reservado", compensated:"Compensado", reversed:"Estornado", restituted:"Restituído",
    released:"Liberado", compensation_reversed:"Compensação estornada",
    restitution_reversed:"Restituição estornada", selic_revalued:"Revaloração SELIC",
    selic_residue_disposed:"Tratamento de resíduo SELIC", requested:"Solicitado",
    transmitted:"Transmitido (simulado)", approved:"Aprovado", denied:"Negado",
    homologated:"Homologado (simulado)", granted:"Deferido", paid:"Pago (simulado)",
    cancelled:"Cancelado", invalidated:"Invalidado", withdrawn:"Retirado",
    request:"Solicitação", transmit:"Transmissão simulada", deny:"Negação",
    approve:"Aprovação", pay:"Pagamento simulado", cancel:"Cancelamento",
    reverse:"Estorno", release:"Liberação", invalidate:"Invalidação",
    withdraw_granted:"Retirada de deferimento", review_revaluation:"Revisão de revaloração",
    apply_revaluation:"Aplicação de revaloração", dispose_residue:"Tratamento de resíduo",
    reject:"Rejeição", potential:"Indício revisado", insufficient_basis:"Base insuficiente"};
  /** @param {unknown} key */
  const label = key => Reflect.get(names, String(key)) || "Estado registrado: " + String(key);
  load.addEventListener("click", async () => {
    load.disabled = true; output.replaceChildren();
    feedback.textContent = "Revalidando históricos, saldos e vínculos fiscais…";
    try {
      const data = await economyRequest("recovery", scope);
      if (!active()) return;
      if (data.simulation_only !== true || data.credit_recognized !== false ||
          data.competence !== scope.competence) throw new Error("Projeção fiscal incompatível.");
      feedback.textContent = "Histórico verificado. Valores de simulação; nenhum crédito reconhecido.";
      economyLine(output, "Achados revisados — T17", "economy-subtitle");
      if (data.findings_status !== "reviewed") {
        economyLine(output, "Fonte atual indisponível ou precisa de revisão. Não equivale a valor zero.", "empty-state");
      } else if (!data.findings.length) {
        economyLine(output, "Nenhum achado na fonte revisada.", "empty-state");
      }
      for (const finding of data.findings) {
        economyLine(output, String(finding.tax).toUpperCase() + " · " + label(finding.status) +
          " · " + economyMoney(finding.estimated_cents) + " · " + finding.finding_id.slice(0, 12));
      }
      economyLine(output, "Saldos por tributo na competência", "economy-subtitle");
      if (!Object.keys(data.by_tax).length) economyLine(output, "Nenhum lote registrado no recorte.", "empty-state");
      for (const [tax, accounts] of Object.entries(/** @type {Record<string,Record<string,any>>} */ (data.by_tax))) {
        const card = document.createElement("section"); card.className = "economy-card";
        economyLine(card, tax.toUpperCase(), "economy-subtitle");
        for (const [account, amount] of Object.entries(accounts)) {
          economyLine(card, label(account) + " · " + economyAmount(amount));
        }
        output.append(card);
      }
      if (data.capacity?.alerts?.length) {
        economyLine(output, "Atenção: " + data.capacity.alerts.length +
          " alerta(s) de capacidade no escopo completo. Consulte as margens antes de novas operações.", "form-error");
      }
      if (data.selic_reconciliation.length) {
        economyLine(output, "Diagnóstico de conciliação SELIC", "economy-subtitle");
        for (const item of data.selic_reconciliation) {
          economyLine(output, String(item.tax).toUpperCase() + " · diferença diagnosticada " +
            economyMoney(item.signed_residual_cents) + " · " +
            (item.status === "balanced" ? "conciliado" : "revisão necessária") +
            " · Não é crédito adicional.");
        }
      }
      economyLine(output, "Movimentações e casos de recuperação", "economy-subtitle");
      for (const lot of data.lots) {
        const detail = document.createElement("details"), summary = document.createElement("summary");
        summary.textContent = String(lot.tax).toUpperCase() + " · Lote " +
          lot.finding_id.slice(0, 12) + " · " + lot.events.length + " evento(s)";
        detail.append(summary);
        for (const event of lot.events) {
          economyLine(detail, "v" + event.version + " · " + label(event.movement) +
            " · " + economyAmount(event.amount) + " · SHA-256 " + event.digest);
        }
        if (lot.tax === "inss" && lot.events.length === 1 && bootstrapState?.role === "accountant" &&
            bootstrapState.projection.accounting_dossier_available === true) {
          const reason = document.createElement("input"), undo = document.createElement("button");
          reason.required = true; reason.maxLength = 128; reason.placeholder = "Referência do estorno";
          reason.setAttribute("aria-label","Referência do estorno INSS");
          undo.type = "button"; undo.textContent = "Estornar lote INSS";
          undo.onclick = async () => {
            if (!active() || !reason.reportValidity() || !window.confirm("Estornar integralmente este lote simulado?")) return;
            undo.disabled = true;
            try {
              await economyRequest("payroll-recovery/reverse",
                {...scope,finding_id:lot.finding_id,review:reason.value.trim()},active);
              if (active()) load.click();
            } catch (error) {
              if (active()) { feedback.textContent = errorMessage(error); undo.disabled = false; }
            }
          };
          detail.append(reason,undo);
        }
        output.append(detail);
      }
      for (const item of data.cases) {
        const detail = document.createElement("details"), summary = document.createElement("summary");
        summary.textContent = (item.kind === "restitution" ? "Restituição" : "Compensação") +
          " · " + label(item.status) + " · Caso " + item.case_id.slice(0, 12);
        detail.append(summary);
        if (item.alert) economyLine(detail, "Prazo: " + item.alert.days_remaining +
          " dia(s) restantes · " + (item.alert.severity === "overdue" ? "vencido" : "atenção"));
        for (const event of item.events) economyLine(detail, "v" + event.version + " · " +
          label(event.action) + " · SHA-256 " + event.digest);
        output.append(detail);
      }
      if (!data.cases.length && !data.lots.length) economyLine(output, "Sem movimentações nesta competência.", "empty-state");
    } catch (error) {
      if (active()) { output.replaceChildren(); feedback.textContent = errorMessage(error); }
    } finally { load.disabled = false; }
  });
}

/** @param {HTMLElement} parent @param {{unit_id:string,environment:string,competence:string}} scope */
function appendDossierLibrary(parent, scope) {
  const library = document.createElement("section"); library.className = "economy-card";
  const heading = document.createElement("h4"); heading.textContent = "Biblioteca de dossiês arquivados";
  library.append(heading);
  economyLine(library, "Somente seus dossiês deste escopo e competência. Excluir da biblioteca registra uma exclusão lógica: a prova fiscal original permanece imutável e fora dos agregados econômicos.");
  const refresh = document.createElement("button"); refresh.type = "button";
  refresh.textContent = "Consultar dossiês arquivados";
  const feedback = document.createElement("p"); feedback.setAttribute("role", "status");
  const results = document.createElement("div"); results.className = "economy-library";
  library.append(refresh, feedback, results); parent.append(library);
  const active = () => library.isConnected && scope.unit_id === selectedFiscalUnit &&
    scope.environment === selectedFiscalEnvironment && scope.competence === economyMonth + "-01";
  let generation = 0;
  /** @param {number} offset @param {string} [successMessage] */
  async function load(offset, successMessage) {
    const request = ++generation;
    refresh.disabled = true; results.replaceChildren();
    feedback.textContent = "Consultando arquivos vinculados à sessão…";
    try {
      const report = await economyRequest("accounting-dossier/library", {...scope, offset},
        () => active() && request === generation);
      if (!active() || request !== generation) return;
      feedback.textContent = successMessage || (report.items.length ?
        "Dossiês localizados no recorte." : "Nenhum dossiê arquivado.");
      for (const item of report.items) {
        const card = document.createElement("section"); card.className = "economy-card";
        economyLine(card, "Dossiê " + item.dossier_id.slice(-12) + " · v" + item.version +
          " · Achado " + item.finding_id.slice(0, 12), "economy-subtitle");
        economyLine(card, "SHA-256 " + item.digest + " · " + item.bytes + " bytes");
        if (item.excluded) {
          economyLine(card, "Excluído da biblioteca ativa · " + item.exclusion_reason +
            " · Evidência preservada.", "empty-state");
          results.append(card); continue;
        }
        const preview = document.createElement("button"); preview.type = "button";
        preview.textContent = "Visualizar dossiê";
        const download = document.createElement("button"); download.type = "button";
        download.textContent = "Baixar pacote ZIP";
        const reasonLabel = document.createElement("label");
        reasonLabel.textContent = "Motivo da exclusão lógica";
        const reason = document.createElement("input"); reason.minLength = 5; reason.maxLength = 240;
        reasonLabel.append(reason);
        const exclude = document.createElement("button"); exclude.type = "button";
        exclude.className = "danger"; exclude.textContent = "Excluir da biblioteca"; exclude.disabled = true;
        const message = document.createElement("p"); message.setAttribute("role", "status");
        const detail = document.createElement("div");
        const buttons = document.createElement("div"); buttons.className = "economy-actions";
        buttons.append(preview, download);
        card.append(buttons, detail, reasonLabel, exclude, message); results.append(card);
        const selection = {...scope, dossier_id:item.dossier_id, version:item.version, digest:item.digest};
        const stillCurrent = () => active() && card.isConnected && request === generation;
        const busy = (/** @type {boolean} */ value) => {
          preview.disabled = download.disabled = reason.disabled = value;
          exclude.disabled = value || reason.value.trim().length < 5;
        };
        reason.addEventListener("input", () => { exclude.disabled = reason.value.trim().length < 5; });
        preview.addEventListener("click", async () => {
          busy(true); detail.replaceChildren(); message.textContent = "Verificando o arquivo original…";
          try {
            const view = await economyRequest("accounting-dossier/library/preview", selection, stillCurrent);
            if (!stillCurrent()) return;
            if (view.digest !== selection.digest || view.credit_recognized !== false) {
              throw new Error("Arquivo incompatível com a seleção.");
            }
            economyLine(detail, String(view.tax).toUpperCase() + " · Estimativa documental " +
              economyMoney(view.estimated_cents) + " (não agrega ao saldo econômico).");
            economyLine(detail, view.opinion.status);
            const files = document.createElement("ul");
            for (const file of view.files) {
              const li = document.createElement("li");
              li.textContent = file.path + " · " + file.bytes + " bytes · SHA-256 " + file.sha256;
              files.append(li);
            }
            detail.append(files); message.textContent = "Conteúdo e manifesto verificados.";
          } catch (error) { if (stillCurrent()) message.textContent = errorMessage(error); }
          finally { busy(false); }
        });
        download.addEventListener("click", async () => {
          busy(true); message.textContent = "Verificando e baixando o arquivo original…";
          try {
            const send = () => fetch("/v1/portal/cognitive/economy/accounting-dossier/library/download", {
              method:"POST", credentials:"same-origin", headers:{"Content-Type":"application/json",
                "X-CSRF-Token":csrfToken()}, body:JSON.stringify(selection),
            });
            let response = await send();
            if (response.status === 403) {
              const error = await response.json().catch(() => ({}));
              if (error.detail?.code === "STEP_UP_REQUIRED") {
                if (!stillCurrent() || !await requestStepUp() || !stillCurrent()) {
                  if (stillCurrent()) message.textContent = "Confirmação de segurança cancelada.";
                  return;
                }
                response = await send();
              }
            }
            if (!response.ok || response.headers.get("content-type")?.split(";")[0] !== "application/zip") {
              throw new Error("Arquivo bloqueado: atualize a biblioteca e confira a autorização.");
            }
            const blob = await response.blob();
            if (!stillCurrent()) return;
            const url = URL.createObjectURL(blob), link = document.createElement("a");
            link.href = url; link.download = "nfcore-dossie-v" + item.version + ".zip";
            card.append(link); link.click(); link.remove();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
            message.textContent = "Dossiê original baixado.";
          } catch (error) { if (stillCurrent()) message.textContent = errorMessage(error); }
          finally { busy(false); }
        });
        exclude.addEventListener("click", async () => {
          if (!reason.reportValidity() || reason.value.trim().length < 5) return;
          busy(true); message.textContent = "Registrando exclusão lógica…";
          try {
            const result = await economyRequest("accounting-dossier/library/exclude",
              {...selection, reason:reason.value.trim()}, stillCurrent);
            if (!stillCurrent()) return;
            if (result.excluded !== true || result.archive_preserved !== true) {
              throw new Error("Exclusão não confirmada.");
            }
            await load(offset, "Exclusão lógica registrada. Evidência original preservada.");
          } catch (error) { if (stillCurrent()) message.textContent = errorMessage(error); }
          finally { busy(false); }
        });
      }
      const navigation = document.createElement("div"); navigation.className = "economy-actions";
      if (offset > 0) {
        const back = document.createElement("button"); back.type = "button"; back.textContent = "Página anterior";
        back.onclick = () => void load(offset - 50); navigation.append(back);
      }
      if (report.next_offset !== null) {
        const next = document.createElement("button"); next.type = "button"; next.textContent = "Próxima página";
        next.onclick = () => void load(report.next_offset); navigation.append(next);
      }
      results.append(navigation);
    } catch (error) {
      if (active() && request === generation) { results.replaceChildren(); feedback.textContent = errorMessage(error); }
    } finally { if (request === generation) refresh.disabled = false; }
  }
  refresh.addEventListener("click", () => void load(0));
}

/** @param {HTMLElement} article */
function appendPayroll(article) {
  const generation = surfaceGeneration;
  const panel = document.createElement("section");
  panel.className = "erp-center dp-panel";
  const heading = document.createElement("h3");
  heading.textContent = "Folha de pagamento · Cadastros";
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  const unit = document.createElement("select");
  unit.setAttribute("aria-label", "Unidade da folha");
  for (const item of authorizedFiscalUnits().filter(u => u.environments.includes("homologation"))) {
    unit.add(new Option(item.display_name + " · " + item.unit_id, item.unit_id));
  }
  const load = document.createElement("button");
  load.type = "button"; load.textContent = "Consultar folha";
  const content = document.createElement("div");
  panel.append(heading, "Homologação · Dados sintéticos, sem transmissão ou pagamento", unit, load, status, content);
  article.append(panel);
  if (!unit.value) {
    status.textContent = "Nenhuma unidade habilitada para homologação.";
    load.disabled = true;
    return;
  }
  let epoch = 0;
  unit.onchange = () => { epoch++; content.replaceChildren(); status.textContent = ""; };
  /** @param {Record<string,unknown>|null} change */
  async function refresh(change = null) {
    const id = ++epoch, selected = unit.value;
    const current = () => generation === surfaceGeneration && id === epoch && panel.isConnected && unit.value === selected;
    const url = "/v1/portal/payroll?" + new URLSearchParams({unit_id:selected});
    status.textContent = change ? "Gravando…" : "Consultando…";
    load.disabled = unit.disabled = true;
    const controls = content.querySelectorAll("fieldset");
    controls.forEach(f => { f.disabled = true; });
    let saved = false;
    try {
      if (change) {
        await api(url,{method:"POST", headers:{"X-CSRF-Token":csrfToken()}, body:JSON.stringify(change), isCurrent:current});
        saved = true;
        if (!current()) return;
        content.replaceChildren();
      }
      const data = await api(url,{isCurrent:current});
      if (!current()) return;
      content.replaceChildren();
      status.textContent = (saved ? "Alteração registrada. " : "") + data.records.length + " cadastros ativos.";
      render(data);
    } catch (error) {
      if (current()) status.textContent = saved ? "Gravação confirmada. Consulte novamente para atualizar." :
        error instanceof Error ? error.message : "Falha na consulta.";
    } finally {
      if (current()) {
        unit.disabled = load.disabled = false;
        controls.forEach(f => { f.disabled = false; });
      }
    }
  }
  load.onclick = () => void refresh();
  /** @param {{records: Array<{record:Record<string,any>,revision:number}>, natures:Array<{code:string,name:string,start:string,end:string|null}>}} data */
  function render(data) {
    const tools = document.createElement("fieldset");
    const cards = document.createElement("div");
    cards.className = "erp-cards";
    const form = document.createElement("form");
    const fields = document.createElement("fieldset");
    form.append(fields); content.append(tools,form);
    const kinds = {clt:"CLT",pro_labore:"Sócio / pró-labore",rpa:"RPA",intermittent:"Intermitente",apprentice:"Aprendiz",intern:"Estágio"};
    const pay = {fixed:"Fixo",hourly:"Horista",commission:"Comissionado"};
    const categories = {worker:"Trabalhador",contract:"Vínculo",rubric:"Rubrica"};
    /** @param {HTMLElement} parent @param {string} text @param {()=>void} run */
    function action(parent,text,run) {
      const b = document.createElement("button");
      b.type = "button"; b.textContent = text; b.onclick = run; parent.append(b);
    }
    /** @param {string} category @param {Record<string,any>} item */
    function edit(category,item={},revision=0) {
      fields.replaceChildren();
      const legend = document.createElement("legend");
      legend.textContent = (revision ? "Editar " : "Novo cadastro · ") + Reflect.get(categories,category);
      fields.append(legend);
      /** @param {string} key @param {string} text @param {string} type */
      function input(key,text,type="text") {
        const label = document.createElement("label"), control = document.createElement("input");
        label.textContent = text; control.type = type; control.required = key !== "end";
        control.value = item[key] || ""; control.maxLength = key === "code" ? 64 : 120;
        label.append(control); fields.append(label); return control;
      }
      /** @param {string} key @param {string} text @param {string[][]} choices */
      function select(key,text,choices) {
        const label = document.createElement("label"), control = document.createElement("select");
        label.textContent = text; control.required = true; control.add(new Option("Selecione",""));
        for (const [value,caption] of choices) control.add(new Option(caption,value));
        control.value = item[key] || ""; label.append(control); fields.append(label); return control;
      }
      const code = input("code","Código interno"), name = input("name","Nome");
      code.pattern = "[A-Za-z0-9][A-Za-z0-9_.\\-]{0,63}"; code.readOnly = revision > 0;
      const start = category !== "worker" && input("start","Início","date");
      const end = category !== "worker" && input("end","Término (opcional)","date");
      const worker = category === "contract" && select("worker","Trabalhador vinculado",data.records
        .filter(r=>r.record.category==="worker").map(r=>[r.record.code,r.record.name+" · "+r.record.code]));
      if (worker) worker.disabled = revision > 0;
      const kind = category === "contract" && select("kind","Tipo do vínculo",Object.entries(kinds));
      const nature = category === "rubric" && select("nature","Natureza eSocial · Tabela 03",
        data.natures.map(n=>[n.code,n.code+" · "+n.name+" · "+n.start+" a "+(n.end||"vigente")]));
      if (kind) for (const [value,text] of Object.entries(pay)) {
        const box = input(value,text,"checkbox"); box.value = value; box.required = false;
        box.checked = item.bases?.includes(value) || false;
      }
      const save = document.createElement("button"); save.type = "submit"; save.textContent = "Salvar cadastro";
      fields.append(save); action(fields,"Cancelar",()=>fields.replaceChildren());
      if (revision) action(fields,"Arquivar",()=>{
        if (window.confirm("Arquivar "+code.value+"? O histórico será preservado e o código não poderá ser reutilizado.")) {
          void refresh({category,code:code.value,revision});
        }
      });
      form.onsubmit = event=>{
        event.preventDefault();
        const record = {category,code:code.value,name:name.value};
        if (start && end) Object.assign(record,{start:start.value,end:end.value||null});
        if (nature) Object.assign(record,{nature:nature.value});
        if (worker && kind) {
          const bases = Array.from(fields.querySelectorAll('input:checked'), el=>/** @type {HTMLInputElement} */(el).value);
          if (!bases.length) { status.textContent = "Selecione um componente da remuneração."; return; }
          Object.assign(record,{worker:worker.value,kind:kind.value,bases});
        }
        void refresh({record,revision});
      };
      name.focus();
    }
    for (const [category,label] of Object.entries(categories)) action(tools,"Cadastrar · "+label,()=>edit(category));
    const obligations=document.createElement("details");
    const summary=document.createElement("summary");
    summary.textContent="Obrigações · DCTFWeb, FGTS Digital e rendimentos";
    const info=document.createElement("p");
    info.textContent="Homologação interna · Sem envio ou pagamento. Use centavos inteiros e referências sintéticas. Confira o recorte de débitos da folha antes de fechar.";
    const monthly=document.createElement("form"), group=document.createElement("fieldset");
    const annual=document.createElement("form"), yearGroup=document.createElement("fieldset");
    monthly.append(group); annual.append(yearGroup);
    const feedback=document.createElement("p");
    feedback.setAttribute("aria-live","polite");
    const result=document.createElement("div");
    result.className="erp-cards";
    obligations.append(summary,info,monthly,result,feedback,annual); content.append(obligations);
    const selectedUnit=unit.value, renderId=epoch;
    const valid=()=>obligations.isConnected && selectedUnit===unit.value &&
      renderId===epoch && surfaceGeneration===generation;
    /** @param {HTMLFieldSetElement} parent @param {string} caption @param {string} [type] */
    function control(parent,caption,type="text"){
      const label=document.createElement("label"), box=document.createElement("input");
      box.type=type; box.required=true;
      if(type==="number"){box.min="0";box.step="1";box.max="1000000000000";}
      if(type==="month"){box.min="2026-01";box.max="2026-12";}
      label.append(caption,box);parent.append(label);return box;
    }
    const clock=document.createElement("details"), clockTitle=document.createElement("summary");
    clockTitle.textContent="Ponto e benefícios · folha mensal";
    const clockGroup=document.createElement("fieldset"), clockNote=document.createElement("p");
    clockNote.textContent="Importe o fechamento mensal em JSON com marcações diurnas ou descontos revisados. O saldo vem da competência anterior do mesmo vínculo em 2026. Apenas homologação. Para a auditoria prévia, inclua review.esocial e review.factor_r no JSON mensal. Use apenas dados sintéticos.";
    const clockFile=control(clockGroup,"Folha com ponto e benefícios (.json)","file");
    clockFile.accept=".json,application/json";
    const afdFile=control(clockGroup,"AFD 004 sintético · REP-A ou REP-P (opcional)","file");
    afdFile.required=false;afdFile.accept=".txt,.afd";
    const afdInfo=document.createElement("p");
    afdInfo.textContent="Para importar o AFD mensal, inclua afd_bindings no JSON (CPF sintético para código de vínculo) e deixe as marcações vazias. Limite de 2 MiB. A assinatura P7S não é validada.";
    clockGroup.append(afdInfo);
    const clockStatus=document.createElement("p");
    clockStatus.setAttribute("aria-live","polite");
    const commitClock=document.createElement("button");
    commitClock.type="button";commitClock.textContent="Confirmar folha mensal";commitClock.disabled=true;
    let clockDigest="";
    const simple=control(clockGroup,"Preencher salário fixo de um único vínculo","checkbox");
    simple.required=false;
    const fixedForm=document.createElement("fieldset");
    fixedForm.className="dp-grid";fixedForm.hidden=fixedForm.disabled=true;clockGroup.append(fixedForm);
    const fixedMonth=control(fixedForm,"Mês do salário","month");
    const fixedVersion=control(fixedForm,"Revisão da folha (0 na primeira vez)","number");
    fixedVersion.value="0";
    /** @param {string} category */
    const codes=category=>data.records.filter(x=>x.record.category===category).map(x=>String(x.record.code));
    const fixedContract=choose(fixedForm,"Vínculo com salário fixo",codes("contract"));
    const fixedRubric=choose(fixedForm,"Rubrica salarial",codes("rubric"));
    const salary=control(fixedForm,"Salário em centavos","number");
    const dependents=control(fixedForm,"Dependentes para IRRF","number");
    const socialBase=control(fixedForm,"Base previdenciária anterior em centavos","number");
    const termsReview=control(fixedForm,"Referência da análise de encargos");
    const cpp=control(fixedForm,"CPP em pontos-base","number"),rat=control(fixedForm,"RAT em pontos-base","number");
    const fap=control(fixedForm,"FAP × 10.000","number"),other=control(fixedForm,"Terceiros em pontos-base","number");
    const paidMonth=control(fixedForm,"Mês do pagamento (opcional)","month");
    const evidence=control(fixedForm,"Comprovante sintético do pagamento (opcional)");
    paidMonth.required=evidence.required=false;
    function fixedRequest(){
      /** @param {string} category @param {string} code */
      function lookup(category,code){
        const row=data.records.find(x=>x.record.category===category&&x.record.code===code);
        if(!row)throw new Error("Confira os cadastros da unidade.");
        return row;
      }
      const contract=lookup("contract",fixedContract.value),rubric=lookup("rubric",fixedRubric.value);
      const person=lookup("worker",contract.record.worker);
      if(Boolean(paidMonth.value)!==Boolean(evidence.value.trim()))throw new Error("Informe mês e comprovante juntos.");
      return {competence:fixedMonth.value+"-01",revision:fixedVersion.valueAsNumber,
        terms:{review:termsReview.value,cpp_bps:cpp.valueAsNumber,rat_bps:rat.valueAsNumber,
          fap_10000:fap.valueAsNumber,third_party_bps:other.valueAsNumber},
        pay:[{contract:fixedContract.value,revision:contract.revision,rubric:fixedRubric.value,
          rubric_revision:rubric.revision,fixed:salary.valueAsNumber}],
        people:[{worker:contract.record.worker,revision:person.revision,dependents:dependents.valueAsNumber,
          prior_social_base:socialBase.valueAsNumber}],
        ...(paidMonth.value?{wages_paid:{month:paidMonth.value+"-01",evidence:evidence.value.trim()}}:{})};
    }
    function resetClock(){
      clockDigest="";commitClock.disabled=true;clockStatus.textContent="";
      fixedForm.hidden=fixedForm.disabled=!simple.checked;
      clockFile.disabled=afdFile.disabled=simple.checked;
    }
    clockGroup.oninput=clockGroup.onchange=resetClock;
    /** @param {boolean} close */
    async function clockRun(close){
      if(!(simple.checked?Array.from(fixedForm.querySelectorAll("input,select")).every(el=>!(el instanceof HTMLInputElement||el instanceof HTMLSelectElement)||el.reportValidity()):clockFile.reportValidity()) || !valid() || (close&&!clockDigest))return;
      clockGroup.disabled=true;
      const previous=clockDigest;
      clockDigest="";commitClock.disabled=true;
      try{
        const data=simple.checked?fixedRequest():await readFile(clockFile);
        if(!valid())return;
        const review=data.review===undefined?{}:data.review;
        delete data.review;
        const afd=simple.checked?undefined:afdFile.files?.[0];
        let operation=close?"close-reviewed":"audit";
        let payload=close?{request:data,digest:previous}:{...data,review};
        if(afd){
          if(afd.size>2097152||!data.afd_bindings)throw new Error("Confira o tamanho do AFD e o mapa afd_bindings.");
          const bindings=data.afd_bindings;
          delete data.afd_bindings;
          const bytes=new Uint8Array(await afd.arrayBuffer());
          if(!valid())return;
          let binary="";
          for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
          operation=close?"afd-close":"afd-audit";
          payload={request:data,bindings,afd:btoa(binary),...(close?{digest:previous}:{review})};
        }
        const send=()=>fetch("/v1/portal/payroll/monthly/"+operation+"?"+new URLSearchParams({unit_id:selectedUnit}),{
          method:"POST",credentials:"same-origin",headers:{"X-CSRF-Token":csrfToken(),"Content-Type":"application/json"},
          body:JSON.stringify(payload)});
        let response=await send();
        if(response.status===403 && (await response.clone().json()).detail?.code==="STEP_UP_REQUIRED" &&
            valid() && await requestStepUp() && valid())response=await send();
        if(!response.ok){
          const code=(await response.json().catch(()=>({}))).detail?.code;
          if(code==="AFD_IDENTITY_MISMATCH")throw new Error("O vínculo do AFD diverge do cadastro usado nos recibos.");
          if(afd && response.status===422)throw new Error("Confira AFD 004, empresa, competência, integridade, pares de horários e vínculos.");
          if(code==="BANK_MONTH_GAP")throw new Error("Feche o mês intermediário para transportar o saldo de horas.");
          if(code==="BANK_CONTRACT_REVIEW")throw new Error("Confira o ponto e a revisão do vínculo com saldo anterior.");
          if(code==="BANK_DEPENDENT_MONTH")throw new Error("Uma folha posterior depende deste saldo. A alteração foi bloqueada.");
          throw new Error(response.status===409?"Revise a versão da folha e os cadastros.":"Confira os dias, horários, descontos e permissões.");
        }
        const row=await response.json();
        if(!valid())return;
        const totals=row.result.totals;
        const currency=new Intl.NumberFormat("pt-BR",{style:"currency",currency:"BRL"});
        clockStatus.textContent=(close?"Folha fechada · revisão "+row.revision:"Prévia para revisão")+" · "+row.request.competence.slice(0,7)+
          " · Bruto "+currency.format(totals.gross/100)+" · Benefícios descontados "+currency.format((totals.benefits||0)/100)+
          " · Líquido "+currency.format(totals.net/100);
        for(const [code,line] of Object.entries(/** @type {Record<string,any>} */(row.result.lines))){
          if(line.worked_minutes===undefined)continue;
          const item=document.createElement("span");item.style.display="block";item.style.overflowWrap="anywhere";
          item.textContent=code+" · Minutos trabalhados "+line.worked_minutes+" · Extras "+line.overtime_minutes+
            " · Faltas "+line.absence_minutes+" · Saldo inicial "+(line.bank_opening||0)+" · Saldo final "+line.bank_balance;
          clockStatus.append(item);
        }
        if(!close){
          const audit=row.audit;
          if(!Array.isArray(audit?.sections))throw new Error("Auditoria indisponível. Refaça a prévia.");
          const summary=document.createElement("strong");
          summary.style.display="block";
          summary.textContent="Auditoria pré-fechamento · "+audit.codes.length+" alerta(s)"+
            (audit.status==="insufficient_basis"?" · Análise parcial":"")+" · Revisão humana necessária";
          clockStatus.append(summary);
          if(audit.factor_r){
            const ratio=document.createElement("span");
            ratio.style.display="block";
            /** @param {string|null} value */
            const percent=value=>value===null?"indisponível":
              new Intl.NumberFormat("pt-BR",{style:"percent",maximumFractionDigits:6}).format(Number(value));
            ratio.textContent="Fator R · competência "+percent(audit.factor_r.current)+
              " · mês seguinte "+percent(audit.factor_r.following);
            clockStatus.append(ratio);
          }
          for(const section of audit.sections){
            const message=document.createElement("span");
            message.style.display="block";message.style.overflowWrap="anywhere";
            message.textContent=section.text;
            clockStatus.append(message);
          }
          clockDigest=row.digest;commitClock.disabled=false;
        }
        else invalidate();
      }catch(error){
        if(valid())clockStatus.textContent=error instanceof SyntaxError?"JSON inválido.":error instanceof Error?error.message:"Falha na folha.";
      }finally{clockGroup.disabled=false;}
    }
    action(clockGroup,"Conferir ponto e benefícios",()=>void clockRun(false));
    commitClock.onclick=()=>void clockRun(true);
    clockGroup.append(commitClock);clock.append(clockTitle,clockNote,clockGroup,clockStatus);content.append(clock);
    // One scoped action per preview. The server rechecks its digest on confirmation.
    const ops = document.createElement("section");
    ops.className="dp-operations";
    content.insertBefore(ops,obligations);
    const flow=document.createElement("h4");
    flow.textContent="Fechamento e conferência";
    const guide=document.createElement("p");
    guide.textContent="Revise a folha antes de confirmar. Após o fechamento, consulte o Fator R e as provisões. Para conferir INSS e gerar o dossiê, acesse a Central de Economia com perfil de contador.";
    ops.append(flow,guide,clock);
    /** @param {string} title @param {string} note */
    function workArea(title,note){
      const block=document.createElement("details"), caption=document.createElement("summary");
      const description=document.createElement("p"), area=document.createElement("fieldset");
      const message=document.createElement("div");
      caption.textContent=title; description.textContent=note;
      message.setAttribute("role","status");message.className="dp-results";
      area.className="dp-grid";
      block.append(caption,description,area,message);ops.append(block);
      return {area,message,block};
    }
    /** @param {HTMLElement} root @param {string} label @param {string} [value] */
    function line(root,label,value=""){
      const row=document.createElement("p"), text=document.createElement("strong");
      text.textContent=value;row.append(label+" ",text);root.append(row);
    }
    /** @param {HTMLFieldSetElement} area @param {string} label @param {string[]} options */
    function choose(area,label,options){
      const wrap=document.createElement("label"), input=document.createElement("select");
      input.required=true;input.add(new Option("Selecione",""));
      for(const value of options)input.add(new Option(value,value));
      wrap.append(label,input);area.append(wrap);return input;
    }
    /** @param {string} path @param {any} [body] */
    async function payrollRequest(path,body){
      if(!valid())throw new Error("Unidade alterada.");
      const url="/v1/portal/payroll/"+path+"?"+new URLSearchParams({unit_id:selectedUnit});
      return api(url,body===undefined?{isCurrent:valid}:{method:"POST",isCurrent:valid,
        headers:{"X-CSRF-Token":csrfToken()},body:JSON.stringify(body)});
    }
    const contracts=codes("contract");
    const amounts=Intl.NumberFormat("pt-BR",{style:"currency",currency:"BRL"});
    /** @param {number} cents */
    function brl(cents){return Number.isSafeInteger(cents)?amounts.format(cents/100):"Indisponível";}
    /** @param {string} kind @param {string} title @param {string} note */
    function prepare(kind,title,note){
      const {area,message}=workArea(title,note);
      const file=control(area,title+" · arquivo JSON","file");
      file.accept=".json,application/json"; file.required=kind==="events"||kind==="factor";
      /** @type {()=>Record<string,unknown>} */
      let manual=()=>({});
      if(kind==="collective"){
        const type=choose(area,"Tipo de instrumento",["cct","dissidio"]);
        const instrument=control(area,"Referência do instrumento"),category=control(area,"Categoria");
        const union=control(area,"Sindicato"),review=control(area,"Parecer coletivo");
        const doc=control(area,"SHA-256 do instrumento");doc.pattern="[a-f0-9]{64}";
        const start=control(area,"Primeira competência","month"),end=control(area,"Última competência","month");
        const settlement=control(area,"Liquidação","month"),contract=choose(area,"Vínculo reajustado",contracts);
        const increase=control(area,"Reajuste em pontos-base (100 = 1%)","number");
        increase.min="1";increase.max="10000";
        manual=()=>({agreement:{kind:type.value,instrument:instrument.value,category:category.value,
          union:union.value,review:review.value,document_sha256:doc.value,start:start.value+"-01",
          end:end.value+"-01",settlement:settlement.value+"-01",contracts:[contract.value],
          event_basis:"salary",increase_bps:increase.valueAsNumber,components:["fixed"]}});
      }else if(kind==="provisions"){
        const month=control(area,"Competência da provisão","month"),revision=control(area,"Revisão anterior","number");
        revision.value="0";
        const review=control(area,"Parecer da provisão"),contract=choose(area,"Vínculo do rateio",contracts);
        const center=control(area,"Centro de custo");
        manual=()=>({competence:month.value+"-01",revision:revision.valueAsNumber,review:review.value,
          basis:"payroll_excludes_events_and_supplements",assignments:[{contract:contract.value,centers:{[center.value]:10000}}]});
      }
      const fields=Array.from(area.querySelectorAll("input,select")).filter(x=>x!==file);
      const confirm=document.createElement("button");confirm.type="button";confirm.disabled=true;
      confirm.textContent=kind==="events"?"Emitir documentos internos":kind==="collective"?"Fechar reajuste":"Fechar provisão";
      /** @type {any} */
      let pending=null;
      function reset(){
        pending=null;confirm.disabled=true;message.replaceChildren();
        for(const field of fields)if(field instanceof HTMLInputElement||field instanceof HTMLSelectElement)
          field.disabled=Boolean(file.files?.length);
      }
      area.oninput=area.onchange=reset;
      /** @param {boolean} commit */
      async function run(commit){
        if(!valid() || (commit&&!pending))return;
        if(!commit && ![file,...fields].every(el=>!(el instanceof HTMLInputElement||el instanceof HTMLSelectElement)||el.reportValidity()))return;
        if(commit&&kind==="events"&&!window.confirm("Registrar os eventos revisados? Uma rescisão encerra o vínculo."))return;
        const saved=pending;pending=null;confirm.disabled=true;area.disabled=true;message.textContent="Conferindo…";
        try{
          const body=commit?saved:(file.files?.length?await readFile(file):manual());
          if(!valid())return;
          message.replaceChildren();
          if(kind==="events"&&commit){
            const send=()=>fetch("/v1/portal/payroll/events/issue-reviewed?"+new URLSearchParams({unit_id:selectedUnit}),
              {method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRF-Token":csrfToken()},body:JSON.stringify(body)});
            let res=await send();
            if(res.status===403&&(await res.clone().json()).detail?.code==="STEP_UP_REQUIRED"&&valid()&&await requestStepUp()&&valid())res=await send();
            if(!res.ok)throw new Error("Prévia divergente ou emissão recusada. Confira os eventos.");
            const blob=await res.blob();
            if(!valid())return;
            if(!["application/pdf","application/zip"].includes(blob.type))throw new Error("Documento indisponível.");
            saveFile(blob,blob.type==="application/pdf"?"evento.pdf":"ferias-coletivas.zip");
            message.textContent="Emissão registrada. Consulte novamente para atualizar os vínculos.";return;
          }
          const path=kind==="factor"?"monthly/factor-r":kind+"/"+(commit?"close":"preview");
          const row=await payrollRequest(path,body);
          if(!valid())return;
          if(kind==="factor"){
            line(message,"Anexo",row.annex);
            line(message,"Fator R",row.factor_r===null?"Indisponível":Number(row.factor_r).toLocaleString("pt-BR",{style:"percent",maximumFractionDigits:6}));
            line(message,"Folha",brl(row.factor_payroll_cents));line(message,"Receita",brl(row.factor_revenue_cents));return;
          }
          if(kind==="events"){
            for(const item of row.rows)line(message,item.key+" · "+item.facts.contract+" · "+item.facts.event.start,
              "Bruto "+brl(item.result.gross)+" · Líquido "+brl(item.result.net));
            pending={request:body,digests:row.rows.map(/** @param {any} item */item=>item.digest)};
          }else{
            if(kind==="collective"){
              line(message,"Diferença bruta",brl(row.totals.gross));line(message,"Diferença líquida",brl(row.totals.net));
              line(message,"Custo total",brl(row.totals.expense));
            }else{
              line(message,"Despesa",brl(row.expense));line(message,"Ajuste",brl(row.adjustment));
              for(const [key,values] of Object.entries(/** @type {Record<string,any>} */(row.dre)))line(message,key,brl(values.expense));
            }
            if(row.closed){line(message,"Fechamento registrado.");return;}
            if(commit||!row.digest)throw new Error("Fechamento sem confirmação.");
            pending={...body,preview_digest:row.digest};
          }
          confirm.disabled=false;line(message,"Prévia pronta para revisão.");
        }catch(error){
          if(valid())message.textContent=error instanceof SyntaxError?"Arquivo JSON inválido.":errorMessage(error);
        }finally{area.disabled=false;}
      }
      action(area,kind==="events"?"Conferir eventos":kind==="collective"?"Conferir reajuste":kind==="factor"?"Calcular Fator R":"Conferir provisão",()=>void run(false));
      if(kind!=="factor"){confirm.onclick=()=>void run(true);area.append(confirm);}
    }
    prepare("events","Férias, 13º, afastamentos e rescisões","Importe o lote de eventos com identificações sintéticas. Revise valores antes de emitir PDF ou ZIP. Inclui licença-adotante, licença-paternidade de 2027, reintegração e rescisão do intermitente; a rescisão do intermitente só é calculada com a política da média revisada.");
    prepare("collective","CCT e dissídio","Reajuste do salário fixo de um vínculo. Para múltiplos vínculos ou outras verbas, importe o JSON do acordo.");
    prepare("provisions","Provisões e centros de custo","Distribua 100% em um centro ou importe o JSON com todos os vínculos, saldos iniciais e rateios.");
    prepare("factor","Fator R da folha fechada","Importe o histórico de receitas revisado de um único estabelecimento. O servidor busca os pagamentos da folha.");
    const historyArea=workArea("Histórico por competência","Consulte os fechamentos da unidade e a situação das provisões.");
    action(historyArea.area,"Consultar competências",async()=>{
      historyArea.area.disabled=true;historyArea.message.textContent="Consultando…";
      try{
        const [months,provisions]=await Promise.all([payrollRequest("monthly"),payrollRequest("provisions")]);
        if(!valid())return;
        historyArea.message.replaceChildren();
        for(const key of Object.keys(months).sort().reverse()){
          const row=months[key];
          line(historyArea.message,key.slice(0,7)+" · Revisão "+row.revision,
            "Líquido "+brl(row.result.totals.net)+" · Provisão "+(provisions[key]?.status==="current"?"atual":provisions[key]?"revisar":"pendente"));
        }
        if(!Object.keys(months).length)line(historyArea.message,"Sem competências fechadas nesta unidade.");
      }catch(error){if(valid())historyArea.message.textContent=errorMessage(error);}
      finally{historyArea.area.disabled=false;}
    });
    ops.append(obligations);
    const period=control(group,"Competência da apuração","month");
    action(group,"Baixar holerites mensais",async()=>{
      if(!period.reportValidity() || !valid())return;
      group.disabled=true;
      try{await obligationPost("payslips",{competence:period.value+"-01"});}
      catch(error){if(valid()) feedback.textContent=error instanceof Error?error.message:"Falha ao baixar holerites.";}
      finally{group.disabled=false;}
    });
    const batch=document.createElement("details"), batchLabel=document.createElement("summary");
    batchLabel.textContent="CNAB 240 e Pix Folha · simulação";
    const batchFields=document.createElement("fieldset"),notice=document.createElement("p");
    notice.textContent="Duas alternativas para o mesmo líquido. Dados bancários fictícios. Não envie estes arquivos ao banco.";
    const batchPeriod=control(batchFields,"Competência do lote","month");
    const paymentDay=control(batchFields,"Data simulada do crédito","date");
    const batchStatus=document.createElement("p");
    batchStatus.setAttribute("aria-live","polite");
    action(batchFields,"Baixar lotes de teste",async()=>{
      if(!valid()||!batchPeriod.reportValidity()||!paymentDay.reportValidity())return;
      batchFields.disabled=true;batchStatus.textContent="Conferindo a folha mensal…";
      try{await obligationPost("batches",{competence:batchPeriod.value+"-01",payment_date:paymentDay.value});}
      catch(error){if(valid())batchStatus.textContent=error instanceof Error?error.message:"Falha ao gerar os lotes.";}
      finally{batchFields.disabled=false;}
    });
    batch.append(batchLabel,notice,batchFields,batchStatus);content.append(batch);
    const review=control(group,"Referência da revisão");
    const social=control(group,"Recibo eSocial de controle");
    const previdencia=control(group,"Previdenciário da folha (centavos)","number");
    const ir=control(group,"IRRF da folha (centavos)","number");
    const fund=control(group,"FGTS e multa (centavos)","number");
    const source=control(group,"Extrato EFD-Reinf normalizado (.json)","file");
    source.accept=".json,application/json";
    const proof=control(group,"Liquidações especiais (.json, se houver)","file");
    proof.accept=source.accept; proof.required=false;
    const workerCode=control(yearGroup,"Código do trabalhador · ano 2026");
    /** @param {HTMLFieldSetElement} parent @param {string} caption */
    function submitButton(parent,caption){
      const button=document.createElement("button");button.type="submit";
      button.textContent=caption;parent.append(button);return button;
    }
    submitButton(group,"Conferir obrigações");
    const confirmClose=submitButton(group,"Fechar competência");
    const guides=submitButton(group,"Baixar guias internas");
    submitButton(yearGroup,"Gerar informe de rendimentos");
    const example=document.createElement("p");
    example.textContent="O extrato deve trazer CNPJ, competência, recibo, totais de INSS e IRRF e retenções discriminadas. Use o modelo sem movimento apenas após conferir os totais.";
    obligations.insertBefore(example,monthly);
    /** @param {Blob} blob @param {string} filename */
    function saveFile(blob,filename){
      const anchor=document.createElement("a"),href=URL.createObjectURL(blob);
      anchor.href=href;anchor.download=filename;obligations.append(anchor);anchor.click();
      anchor.remove();setTimeout(()=>URL.revokeObjectURL(href),1000);
    }
    action(example,"Modelo de extrato",()=>{
      const model={cnpj:"00000000000000",competence:"2026-01-01",receipt:"SUBSTITUIR",
        inss:100,irrf:0,entries:[{reference:"servico-1",kind:"inss",cents:100}]};
      saveFile(new Blob([JSON.stringify(model,null,2)],{type:"application/json"}),"modelo-reinf.json");
    });
    let token="";
    function invalidate(){
      token=""; confirmClose.disabled=guides.disabled=true;result.replaceChildren();feedback.textContent="";
    }
    monthly.oninput=invalidate;invalidate();
    /** @param {HTMLInputElement} input */
    async function readFile(input){
      const file=input.files?.[0];
      if(!file || file.size>500000) throw new Error("Selecione um arquivo JSON de até 500 KB.");
      return JSON.parse(await file.text());
    }
    /** @param {string} operation @param {Record<string,unknown>} payload */
    async function obligationPost(operation,payload){
      const send=()=>fetch("/v1/portal/payroll/obligations/"+operation+"?"+new URLSearchParams({unit_id:selectedUnit}),{
        method:"POST",credentials:"same-origin",headers:{"X-CSRF-Token":csrfToken(),"Content-Type":"application/json"},
        body:JSON.stringify(payload)});
      if(!valid())return;
      let response=await send();
      if(response.status===403 && (await response.clone().json()).detail?.code==="STEP_UP_REQUIRED" &&
          valid() && await requestStepUp() && valid()) response=await send();
      if(!valid())return;
      if(!response.ok){
        const reason=(await response.json().catch(()=>({}))).detail?.code;
        const messages=/** @type {Record<string,string>} */({
          INVALID_BATCH_NET:"Confira os valores líquidos da folha. Todos precisam ser positivos.",
          NO_PAYSLIPS:"Competência sem trabalhadores na folha mensal.",
          INVALID_OBLIGATIONS:"Revise a competência e os dados informados para as obrigações da folha.",
          UNKNOWN_OBLIGATION:"Escolha a prévia, o fechamento, as guias ou o informe de rendimentos.",
          OBLIGATIONS_UNAVAILABLE:"As obrigações da folha estão indisponíveis. Tente novamente mais tarde.",
          REINF_SCOPE:"CNPJ ou competência divergente no extrato.",
          REINF_OVERLAP:"Referência duplicada ou já presente na folha.",
          REINF_TOTALS:"As retenções não conferem com os totais da EFD-Reinf.",
          ESOCIAL_TOTALS:"Os valores do eSocial divergem da folha. Revise os controles.",
          PROVISION_RECONCILE:"Feche ou reconcilie as provisões da competência.",
          PAYROLL_MONTH_MISSING:"Feche a folha mensal antes de conferir as obrigações.",
          PAYROLL_PAYMENT_MISSING:"Falta a comprovação de pagamento da folha.",
          SPECIAL_PAYMENT_MISSING:"Informe as liquidações do mês em JSON, por exemplo { \"evt.chave\": \"comprovante\" } ou cct.instrumento.",
          OBLIGATIONS_STALE:"As fontes mudaram. Confira os valores novamente.",
          INCOME_YEAR_INCOMPLETE:"O informe exige os 12 fechamentos de 2026.",
          INCOME_WORKER_MISSING:"Trabalhador sem rendimentos neste recorte.",
          OBLIGATIONS_DUPLICATE_RECEIPT:"Recibo já utilizado em outra competência."
        });
        if(operation==="batches"&&response.status===422)throw new Error("Use uma data na competência ou no mês seguinte.");
        throw new Error(messages[reason]||"Operação bloqueada. Confira os dados e a permissão da unidade.");
      }
      if(operation==="income" || operation==="guides" || operation==="payslips" || operation==="batches"){
        const blob=await response.blob();
        if(!valid()) return;
        if(blob.type!==(operation==="income"?"application/pdf":"application/zip")) throw new Error("Documento indisponível.");
        if(operation==="batches"){
          saveFile(blob,"simulacao-folha-"+batchPeriod.value+".zip");
          batchStatus.textContent="Lotes reconciliados com a folha. Nenhum pagamento enviado.";return;
        }
        saveFile(blob,operation==="income"?"informe-2026.pdf":(operation==="payslips"?"holerites-":"guias-")+period.value+".zip");
        feedback.textContent="Documento interno gerado. Sem envio ou pagamento.";return;
      }
      const row=await response.json();
      if(!valid())return;
      const money=new Intl.NumberFormat("pt-BR",{style:"currency",currency:"BRL"});
      result.replaceChildren();
      for(const [label,value] of Object.entries({"Previdenciário":row.darf.previdenciario,
        "IRRF":row.darf.irrf,"DCTFWeb parcial":row.dctfweb,"FGTS Digital":row.fgts_digital.cents})){
        const tile=document.createElement("p");tile.textContent=label+" · "+money.format(value/100);result.append(tile);
      }
      token=row.digest;confirmClose.disabled=row.closed;guides.disabled=!row.closed;
      feedback.textContent=row.closed?"Fechamento interno registrado · revisão "+row.revision:"Valores conferidos. Revise a prévia antes de fechar.";
    }
    /** @param {string} op */
    async function runObligation(op){
      group.disabled=yearGroup.disabled=true;
      feedback.textContent="Conferindo fontes…";
      try{
        if(op==="income") await obligationPost(op,{worker:workerCode.value,year:2026});
        else await obligationPost(op,{competence:period.value+"-01",review:review.value,
          esocial:{receipt:social.value,previdenciario:previdencia.valueAsNumber,irrf:ir.valueAsNumber,fgts:fund.valueAsNumber},
          reinf:await readFile(source),paid:proof.files?.length?await readFile(proof):{},
          ...(op==="close"?{preview_digest:token}:{})});
      }catch(error){
        if(valid()){
          if(op!=="income")invalidate();
          feedback.textContent=error instanceof SyntaxError?"Arquivo JSON inválido.":
            error instanceof Error?error.message:"Falha ao consultar obrigações.";
        }
      }finally{if(valid())group.disabled=yearGroup.disabled=false;}
    }
    monthly.onsubmit=e=>{e.preventDefault();void runObligation(e.submitter===confirmClose?"close":e.submitter===guides?"guides":"preview");};
    annual.onsubmit=e=>{e.preventDefault();void runObligation("income");};
    const esocial = document.createElement("section");
    const esocialTitle = document.createElement("h4");
    esocialTitle.textContent = "eSocial · Prévia interna";
    const esocialStatus = document.createElement("p");
    esocialStatus.setAttribute("aria-live","polite");
    esocialStatus.setAttribute("aria-atomic","true");
    const inspect = document.createElement("button");
    inspect.type = "button"; inspect.textContent = "Consultar prontidão eSocial";
    esocial.append(esocialTitle, "Nenhum envio ao eSocial. A prévia não reserva protocolo.", inspect, esocialStatus);
    content.append(esocial);
    inspect.onclick = async () => {
      const selected = unit.value, id = epoch;
      const current = () => generation === surfaceGeneration && id === epoch &&
        esocial.isConnected && unit.value === selected;
      inspect.disabled = true;
      try {
        const data = await api("/v1/portal/payroll/esocial?" +
          new URLSearchParams({unit_id:selected}), {isCurrent:current});
        if (!current()) return;
        esocialStatus.textContent = "XSD oficial: " + (data.official_schemas === "available" ?
          "disponível" : "bloqueado") + " · A1: " + (data.certificate === "available" ?
          "disponível" : "não confirmado") + " · " + data.months.length + " competências fechadas.";
        esocial.querySelectorAll("[data-esocial]").forEach(el=>el.remove());
        if (Array.isArray(data.history)) {
          const history = document.createElement("details");
          history.dataset.esocial="history";
          const summary=document.createElement("summary");
          summary.textContent="Histórico da fila simulada · "+data.history.length+" registros";
          history.append(summary);
          for (const row of data.history) {
            const line=document.createElement("p");
            line.textContent=row.event+" · revisão "+row.revision+" · "+row.recorded_at+" · "+
              (row.status==="simulated"?"Recibo simulado "+row.receipt:"XML cifrado · simulação pendente");
            history.append(line);
          }
          esocial.append(history);
        }
        if (data.official_schemas !== "available" || data.certificate !== "available") return;
        const panel=document.createElement("form");
        panel.dataset.esocial="events";
        panel.autocomplete="off";
        const choice=document.createElement("select");
        choice.setAttribute("aria-label","Evento eSocial a revisar");
        choice.add(new Option("Selecione outro evento para revisar",""));
        for (const label of ["S-1000 Empregador","S-1020 Lotação","S-2200 Admissão",
          "S-2206 Alteração contratual","S-2230 Afastamento","S-2299 Desligamento",
          "S-1200 Remuneração","S-1210 Pagamento","S-1299 Fechamento",
          // R1-FOLHA-020/036/037: formulários já existentes precisam constar no seletor.
          "S-1005 Estabelecimento","S-1298 Reabertura","S-2190 Admissão preliminar",
          "S-2205 Alteração cadastral","S-2231 Cessão","S-2298 Reintegração","S-2300 Estágio · início",
          "S-2306 Estágio · alteração","S-2399 Estágio · término","S-2210 CAT","S-2220 ASO",
          "S-2240 Condições ambientais"]) {
          choice.add(new Option(label,label.split(" ")[0]));
        }
        const inputs=document.createElement("fieldset");
        inputs.hidden=true;
        panel.append(choice,inputs); esocial.append(panel);
        /** @param {string} route @param {Record<string,any>} body @param {boolean} simulate */
        async function downloadEvent(route,body,simulate) {
          const payload=JSON.stringify(body);
          /** @param {string} path @param {string} source */
          async function post(path,source) {
            const params=new URLSearchParams({unit_id:selected});
            if(source) params.set("expected_source",source);
            const send=()=>fetch("/v1/portal/payroll/esocial/"+path+"?"+params,{
              method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json",
                "X-CSRF-Token":csrfToken()},body:payload});
            let response=await send();
            if (response.status===403) {
              const error=await response.json().catch(()=>({}));
              if(error.detail?.code==="STEP_UP_REQUIRED" && current() && await requestStepUp() && current())
                response=await send();
            }
            if(!response.ok) throw new Error(response.status===409 ?
              "Revise a fonte, as versões e os eventos anteriores. Consulte a prontidão novamente." :
              "Operação bloqueada. Confira os dados, a autorização, o certificado e os esquemas.");
            return response;
          }
          const response=await post(route,"");
          if(!current() || response.headers.get("X-NFCore-Mode")!=="simulation-preview-no-dispatch") return;
          const source=response.headers.get("X-NFCore-Source-SHA256");
          if(simulate && source) {
            const result=await (await post("simulate",source)).json();
            if(current() && result.simulated===true)
              esocialStatus.textContent="Recibo simulado · "+result.receipt+" · Sem envio. Atualize a prontidão para ver o histórico.";
            return;
          }
          const blob=await response.blob();
          if(!current()) return;
          const url=URL.createObjectURL(blob), link=document.createElement("a");
          link.href=url; link.download=(body.event||"S-1010")+"-sandbox-preview.xml"; esocial.append(link);
          link.click(); link.remove(); setTimeout(()=>URL.revokeObjectURL(url),1000);
          esocialStatus.textContent="Prévia assinada e validada. Nenhum envio realizado.";
        }
        /** @param {HTMLFieldSetElement} group */
        function simulationButton(group) {
          if(data.simulation_available!==true) return;
          const mock=document.createElement("button");
          mock.type="submit"; mock.value="simulate";
          mock.textContent="Arquivar e simular na fila · somente dados sintéticos"; group.append(mock);
        }
        choice.onchange=()=>{
          inputs.replaceChildren();
          const code=choice.value;
          inputs.hidden=!code;
          if(!code) return;
          const title=document.createElement("legend");
          title.textContent=choice.selectedOptions[0].text+" · Homologação interna";
          inputs.append(title);
          /** @type {Array<() => void>} */
          const collect=[];
          /** @type {Record<string,any>} */
          let body={};
          /** @param {string} key @param {string} label @param {string} [type] */
          function add(key,label,type="text") {
            const wrap=document.createElement("label"),field=document.createElement("input");
            field.type=type==="optional"?"text":type;
            field.required=type!=="optional";
            field.name=key; wrap.append(label,field); inputs.append(wrap);
            collect.push(()=>{
              if(type==="optional" && !field.value) return;
              body[key]=type==="checkbox"?field.checked:type==="number"?field.valueAsNumber:field.value;
            });
          }
          /** @param {string} title @param {any[]} rows @param {(row:any)=>string} display @param {(row:any)=>void} apply */
          function pick(title,rows,display,apply) {
            const select=document.createElement("select");
            select.required=true; select.setAttribute("aria-label",title);
            select.add(new Option(rows.length?title:"Sem fonte disponível · "+title,""));
            rows.forEach((r,i)=>select.add(new Option(display(r),String(i))));
            inputs.append(select); collect.push(()=>apply(rows[Number(select.value)]));
          }
          if(["S-1000","S-1020"].includes(code)) {
            add("valid_from","Início da vigência","month"); add("classification","Classificação tributária (01, 02, 03 ou 99)");
            if(code==="S-1000") {
              add("construction","Construção (0 ou 1)","number"); add("payroll_relief","Desoneração (0 ou 1)","number");
              add("electronic_registry","Registro eletrônico (0 ou 1, somente janeiro/2026)","optional");
              add("small_business","Porte reduzido (S ou N)");
              add("non_cooperative_private_company","Empresa privada não cooperativa","checkbox");
            } else {
              add("lotation","Código da lotação"); add("fpas","FPAS"); add("third_parties","Código de terceiros");
              add("ordinary_establishment_without_suspension","Estabelecimento comum sem suspensão","checkbox");
            }
          }
          if(code==="S-2230") {
            pick("Selecione o afastamento",data.leave_sources,r=>r.contract+" · "+r.start+" · "+r.key,
              r=>Object.assign(body,{event_key:r.key,receipt_sha256:r.digest}));
            add("cpf","CPF sintético"); add("reason","Motivo (01, 03, 15, 17, 18, 19, 21; 46 ou 47 a partir de 2027)");
            add("note","Observação (obrigatória para 21)","optional");
            add("last_day","Último dia confirmado (AAAA-MM-DD, opcional)","optional");
            add("return_evidence","Referência do retorno (se confirmado)","optional");
          }
          if(["S-2200","S-2206","S-2299","S-1200","S-1210"].includes(code)) {
            pick("Trabalhador, vínculo e comprovante",(code.startsWith("S-12")||code==="S-2299"?(data.category_sources??data.personnel_sources):data.personnel_sources).filter(
              /** @param {{kind:string}} row */ row=>code==="S-2200" || code.startsWith("S-12") || row.kind!=="admission"),
              r=>r.worker+" · "+r.contract+" · "+(r.kind==="admission"?"Cadastro inicial":r.event_key),r=>Object.assign(body,{
                event_key:r.event_key,receipt_sha256:r.receipt_sha256,worker_revision:r.worker_revision,
                contract_revision:r.contract_revision}));
            add("cpf","CPF sintético do trabalhador");
          }
          if(code==="S-2200") {
            add("birth","Nascimento","date"); add("sex","Sexo (M ou F)"); add("race","Raça/cor (1 a 5)","number");
            add("education","Escolaridade (01 a 12)"); add("union_cnpj","CNPJ sindical");
            add("born_in_brazil_and_brazilian","Nascido no Brasil e brasileiro","checkbox");
            add("ordinary_urban_clt_101_rgps_first_admission","CLT urbano 101, RGPS, admissão inicial e jornada padrão","checkbox");
          }
          if(code==="S-2206") {
            add("effective","Data da alteração","date"); add("position","Cargo conforme revisão do contrato");
            add("cbo","CBO (6 dígitos)"); add("ordinary_clt_101_rgps","CLT 101, RGPS","checkbox");
          }
          if(code==="S-2299") {
            add("reason","Código do desligamento (01, 02, 06, 07 ou 33)");
            // R1-FOLHA-049: o servidor confere os dias com as convocações registradas.
            add("worked_days","Dias trabalhados no mês do desligamento, só intermitente 111 (separe por vírgula; 0 se não houve)","optional");
            // R1-FOLHA-052: pensão alimentícia descontada do FGTS, declarada pelo revisor.
            add("alimony","Pensão alimentícia sobre o FGTS (0 não há, 1 percentual, 2 valor, 3 ambos)");
            add("alimony_percent","Percentual da pensão em centésimos (1250 = 12,50%; só 1 ou 3)","optional");
            add("alimony_amount","Valor da pensão em centavos (só 2 ou 3)","optional");
          }
          // R1-FOLHA-020: admissão preliminar, alteração cadastral, estagiário e estabelecimento.
          /** @param {any[]} rows @param {string} title */
          const bindRoster=(rows,title)=>{
            pick(title,rows??[],r=>r.contract+" · rev. "+r.contract_revision+"/"+r.worker_revision,r=>Object.assign(body,{
              event_key:r.event_key,receipt_sha256:r.receipt_sha256,worker_revision:r.worker_revision,
              contract_revision:r.contract_revision}));
            add("cpf","CPF sintético do trabalhador");
          };
          const personData=()=>{
            add("sex","Sexo (M ou F)"); add("race","Raça/cor (1 a 5)","number"); add("education","Escolaridade (01 a 12)");
            add("born_in_brazil_and_brazilian","Nascido no Brasil e brasileiro","checkbox");
            add("addr_street","Logradouro"); add("addr_number","Número"); add("addr_district","Bairro");
            add("addr_cep","CEP (8 dígitos)"); add("addr_city","Código IBGE do município (7 dígitos)"); add("addr_uf","UF");
          };
          if(code==="S-2190") {
            bindRoster((data.category_sources??[]).filter(/** @param {{kind:string}} r */ r=>r.kind==="admission"),"Vínculo em cadastro inicial");
            add("birth","Nascimento","date"); add("category","Categoria (101, 103 ou 111)");
          }
          if(code==="S-2300") {
            bindRoster((data.category_sources??[]).filter(/** @param {{kind:string}} r */ r=>r.kind==="admission"),"Estágio em cadastro inicial");
            add("birth","Nascimento","date"); personData();
            add("mandatory","Estágio obrigatório (O) ou não obrigatório (N)"); add("level","Nível (1, 2, 3, 4 ou 8)");
            add("expected_end","Término previsto","date"); add("school_cnpj","CNPJ da instituição de ensino");
            add("agent_cnpj","CNPJ do agente de integração","optional"); add("supervisor_cpf","CPF do supervisor","optional");
          }
          if(code==="S-2399") bindRoster(data.tsv_end_sources,"Estágio encerrado");
          if(code==="S-2205") {
            bindRoster(data.registry_sources,"Cadastro revisado");
            add("effective","Data da alteração","date"); personData();
          }
          // R1-FOLHA-036: cessão (empresa continua pagando), reintegração e alteração de estágio.
          if(code==="S-2231") {
            bindRoster(data.cession_sources,"Vínculo ativo");
            add("phase","Fase: start (início) ou end (término)"); add("start","Início da cessão","date");
            add("end","Término (AAAA-MM-DD, somente na fase end)","optional");
            add("cessionary_cnpj","CNPJ do cessionário (somente na fase start)","optional");
            add("employer_keeps_paying_text","Quem paga a remuneração na cessão: S = a empresa; N = o cessionário, com a cessão já registrada nos eventos do DP (somente na fase start)","optional");
          }
          if(code==="S-2298") {
            bindRoster(data.reinstatement_sources,"Desligamento revertido no contrato");
            add("type","Tipo (1 judicial, 2 anistia, 9 outros), igual à reintegração registrada nos eventos do DP"); add("court_case","Processo judicial (20 dígitos, tipo 1)","optional");
            add("amnesty_law","Lei de anistia (tipo 2)","optional"); add("returned","Retorno efetivo","date");
            add("effective","Início dos efeitos financeiros","date");
          }
          if(code==="S-2306") {
            bindRoster(data.intern_change_sources,"Estágio com contrato revisado");
            add("effective","Data da alteração","date");
            add("mandatory","Estágio obrigatório (O) ou não obrigatório (N)"); add("level","Nível (1, 2, 3, 4 ou 8)");
            add("expected_end","Término previsto","date"); add("school_cnpj","CNPJ da instituição de ensino");
            add("agent_cnpj","CNPJ do agente de integração","optional"); add("supervisor_cpf","CPF do supervisor","optional");
          }
          // R1-FOLHA-037: SST. Códigos das Tabelas 13 a 17, 24 e 27 e o CID vêm do profissional responsável.
          // Listas: itens separados por "|" e campos de cada item separados por ";".
          if(["S-2210","S-2220","S-2240"].includes(code)) bindRoster(data.sst_sources,"Vínculo ativo");
          if(code==="S-2220") {
            add("exam_type","Tipo do ASO (0 admissional, 1 periódico, 2 retorno, 3 mudança de risco, 4 monitoração pontual, 9 demissional)");
            add("aso_date","Data do ASO","date"); add("aso_result","Resultado do ASO (1 apto, 2 inapto)","optional");
            add("exams_text","Exames: data;procedimento Tabela 27;ordem 1/2;resultado 1 a 4;observação, separados por |");
            add("doctor","Médico emitente"); add("doctor_crm","CRM"); add("doctor_uf","UF do CRM");
            add("coordinator_text","Médico coordenador do PCMSO: nome;CRM;UF;CPF (opcional)","optional");
          }
          if(code==="S-2240") {
            add("start","Início da condição","date"); add("sector","Setor"); add("establishment_cnpj","CNPJ do estabelecimento");
            add("activities","Atividades desempenhadas");
            add("agents_json","Agentes nocivos (Tabela 24) em JSON, conforme o manual R1-FOLHA");
            add("responsible_text","Responsáveis: CPF;conselho 1/4/9;nome do conselho;número;UF, separados por |");
            add("note","Observação","optional");
          }
          if(code==="S-2210") {
            add("date","Data do acidente","date"); add("type","Tipo (1 típico, 2 doença, 3 trajeto)");
            add("hour","Hora (HHMM)","optional"); add("hours_before","Horas trabalhadas antes (HHMM)","optional");
            add("death","Houve óbito","checkbox"); add("death_date","Data do óbito (AAAA-MM-DD)","optional");
            add("police","Registro policial (S ou N)"); add("situation","Situação geradora · Tabela 16");
            add("initiative","Iniciativa (1 empregador, 2 judicial, 3 SUS ou outros)"); add("note","Observação","optional");
            add("last_day","Último dia trabalhado","date"); add("leave","Houve afastamento (S ou N)");
            add("place_type","Tipo do local (1, 3, 4, 5, 6 ou 9)"); add("place_description","Descrição do local","optional");
            add("addr_street","Logradouro"); add("addr_number","Número"); add("addr_district","Bairro");
            add("addr_cep","CEP (8 dígitos)"); add("addr_city","Código IBGE do município (7 dígitos)"); add("addr_uf","UF");
            add("place_cnpj","CNPJ do local (tipos 1 e 3)","optional");
            add("body_part","Parte do corpo · Tabela 13"); add("laterality","Lateralidade (0 a 3)");
            add("cause","Agente causador · Tabela 14 ou 15"); add("care_date","Data do atendimento","date");
            add("care_hour","Hora do atendimento (HHMM)"); add("hospitalized","Internação (S ou N)");
            add("treatment_days","Dias de tratamento","number"); add("away","Afastamento previsto (S ou N)");
            add("injury","Natureza da lesão · Tabela 17"); add("injury_detail","Complemento da lesão","optional");
            add("diagnosis","Diagnóstico provável","optional"); add("cid","CID (sem ponto)");
            add("observation","Observação do atestado","optional"); add("issuer_name","Emitente do atestado");
            add("issuer_council","Conselho (1 CRM, 2 CRO, 3 RMS)"); add("issuer_number","Número no conselho");
            add("issuer_uf","UF do conselho (CRM ou CRO)","optional");
          }
          if(code==="S-1005") {
            add("valid_from","Início da vigência","month"); add("establishment_cnpj","CNPJ do estabelecimento (mesma raiz)");
            add("cnae","CNAE preponderante (7 dígitos)"); add("fap","FAP (0.5000 a 2.0000)","optional");
          }
          if(code==="S-1298") add("period","Período a reabrir (AAAA-MM, ou AAAA para o 13º)");
          if(code.startsWith("S-12")) {
            pick("Competência fechada",data.months,r=>r.competence+" · revisão "+r.revision,
              r=>Object.assign(body,{competence:r.competence,payroll_digest:r.payroll_digest}));
            if(code==="S-1299") add("no_other_periodic_events","Confirmo ausência de outros eventos periódicos","checkbox");
            else {
              add("statement","Identificador do demonstrativo");
              add("additional_contracts","Outras matrículas CLT 101 na mesma lotação (separe por vírgula)","optional");
              for(const [key,label] of Object.entries({absence:"Faltas",vt:"Vale-transporte",vr:"Vale-refeição",va:"Vale-alimentação"})){
                const wrap=document.createElement("label"),select=document.createElement("select");
                wrap.append(label+" · desconto mensal",select);
                select.add(new Option("Sem desconto",""));
                for(const item of data.rubrics)select.add(new Option(item.code+" · "+item.name+" · rev. "+item.revision,item.code));
                inputs.append(wrap);
                collect.push(()=>{
                  if(!select.value)return;
                  const entry=data.rubrics.find(/** @param {{code:string}} item */ item=>item.code===select.value);
                  if(!entry)throw new Error("Atualize as rubricas da folha.");
                  body.deduction_rubrics??={};
                  body.deduction_rubrics[key]={code:entry.code,revision:entry.revision};
                });
              }
              add("confirmed_clt","Confirmo todos os vínculos CLT 101 e descontos na matrícula principal","checkbox");
            }
          }
          if(code==="S-1200") {
            pick("Tipo de demonstrativo",[
              {basis:"monthly",label:"Folha mensal"},
              {basis:"bonus",label:"13º · selecione o comprovante da parcela"},
              {basis:"retroactive",label:"Retroativo · competência de liquidação"}
            ],r=>r.label,r=>{ body.basis=r.basis; });
            add("credit_rubric","Rubrica de crédito de 13º ou retroativo","optional");
            add("advance_rubric","Rubrica de desconto do adiantamento do 13º","optional");
            add("instrument","Instrumento do retroativo","optional");
            add("agreement_date","Data do instrumento (AAAA-MM-DD)","optional");
            add("lotation","Lotação"); add("table","Tabela"); add("income_assessment","Apuração IR (0 ou 1)","number");
            for(const [part,label] of Object.entries({hourly:"Horas normais",commission:"Comissões",
              overtime:"Horas extras",night:"Adicional noturno",night_overtime_premium:"Horas extras noturnas",
              risk:"Risco",additional:"Adicionais",dsr:"Descanso semanal"}))
              add("part_"+part,"Rubrica · "+label+" (se devido)","optional");
            add("inss_rubric","Rubrica INSS (se devido)","optional"); add("irrf_rubric","Rubrica IRRF (se devido)","optional");
            add("category","Categoria eSocial do vínculo (101, 103, 111, 901; sócio 722 ou 723; autônomo 701)","optional");
            add("exposure","Grau de exposição a agentes nocivos · Tabela 02 (1 a 4; vazio para 901, 701, 722 e 723)","optional");
            add("birth","Nascimento do contribuinte individual sem S-2300 (AAAA-MM-DD, só 701, 722 e 723)","optional");
            add("cbo","CBO do contribuinte individual (6 dígitos, só 701, 722 e 723)","optional");
            add("no_ret_registration","Sem cadastro no eSocial na competência (S para confirmar, só 701, 722 e 723)","optional");
            add("worked_days","Dias trabalhados do intermitente 111 (separe por vírgula; 0 se não houve convocação)","optional");
          }
          if(code==="S-1210") {
            add("paid_on","Data comprovada de pagamento","date"); add("settlement_evidence","Referência da liquidação");
          }
          add("review","Referência da revisão");
          add("approved","Revisei os dados sintéticos da prévia interna","checkbox");
          const submit=document.createElement("button");
          submit.type="submit"; submit.textContent="Baixar prévia XML assinada";
          inputs.append(submit); simulationButton(inputs);
          panel.onsubmit=async event=>{
            event.preventDefault(); if(!current() || !code || choice.value!==code) return;
            inputs.disabled=choice.disabled=true;
            try {
              body={event:code,profile_sha256:data.profile_sha256};
              collect.forEach(fn=>fn());
              if(code==="S-1200" || code==="S-1210") {
                if(!body.confirmed_clt) throw new Error("Confirme os vínculos.");
                delete body.confirmed_clt;
                body.additional_contracts=body.additional_contracts?.split(",").map(/** @param {string} v */ v=>v.trim())??[];
                body.ordinary_clt_101_single_contract=body.additional_contracts.length===0;
              }
              if(code==="S-2231") {
                const keeps=body.employer_keeps_paying_text; delete body.employer_keeps_paying_text;
                if(keeps!==undefined) {
                  if(keeps!=="S" && keeps!=="N") throw new Error("Informe S ou N para quem paga a remuneração.");
                  body.employer_keeps_paying=keeps==="S";
                }
              }
              /** @param {string} text @param {string[]} keys */
              const rows=(text,keys)=>String(text).split("|").map(item=>{
                const parts=item.split(";").map(v=>v.trim());
                /** @type {Record<string,string>} */
                const row={};
                keys.forEach((key,i)=>{ if(parts[i]) row[key]=parts[i]; }); return row;
              });
              if(code==="S-2220") {
                body.exams=rows(body.exams_text,["date","procedure","order","result","note"]); delete body.exams_text;
                if(body.coordinator_text!==undefined) {
                  body.coordinator=rows(body.coordinator_text,["name","crm","uf","cpf"])[0]; delete body.coordinator_text;
                }
              }
              if(code==="S-2240") {
                try { body.agents=JSON.parse(body.agents_json); } catch { throw new Error("Agentes em JSON inválido."); }
                delete body.agents_json;
                body.responsible=rows(body.responsible_text,["cpf","council","council_name","number","uf"]); delete body.responsible_text;
              }
              if(code==="S-2300" || code==="S-2205" || code==="S-2210") {
                body.address={street:body.addr_street,number:body.addr_number,district:body.addr_district,
                  cep:body.addr_cep,city:body.addr_city,uf:body.addr_uf};
                for(const key of ["street","number","district","cep","city","uf"]) delete body["addr_"+key];
              }
              if(code==="S-2299"&&body.worked_days!==undefined)body.worked_days=String(body.worked_days).split(",").map(/** @param {string} v */ v=>Number(v.trim()));
              if(code==="S-2299") for(const key of ["alimony_percent","alimony_amount"]) if(body[key]!==undefined)body[key]=Number(body[key]);
              if(code==="S-1200") {
                if(body.exposure!==undefined)body.exposure=Number(body.exposure);
                if(body.no_ret_registration!==undefined) {
                  if(body.no_ret_registration!=="S") throw new Error("Confirme a ausência de cadastro com S ou deixe vazio.");
                  body.no_ret_registration=true;
                }
                if(body.worked_days!==undefined)body.worked_days=String(body.worked_days).split(",").map(/** @param {string} v */ v=>Number(v.trim()));
                body.component_rubrics={};
                for(const key of Object.keys(body)) if(key.startsWith("part_")) {
                  body.component_rubrics[key.slice(5)]=body[key]; delete body[key];
                }
              }
              if(code==="S-1000") {
                if(!["S","N"].includes(body.small_business)) throw new Error("Indique o porte com S ou N.");
                body.small_business=body.small_business==="S";
                if(body.electronic_registry!==undefined) body.electronic_registry=Number(body.electronic_registry);
              }
              await downloadEvent("reviewed-preview",body,event.submitter?.getAttribute("value")==="simulate");
            } catch(error) {
              if(current()) esocialStatus.textContent=error instanceof Error?error.message:"Prévia indisponível.";
            } finally { inputs.disabled=choice.disabled=false; }
          };
        };
        // R1-FOLHA-038: conciliação dos totalizadores devolvidos (S-5001/5002/5003/5011/5013).
        // Somente leitura: nada é assinado, enviado, corrigido ou gravado.
        const totals=document.createElement("form");
        totals.dataset.esocial="totalizers"; totals.autocomplete="off";
        const totalsGroup=document.createElement("fieldset");
        const totalsTitle=document.createElement("legend");
        totalsTitle.textContent="Totalizadores devolvidos · conciliação com a folha fechada";
        const scope=document.createElement("select");
        scope.setAttribute("aria-label","Escopo dos totalizadores"); scope.required=true;
        scope.add(new Option("Trabalhador · S-5001, S-5002 e S-5003","worker"));
        scope.add(new Option("Empregador · S-5011 e S-5013","employer"));
        const month=document.createElement("select");
        month.setAttribute("aria-label","Competência fechada"); month.required=true;
        month.add(new Option(data.months.length?"Competência fechada":"Sem competência fechada",""));
        data.months.forEach(/** @param {any} r @param {number} i */ (r,i)=>month.add(new Option(r.competence+" · revisão "+r.revision,String(i))));
        const person=document.createElement("select");
        person.setAttribute("aria-label","Trabalhador e vínculo");
        const people=data.category_sources??data.personnel_sources??[];
        person.add(new Option(people.length?"Trabalhador e vínculo":"Sem vínculo disponível",""));
        people.forEach(/** @param {any} r @param {number} i */ (r,i)=>person.add(new Option(r.worker+" · "+r.contract,String(i))));
        /** @param {string} label @param {string} [type] */
        const totalsField=(label,type="text")=>{
          const wrap=document.createElement("label"),field=document.createElement("input");
          field.type=type; wrap.append(label,field); totalsGroup.append(wrap); return field;
        };
        totalsGroup.append(totalsTitle,scope,month,person);
        const cpf=totalsField("CPF sintético do trabalhador");
        /** @type {Record<string,HTMLTextAreaElement>} */
        const xml={};
        for(const code of ["S-5001","S-5002","S-5003","S-5011","S-5013"]) {
          const wrap=document.createElement("label"),area=document.createElement("textarea");
          area.rows=3; wrap.append(code+" · XML devolvido (opcional)",area); totalsGroup.append(wrap); xml[code]=area;
        }
        const totalsReview=totalsField("Referência da revisão");
        const totalsApproved=totalsField("Revisei os totalizadores colados","checkbox");
        const totalsSubmit=document.createElement("button");
        totalsSubmit.type="submit"; totalsSubmit.textContent="Conciliar com a folha fechada";
        const totalsResult=document.createElement("div");
        totalsResult.setAttribute("aria-live","polite");
        totalsGroup.append(totalsSubmit,totalsResult); totals.append(totalsGroup); esocial.append(totals);
        totals.onsubmit=async event=>{
          event.preventDefault(); if(!current()) return;
          totalsGroup.disabled=true;
          try {
            const closed=data.months[Number(month.value)];
            if(!month.value || !closed) throw new Error("Selecione a competência fechada.");
            if(!totalsApproved.checked) throw new Error("Confirme a revisão.");
            const worker=scope.value==="worker";
            /** @type {Record<string,string>} */
            const documents={};
            for(const code of worker?["S-5001","S-5002","S-5003"]:["S-5011","S-5013"])
              if(xml[code].value.trim()) documents[code]=xml[code].value.trim();
            if(!Object.keys(documents).length) throw new Error("Cole ao menos um totalizador do escopo escolhido.");
            /** @type {Record<string,any>} */
            const body={scope:scope.value,profile_sha256:data.profile_sha256,review:totalsReview.value,
              approved:true,competence:closed.competence,payroll_digest:closed.payroll_digest,documents};
            if(worker) {
              const row=people[Number(person.value)];
              if(!person.value || !row) throw new Error("Selecione o trabalhador e o vínculo.");
              Object.assign(body,{event_key:row.event_key,receipt_sha256:row.receipt_sha256,
                worker_revision:row.worker_revision,contract_revision:row.contract_revision,cpf:cpf.value});
            }
            const result=await api("/v1/portal/payroll/esocial/totalizers/reconcile?"+
              new URLSearchParams({unit_id:selected}),{method:"POST",headers:{"X-CSRF-Token":csrfToken()},body:JSON.stringify(body),isCurrent:current});
            if(!current()) return;
            const status={reconciled:"conciliado",partial:"parcial · há valores fora do escopo",divergent:"divergente"};
            totalsResult.replaceChildren();
            const head=document.createElement("p");
            head.textContent="Resultado: "+(status[/** @type {"reconciled"|"partial"|"divergent"} */ (result.status)]??result.status)+
              " · Nada foi corrigido, enviado ou gravado.";
            totalsResult.append(head);
            for(const item of result.items??[]) {
              const line=document.createElement("p");
              line.textContent=item.event+" · "+item.item+" · "+({match:"confere",divergent:"diverge",unsupported:"fora do escopo"}[
                /** @type {"match"|"divergent"|"unsupported"} */ (item.status)]??item.status)+
                (item.status==="divergent"?" · eSocial "+item.esocial+" · folha "+item.nfcore+" (centavos)":"");
              totalsResult.append(line);
            }
          } catch(error) {
            if(current()) totalsResult.textContent=error instanceof Error?error.message:"Conciliação indisponível.";
          } finally { totalsGroup.disabled=false; }
        };
        const reviewForm = document.createElement("form");
        const fields = document.createElement("fieldset");
        const caption = document.createElement("legend"); caption.textContent = "S-1010 · Rubrica";
        const rubric = document.createElement("select");
        rubric.setAttribute("aria-label","Rubrica a revisar");
        rubric.required = true;
        rubric.add(new Option("Selecione a rubrica",""));
        for (const entry of data.rubrics) rubric.add(new Option(entry.code+" · "+entry.name,entry.code));
        fields.append(caption,rubric);
        /** @param {string} label @param {string} pattern */
        function reviewedField(label,pattern) {
          const wrap = document.createElement("label"), input = document.createElement("input");
          wrap.textContent = label; input.required = true; input.pattern = pattern;
          wrap.append(input); fields.append(wrap); return input;
        }
        const table = reviewedField("Tabela de rubricas","[A-Za-z0-9_.\\-]{1,8}");
        const kind = reviewedField("Tipo da rubrica (1–4)","[1-4]");
        const cp = reviewedField("Incidência CP","[0-9]{2}");
        const ir = reviewedField("Incidência IRRF","[0-9]{2,4}");
        const fgts = reviewedField("Incidência FGTS","[0-9]{2}");
        const review = reviewedField("Referência da revisão contábil","[A-Za-z0-9][A-Za-z0-9_.\\-]{0,63}");
        const confirmation = document.createElement("label"), approved = document.createElement("input");
        approved.type = "checkbox"; approved.required = true;
        confirmation.append(approved,"Confirmo a revisão dos dados fiscais para prévia Sandbox.");
        const submit = document.createElement("button"); submit.type = "submit";
        submit.textContent = "Baixar prévia XML assinada";
        fields.append(confirmation,submit); simulationButton(fields);
        reviewForm.dataset.esocial="rubric"; reviewForm.append(fields); esocial.append(reviewForm);
        reviewForm.onsubmit = async event => {
          event.preventDefault();
          const record = data.rubrics.find(/** @param {{code:string}} item */ item=>item.code===rubric.value);
          if (!record || !approved.checked || !current()) return;
          fields.disabled = true;
          try {
            await downloadEvent("rubric-preview",{code:record.code,revision:record.revision,table:table.value,
              kind:Number(kind.value),social_security:cp.value,income_tax:ir.value,
              fgts:fgts.value,review:review.value,approved:true},event.submitter?.getAttribute("value")==="simulate");
          } catch (error) {
            if (current()) esocialStatus.textContent=error instanceof Error ? error.message : "Prévia indisponível.";
          } finally { if (current()) fields.disabled=false; }
        };
      } catch (error) {
        if (current()) esocialStatus.textContent=error instanceof Error ? error.message : "Consulta indisponível.";
      } finally { if (current()) inspect.disabled=false; }
    };
    tools.append(cards);
    for (const {record:r,revision} of data.records) {
      const card = document.createElement("section"), title = document.createElement("h4"), details = document.createElement("p");
      title.textContent = r.code+" · "+r.name;
      details.textContent = [Reflect.get(categories,r.category),r.worker,r.kind && Reflect.get(kinds,r.kind),
        r.nature,r.start,r.end,"Revisão "+revision].filter(Boolean).join(" · ");
      card.append(title,details); action(card,"Editar "+r.code,()=>edit(r.category,r,revision)); cards.append(card);
    }
  }
}
