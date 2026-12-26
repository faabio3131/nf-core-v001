import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";

// Onda 1 de UX do portal (contabilidade multi-CNPJ). Somente fixtures sintéticas no navegador:
// nenhuma rota nova, nenhum backend alterado. Os testes conferem os mesmos endpoints já usados.
const evidenceDir = ".artifacts/p02-t07";
const CAJAMAR = "3509205";
const SAO_BERNARDO = "3548708";

const baseUnits = [
  {unit_id: "cliente-cajamar", display_name: "Cliente Cajamar", environments: ["homologation", "production"]},
  {unit_id: "cliente-sbc", display_name: "Cliente São Bernardo", environments: ["homologation"]},
];

/** Perfil fiscal sintético por unidade (mesma forma da superfície tax-reform). */
function profileRow(unit, environment, ibge) {
  if (!ibge) {
    return {unit_id: unit, environment, record_type: "rtc_issuer", status: "fiscal_profile_not_configured",
      federal_regime_status: "declaration_not_configured", calculation_status: "not_certified"};
  }
  return {unit_id: unit, environment, record_type: "rtc_issuer", status: "profile_effective", profile_version: 1,
    legal_name: "Cliente sintético " + unit, crt: 1, primary_cnae: "6201501", state_code: "SP",
    municipality_ibge_code: ibge, effective_from: "2026-12-01T03:00:00+00:00", effective_to: null,
    federal_regime_status: "declaration_not_configured", calculation_status: "not_certified"};
}

async function session(context) {
  await context.addCookies([
    {name: "nfcore_session", value: "synthetic-session", domain: "127.0.0.1", path: "/"},
    {name: "nfcore_csrf", value: "synthetic-csrf", domain: "127.0.0.1", path: "/"},
  ]);
}

/** Um único roteador sintético para /v1; `state` permite mudar respostas durante o teste. */
async function portal(page, context, {permissions, projection = {}, units = baseUnits, profiles = {}, surfaces = {}, operations = {}, role = "owner"}) {
  await session(context);
  const requests = [];
  const state = {units, profiles, surfaces, projection};
  await page.route("**/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    requests.push({method: request.method(), path: url.pathname, query: Object.fromEntries(url.searchParams), body: request.postData()});
    if (url.pathname === "/v1/portal/bootstrap") {
      return route.fulfill({json: {product: "FM NFCORE", version: "1.0", tenant_id: "tenant-contabil", role,
        unit_ids: null, platform_admin: false, permissions, supported_documents: ["nfe", "nfce", "nfse"],
        projection: {authorized_units: state.units, unit_scope: "all", ...state.projection}}});
    }
    const operation = url.pathname.match(/^\/v1\/portal\/operations\/([A-Za-z]+)$/)?.[1];
    if (operation && operations[operation]) return operations[operation](route, state);
    if (url.pathname.startsWith("/v1/portal/certificates/") && operations[url.pathname]) return operations[url.pathname](route, state);
    const surface = url.pathname.match(/^\/v1\/portal\/surfaces\/([a-z-]+)$/)?.[1];
    if (surface === "tax-reform") {
      const unit = url.searchParams.get("unit_id"), environment = url.searchParams.get("environment");
      return route.fulfill({json: {surface, rows: [profileRow(unit, environment, state.profiles[unit])]}});
    }
    if (surface) {
      const rows = typeof state.surfaces[surface] === "function" ? state.surfaces[surface](url) : state.surfaces[surface] || [];
      return route.fulfill({json: {surface, rows}});
    }
    return route.fulfill({status: 404, json: {detail: {code: "NOT_FOUND"}}});
  });
  return {requests, state};
}

const issuancePermissions = ["portal.read", "document.query", "document.issue", "document.cancel",
  "reconciliation.execute", "configuration.write", "audit.read"];

test("global client selector drives every screen filter and survives a reload", async ({page, context}) => {
  const {requests} = await portal(page, context, {
    permissions: issuancePermissions,
    projection: {available_surfaces: ["overview", "documents", "issuances", "reconciliation"], configured_fiscal_operations: []},
  });
  await page.goto("/");
  const unit = page.locator("#global-unit-selector");
  const environment = page.locator("#global-environment-selector");
  await expect(unit).toHaveValue("cliente-cajamar");
  await expect(page.locator("#authority-context")).toHaveText("tenant-contabil · Proprietário");
  await page.getByRole("button", {name: "Emissões", exact: true}).click();
  await expect(page.locator("#fiscal-unit-filter")).toHaveValue("cliente-cajamar");

  // Um clique no cabeçalho troca o cliente da tela aberta e das próximas.
  await unit.selectOption("cliente-sbc");
  await expect(page.locator("#fiscal-unit-filter")).toHaveValue("cliente-sbc");
  await expect.poll(() => requests.filter((item) => item.path === "/v1/portal/surfaces/issuances").at(-1)?.query.unit_id).toBe("cliente-sbc");
  await page.getByRole("button", {name: "Documentos", exact: true}).click();
  await expect(page.locator("#fiscal-unit-filter")).toHaveValue("cliente-sbc");
  await expect(environment.locator("option")).toHaveCount(1);

  // O filtro da tela também atualiza o cabeçalho.
  await page.locator("#fiscal-unit-filter").selectOption("cliente-cajamar");
  await expect(unit).toHaveValue("cliente-cajamar");
  await expect(environment.locator("option[value=production]")).toHaveText(/Produção — bloqueada/);
  await environment.selectOption("production");
  await expect(page.locator("#fiscal-environment-filter")).toHaveValue("production");
  await expect(page.locator("#global-production-lock")).toBeVisible();
  await expect(page.locator("#global-production-lock")).toHaveText("Produção bloqueada");
  await expect(page).toHaveURL(/unidade=cliente-cajamar/);
  await expect(page).toHaveURL(/ambiente=producao/);

  // A seleção fica no endereço da aba, sem armazenamento no navegador.
  await page.reload();
  await expect(unit).toHaveValue("cliente-cajamar");
  await expect(environment).toHaveValue("production");
  await expect(page.locator("#view-title")).toHaveText("Documentos");
  await expect(page.locator("#fiscal-unit-filter")).toHaveValue("cliente-cajamar");
  expect(await page.evaluate(() => [window.localStorage.length, window.sessionStorage.length].join(","))).toBe("0,0");
});

test("Cajamar sections appear only when the unit profile is Cajamar (IBGE 3509205)", async ({page, context}) => {
  const {requests} = await portal(page, context, {
    permissions: issuancePermissions,
    profiles: {"cliente-cajamar": CAJAMAR, "cliente-sbc": SAO_BERNARDO},
    projection: {available_surfaces: ["overview", "issuances", "reconciliation"],
      configured_fiscal_operations: ["cancelCajamarNfse", "reviewCajamarSubstitution", "inspectCajamarNfseCancellation"]},
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Emissões", exact: true}).click();
  await expect(page.locator("#cajamar-cancellation-form")).toBeVisible();
  await expect(page.getByRole("heading", {name: "Analisar substituição de NFS-e — Cajamar"})).toBeVisible();
  await expect(page.getByRole("link", {name: "Serviços fiscais oficiais de Cajamar"})).toBeVisible();
  await expect(page.locator("#reviewed-municipal-inspectCajamarNfseCancellation")).toBeVisible();

  await page.locator("#global-unit-selector").selectOption("cliente-sbc");
  await expect(page.locator("#fiscal-unit-filter")).toHaveValue("cliente-sbc");
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy", "false");
  for (const id of ["cajamar-cancellation-form", "cajamar-substitution-review-form", "reviewed-municipal-inspectCajamarNfseCancellation"]) {
    await expect(page.locator("#" + id)).toHaveCount(0);
  }
  await expect(page.locator("#workspace")).not.toContainText("Analisar substituição de NFS-e — Cajamar");
  await expect(page.locator("#workspace")).not.toContainText("Serviços fiscais oficiais de Cajamar");

  await page.getByRole("button", {name: "Conciliação", exact: true}).click();
  await expect(page.locator("#reviewed-municipal-inspectCajamarNfseCancellation")).toHaveCount(0);
  await page.locator("#global-unit-selector").selectOption("cliente-cajamar");
  await expect(page.locator("#reviewed-municipal-inspectCajamarNfseCancellation")).toBeVisible();
  // O município vem da mesma superfície da Reforma Tributária; nenhuma rota nova.
  expect(requests.some((item) => item.path === "/v1/portal/surfaces/tax-reform" && item.query.unit_id === "cliente-sbc")).toBe(true);
  expect(requests.every((item) => item.method === "GET")).toBe(true);
});

test("overview counts exactly the sidebar screens and shows a readable production state", async ({page, context}) => {
  const available = ["overview", "documents", "issuances", "capabilities", "audit", "companies"];
  await portal(page, context, {
    permissions: ["portal.read", "document.query", "audit.read", "configuration.write"],
    projection: {available_surfaces: available, configured_fiscal_operations: [],
      economy_center_available: false, economy_recovery_available: false},
  });
  await page.goto("/");
  const sidebar = await page.locator("#nav .nav-button[data-view]").count();
  // Telas derivadas (ex.: Cobertura Municipal e Operações) entram no menu e, portanto, na contagem.
  expect(sidebar).toBeGreaterThan(available.length);
  await expect(page.locator("#kpi-available-screens .nf-kpi-label")).toHaveText("Telas disponíveis");
  await expect(page.locator("#kpi-available-screens .nf-kpi-value")).toHaveText(String(sidebar));
  await expect(page.locator("#kpi-production-state .nf-kpi-value")).toHaveText("Bloqueada");
  await expect(page.locator("#kpi-production-state .nf-kpi-hint")).toContainText("Aguardando aprovação humana");
  await expect(page.locator("#kpi-production-state .nf-kpi-value")).not.toHaveText("—");
  // "Autoridade da sessão" aparece uma vez (título do painel), sem repetir no selo.
  await expect(page.locator("#workspace").getByText("Autoridade da sessão", {exact: true})).toHaveCount(1);
  await expect(page.locator("#workspace")).toContainText("Sessão autenticada");
  await expect(page.locator("#workspace")).toContainText("Central de economia disponível");
  await expect(page.locator("#workspace")).toContainText("Recuperação tributária disponível");
  await expect(page.locator("#workspace")).not.toContainText(/economy (center|recovery) available/i);
});

test("overview production KPI follows the state the API reports", async ({page, context}) => {
  await portal(page, context, {
    permissions: ["portal.read"],
    projection: {available_surfaces: ["overview"], production_state: "BLOCKED_EXTERNAL"},
  });
  await page.goto("/");
  await expect(page.locator("#kpi-production-state .nf-kpi-value")).toHaveText("Bloqueada");
  await expect(page.locator("#kpi-production-state .nf-kpi-hint")).toHaveText("Bloqueado por dependência externa");
});

test("technical enums are translated in Reforma Tributária and Auditoria", async ({page, context}) => {
  await portal(page, context, {
    permissions: ["portal.read", "audit.read"],
    projection: {available_surfaces: ["overview", "tax-reform", "audit"]},
    surfaces: {audit: [
      {event_id: "ev-1", occurred_at: "2026-12-23T12:00:00+00:00", action: "fiscal_intent.prepared", target_type: "fiscal_intent", target_id: "intent-1", correlation_id: "c-1", unit_id: "cliente-cajamar"},
      {event_id: "ev-2", occurred_at: "2026-12-23T12:01:00+00:00", action: "organization.onboarded", target_type: "organization", target_id: "org-1", correlation_id: "c-2", unit_id: null},
      {event_id: "ev-3", occurred_at: "2026-12-23T12:02:00+00:00", action: "unit.onboarded", target_type: "unit", target_id: "cliente-cajamar", correlation_id: "c-3", unit_id: "cliente-cajamar"},
    ]},
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Reforma Tributária", exact: true}).click();
  await expect(page.locator("#workspace")).toContainText("Não declarado");
  await expect(page.locator("#workspace")).toContainText("Não certificado");
  await expect(page.locator("#workspace")).not.toContainText(/declaration_not_configured|not_certified/);

  await page.getByRole("button", {name: "Auditoria", exact: true}).click();
  for (const label of ["Operação fiscal", "Organização", "Unidade"]) {
    await expect(page.locator("#workspace option", {hasText: label}).first()).toBeAttached();
  }
  await expect(page.locator("#workspace")).not.toContainText(/\b(fiscal_intent|organization)\b/);
});

test("issuance screen separates NFS-e, NF-e (55) and NFC-e (65) and folds normative parameters", async ({page, context}) => {
  await portal(page, context, {
    permissions: issuancePermissions,
    projection: {available_surfaces: ["overview", "issuances"], configured_fiscal_operations: []},
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Emissões", exact: true}).click();
  const tabs = page.getByRole("tablist", {name: "Tipo de documento"});
  await expect(tabs.getByRole("tab")).toHaveText(["NFS-e", "NF-e (55)", "NFC-e (65)"]);
  await expect(page.getByRole("tab", {name: "NFS-e"})).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#native-nfse-preparation")).toBeVisible();
  await expect(page.locator("#native-sale-preparation")).toBeHidden();

  // Parâmetros normativos recolhidos, mas ainda obrigatórios: a validação abre o bloco.
  const normative = page.locator("#native-nfse-normative-advanced");
  await expect(normative).not.toHaveAttribute("open", "");
  await expect(page.locator("#native-nfse-source-normative")).toBeHidden();
  await expect(page.locator("#native-nfse-source-normative")).toHaveAttribute("required", "");
  await page.locator("#native-nfse-preparation button[type=submit]").click();
  await expect(normative).toHaveAttribute("open", "");
  await expect(page.locator("#native-nfse-source-normative")).toBeVisible();

  await page.getByRole("tab", {name: "NF-e (55)"}).click();
  await expect(page.locator("#native-sale-preparation")).toBeVisible();
  await expect(page.locator("#native-nfse-preparation")).toBeHidden();
  await expect(page.locator('#native-sale-preparation select[name="document_kind"]')).toHaveValue("nfe");
  await expect(page.locator("#issuance-tab-context")).toContainText("modelo 55");
  // Teclado: seta para a direita vai para NFC-e.
  await page.getByRole("tab", {name: "NF-e (55)"}).press("ArrowRight");
  await expect(page.getByRole("tab", {name: "NFC-e (65)"})).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", {name: "NFC-e (65)"})).toBeFocused();
  await expect(page.locator('#native-sale-preparation select[name="document_kind"]')).toHaveValue("nfce");
});

test("certificates keep the governed reference form inside the advanced accordion", async ({page, context}) => {
  await portal(page, context, {
    permissions: ["portal.read", "certificate.manage", "integration.manage"],
    projection: {available_surfaces: ["overview", "certificates", "providers"],
      customer_configuration_operations: ["configureCertificates", "configureProviders"]},
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Certificados", exact: true}).click();
  await expect(page.locator("#a1-upload-form")).toBeVisible();
  const advanced = page.locator("#advanced-configuration");
  await expect(advanced.locator("summary")).toHaveText("Configuração avançada (opcional)");
  await expect(page.locator("#configuration-reference_id")).toBeHidden();
  await advanced.locator("summary").click();
  for (const field of ["expected_version", "reference_id", "kind", "provider_id"]) {
    await expect(page.locator("#configuration-" + field)).toBeVisible();
  }
  await page.getByRole("button", {name: "Provedores", exact: true}).click();
  await expect(page.locator("#configuration-binding_id")).toBeHidden();
  await expect(page.locator("#advanced-configuration summary")).toContainText("Configuração avançada");
});

test("client hub wizard orchestrates existing commands and lands on Emissões", async ({page, context}) => {
  const recorded = {onboard: [], profile: [], a1: [], providers: []};
  const fingerprint = "f".repeat(64);
  const {state} = await portal(page, context, {
    permissions: ["portal.read", "configuration.write", "certificate.manage", "integration.manage",
      "document.query", "document.issue", "audit.read"],
    units: [],
    projection: {available_surfaces: ["overview", "companies", "issuances", "certificates", "providers", "capabilities"],
      onboarding_stage: "unit_setup_required", capability_readiness_configured: true,
      configured_fiscal_operations: [], customer_configuration_operations: ["configureCertificates", "configureProviders"]},
    surfaces: {
      companies: [{tenant_id: "tenant-contabil", legal_name: "Contabilidade sintética", status: "onboarded"}],
      providers: () => recorded.providers.map((item) => ({unit_id: item.unit_id, environment: "homologation", record_type: "providers", ...item.values})),
      capabilities: (url) => ["nfe", "nfce", "nfse"].map((kind) => ({unit_id: url.searchParams.get("unit_id"), environment: "homologation",
        document_kind: kind, status: "declared", readiness: "HOMOLOGATION_READY"})),
    },
    operations: {
      onboardUnit: (route, current) => {
        expect(route.request().headers()["x-csrf-token"]).toBe("synthetic-csrf");
        expect(route.request().headers()["idempotency-key"].length).toBeGreaterThan(10);
        const body = route.request().postDataJSON();
        recorded.onboard.push(body);
        current.units = [{unit_id: body.unit_id, display_name: body.display_name, environments: ["homologation"]}];
        current.projection = {...current.projection, onboarding_stage: "basic_setup_complete"};
        return route.fulfill({json: {unit_id: body.unit_id, created: true}});
      },
      registerFiscalProfile: (route, current) => {
        const body = route.request().postDataJSON();
        recorded.profile.push(body);
        current.profiles[body.unit_id] = body.municipality_ibge_code;
        return route.fulfill({json: {status: "profile_effective"}});
      },
      "/v1/portal/certificates/a1": (route) => {
        const body = route.request().postDataJSON();
        recorded.a1.push(body);
        return route.fulfill({json: {status: "stored", fingerprint_sha256: fingerprint, expires_at: "2027-11-12T00:00:00+00:00"}});
      },
      "/v1/portal/certificates/a1/status": (route) => route.fulfill({json: {status: "stored", fingerprint_sha256: fingerprint, expires_at: "2027-11-12T00:00:00+00:00"}}),
      configureProviders: (route) => {
        expect(route.request().headers()["idempotency-key"].length).toBeGreaterThan(10);
        const body = route.request().postDataJSON();
        recorded.providers.push(body);
        return route.fulfill({json: {status: "configuration_recorded", version: 1}});
      },
    },
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Empresas", exact: true}).click();
  await page.locator("#client-hub-new").click();
  await expect(page.locator(".nf-wizard-steps li")).toHaveCount(4);
  await expect(page.locator(".nf-wizard-steps [aria-current=step]")).toContainText("Etapa 1");

  // Etapa 1a — unidade em homologação (onboardUnit existente).
  await page.locator("#configuration-wizard_unit_id").fill("cliente-novo");
  await page.locator("#configuration-wizard_display_name").fill("Cliente Novo Ltda");
  await page.getByRole("button", {name: "Criar unidade em homologação"}).click();
  // Etapa 1b — perfil fiscal (registerFiscalProfile existente, antes escondido em Reforma Tributária).
  const profile = page.locator("#rtc-profile-registration");
  await expect(profile).toBeVisible();
  await expect(page.locator("#global-unit-selector")).toHaveValue("cliente-novo");
  for (const [name, value] of Object.entries({cnpj: "12345678000195", legal_name: "Cliente Novo Ltda", primary_cnae: "6201501",
    municipal_registration: "998877", street: "Rua Sintética", number: "100", district: "Centro", municipality_name: "São Bernardo do Campo",
    state_code: "SP", municipality_ibge_code: SAO_BERNARDO, postal_code: "09700000"})) {
    await profile.locator(`input[name=${name}]`).fill(value);
  }
  await profile.locator("input[type=checkbox]").check();
  await profile.locator("select[name=crt]").selectOption("1");
  await profile.getByRole("button", {name: "Registrar perfil fiscal"}).click();

  // Etapa 2 — A1 herda o CNPJ da etapa 1.
  await expect(page.locator(".nf-wizard-steps [aria-current=step]")).toContainText("Etapa 2");
  const cnpj = page.locator("#configuration-issuer_cnpj");
  await expect(cnpj).toHaveValue("12345678000195");
  await expect(cnpj).toHaveAttribute("readonly", "");
  await expect(page.locator("#a1-cnpj-inherited")).toBeVisible();
  await page.locator("#configuration-pfx").setInputFiles({name: "cliente-novo.pfx", mimeType: "application/x-pkcs12", buffer: Buffer.from("synthetic-not-a-real-certificate")});
  await page.locator("#configuration-pfx_password").fill("synthetic-password");
  await page.getByRole("button", {name: "Armazenar A1 com segurança"}).click();
  await expect(page.locator("#a1-upload-form [role=status]")).toContainText("A1 gravado e recuperado");
  await expect(page.locator("#client-wizard-next")).toHaveText("Continuar para documentos");
  await page.locator("#client-wizard-next").click();

  // Etapa 3 — documentos viram vínculos pelos contratos que o servidor aceita.
  await expect(page.locator("#client-wizard-documents")).toContainText("NFS-e Nacional");
  await page.locator("#client-wizard-doc-nfse").check();
  await page.locator("#client-wizard-doc-nfe").check();
  await page.getByRole("button", {name: "Gerar vínculos em homologação"}).click();
  await expect(page.locator("#client-wizard-documents [role=status]")).toContainText("8 vínculo(s) gravado(s)");

  // Etapa 4 — prontidão consolidada.
  await page.getByRole("button", {name: "Continuar para prontidão"}).click();
  const readiness = page.locator("#client-wizard-readiness");
  await expect(readiness).toContainText("Recuperável no cofre");
  await expect(readiness).toContainText("8 habilitado(s)");
  await expect(readiness).toContainText("3 de 3 prontas para homologação");
  await mkdir(evidenceDir, {recursive: true});
  await page.screenshot({path: evidenceDir + "/onda1-assistente-prontidao-claro.png", fullPage: true});
  await page.locator("#theme-toggle").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.screenshot({path: evidenceDir + "/onda1-assistente-prontidao-escuro.png", fullPage: true});
  await page.locator("#client-wizard-go-issuances").click();
  await expect(page.locator("#view-title")).toHaveText("Emissões");
  await expect(page.locator("#global-unit-selector")).toHaveValue("cliente-novo");
  await expect(page.locator("#fiscal-unit-filter")).toHaveValue("cliente-novo");
  await expect(page.locator("#global-environment-selector")).toHaveValue("homologation");

  // Contratos enviados aos comandos existentes.
  expect(recorded.onboard).toEqual([{unit_id: "cliente-novo", display_name: "Cliente Novo Ltda"}]);
  expect(recorded.profile[0]).toMatchObject({unit_id: "cliente-novo", environment: "homologation", cnpj: "12345678000195", crt: 1,
    state_code: "SP", municipality_ibge_code: SAO_BERNARDO, state_registration_exempt: true});
  expect(recorded.a1[0]).toMatchObject({unit_id: "cliente-novo", environment: "homologation", issuer_cnpj: "12345678000195"});
  expect(recorded.a1[0].pfx_base64.length).toBeGreaterThan(10);
  const bindings = recorded.providers.map((item) => item.values);
  expect(recorded.providers.every((item) => item.unit_id === "cliente-novo" && item.environment === "homologation" && item.expected_version === 0)).toBe(true);
  expect(bindings.filter((item) => item.document_kind === "nfse").map((item) => [item.operation, item.provider_id]))
    .toEqual([["authorize", "nfse-nacional-producao-restrita"], ["query", "nfse-nacional-producao-restrita"], ["cancel", "nfse-nacional-producao-restrita"]]);
  expect(bindings.filter((item) => item.document_kind === "nfe").map((item) => item.operation))
    .toEqual(["authorize", "query", "cancel", "inutilize", "status"]);
  expect(bindings.filter((item) => item.document_kind === "nfe").every((item) => item.provider_id === "sefaz-sp-homologacao-nfe4")).toBe(true);
  expect(bindings.every((item) => item.state_code === "SP" && item.municipality_ibge_code === SAO_BERNARDO && item.enabled === true)).toBe(true);
  expect(new Set(bindings.map((item) => item.binding_id)).size).toBe(bindings.length);
  expect(bindings.every((item) => item.binding_id.startsWith("cliente-novo-"))).toBe(true);
  expect(state.units[0].unit_id).toBe("cliente-novo");
});

test("tax reform highlights consultative modules and links to company data", async ({page, context}) => {
  await portal(page, context, {
    permissions: ["portal.read", "audit.read", "configuration.write"],
    profiles: {"cliente-cajamar": CAJAMAR, "cliente-sbc": SAO_BERNARDO},
    projection: {available_surfaces: ["overview", "tax-reform", "companies"], configured_fiscal_operations: [],
      onboarding_stage: "basic_setup_complete"},
    surfaces: {companies: [{tenant_id: "tenant-contabil", legal_name: "Contabilidade sintética", status: "onboarded"}]},
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Reforma Tributária", exact: true}).click();
  const highlights = page.locator("#rtc-consultive-modules");
  await expect(highlights).toBeVisible();
  await expect(highlights.locator(".nf-consultive-tile strong")).toHaveText(["Simulador", "Comparador 2026", "Radar de Oportunidades", "Auditoria 60 meses"]);
  await highlights.getByRole("button", {name: /Comparador 2026/}).click();
  await expect(page.locator("#rtc-module-comparator")).toBeInViewport();
  await page.locator("#rtc-edit-company").click();
  await expect(page.locator("#view-title")).toHaveText("Empresas");
  await expect(page.locator("#client-wizard")).toContainText("Perfil fiscal vigente");
  await expect(page.locator("#client-wizard-cnpj")).toBeVisible();
});

test("new header and wizard controls follow the light and dark tokens", async ({page, context}) => {
  await portal(page, context, {
    permissions: issuancePermissions,
    projection: {available_surfaces: ["overview", "issuances"], configured_fiscal_operations: []},
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Emissões", exact: true}).click();
  await expect(page.getByRole("tab", {name: "NFS-e"})).toHaveAttribute("aria-selected", "true");
  const read = () => page.evaluate(() => {
    const css = (selector, property) => getComputedStyle(document.querySelector(selector))[property];
    const token = (name) => {
      const probe = document.createElement("span"); probe.style.color = `var(${name})`; document.body.append(probe);
      const value = getComputedStyle(probe).color; probe.remove(); return value;
    };
    const probeBg = (name) => {
      const probe = document.createElement("span"); probe.style.backgroundColor = `var(${name})`; document.body.append(probe);
      const value = getComputedStyle(probe).backgroundColor; probe.remove(); return value;
    };
    return {theme: document.documentElement.dataset.theme, scope: css("#global-scope", "backgroundColor"), surface: probeBg("--nf-surface"),
      tab: css(".nf-tab[aria-selected=true]", "color"), tabInk: document.documentElement.dataset.theme === "light" ? token("--nf-primary-strong") : token("--nf-primary-ink"),
      font: css("#global-unit-selector", "fontFamily")};
  });
  const first = await read();
  await page.locator("#theme-toggle").click();
  const second = await read();
  for (const sample of [first, second]) {
    expect(sample.scope).toBe(sample.surface);
    expect(sample.tab).toBe(sample.tabInk);
    expect(sample.font).toContain("Inter");
  }
  expect(first.theme).not.toBe(second.theme);
  expect(first.scope).not.toBe(second.scope);
  await mkdir(evidenceDir, {recursive: true});
  await page.screenshot({path: evidenceDir + `/onda1-emissoes-${second.theme}.png`});
});
