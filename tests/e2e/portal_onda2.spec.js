import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";

// Onda 2 do portal: autoatendimento fiscal. Somente fixtures sintéticas no navegador, sem dados de clientes.
// Mesmo diretório que a CI publica como evidência visual do portal (nfcore-portal-ux-<sha>).
const evidenceDir = ".artifacts/p02-t07";
const SAO_BERNARDO = "3548708";
const SYNTHETIC_CNPJ = "11222333000181";

const baseUnits = [
  {unit_id: "cliente-sbc", display_name: "Cliente São Bernardo", environments: ["homologation", "production"]},
  {unit_id: "cliente-dois", display_name: "Cliente Dois", environments: ["homologation"]},
];

/** Perfil fiscal sintético completo, na mesma forma que a superfície tax-reform devolve na Onda 2. */
function fullProfile(unit, environment) {
  return {unit_id: unit, environment, record_type: "rtc_issuer", status: "profile_effective", profile_version: 1,
    legal_name: "Cliente sintético " + unit, crt: 1, primary_cnae: "6201501", state_code: "SP",
    municipality_ibge_code: SAO_BERNARDO, effective_from: "2026-12-01T03:00:00+00:00", effective_to: null,
    cnpj: SYNTHETIC_CNPJ, state_registration: "", state_registration_exempt: true, municipal_registration: "998877",
    street: "Rua Sintética", number: "100", district: "Centro", municipality_name: "São Bernardo do Campo",
    postal_code: "09700000", federal_regime_status: "declaration_not_configured", calculation_status: "not_certified"};
}

async function session(context) {
  await context.addCookies([
    {name: "nfcore_session", value: "synthetic-session", domain: "127.0.0.1", path: "/"},
    {name: "nfcore_csrf", value: "synthetic-csrf", domain: "127.0.0.1", path: "/"},
  ]);
}

/** Roteador sintético único para /v1. */
async function portal(page, context, {permissions, projection = {}, units = baseUnits, surfaces = {}, operations = {}, routes = {}, role = "owner"}) {
  await session(context);
  const requests = [];
  const state = {units, projection};
  await page.route("**/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    requests.push({method: request.method(), path: url.pathname, query: Object.fromEntries(url.searchParams), body: request.postData()});
    if (url.pathname === "/v1/portal/bootstrap") {
      return route.fulfill({json: {product: "FM NFCORE", version: "1.0", tenant_id: "tenant-contabil", role,
        unit_ids: null, platform_admin: false, permissions, supported_documents: ["nfe", "nfce", "nfse"],
        projection: {authorized_units: state.units, unit_scope: "all", ...state.projection}}});
    }
    if (routes[url.pathname]) return routes[url.pathname](route, url);
    const operation = url.pathname.match(/^\/v1\/portal\/operations\/([A-Za-z]+)$/)?.[1];
    if (operation && operations[operation]) return operations[operation](route, state);
    const surface = url.pathname.match(/^\/v1\/portal\/surfaces\/([a-z-]+)$/)?.[1];
    if (surface === "tax-reform") {
      return route.fulfill({json: {surface, rows: [fullProfile(url.searchParams.get("unit_id"), url.searchParams.get("environment"))]}});
    }
    if (surface) {
      const rows = typeof surfaces[surface] === "function" ? surfaces[surface](url) : surfaces[surface] || [];
      return route.fulfill({json: {surface, rows}});
    }
    return route.fulfill({status: 404, json: {detail: {code: "NOT_FOUND"}}});
  });
  return {requests, state};
}

async function noBrowserStorage(page) {
  expect(await page.evaluate(() => [window.localStorage.length, window.sessionStorage.length].join(","))).toBe("0,0");
}

test("production banner and overview follow the real server lock", async ({page, context}) => {
  await portal(page, context, {
    permissions: ["portal.read"],
    projection: {available_surfaces: ["overview"], production_state: "APPROVED",
      production_lock: {locked: false, released_units: ["cliente-sbc"], source: "server_production_grants"}},
  });
  await page.goto("/");
  await expect(page.locator("#critical-state")).toBeHidden();
  await expect(page.locator("#kpi-production-state .nf-kpi-value")).toHaveText("Liberada");
  await expect(page.locator("#kpi-production-state .nf-kpi-hint")).toHaveText("Liberada pelo servidor em 1 unidade(s): cliente-sbc");
  await noBrowserStorage(page);
});

test("locked production keeps the human approval banner visible", async ({page, context}) => {
  await portal(page, context, {
    permissions: ["portal.read"],
    projection: {available_surfaces: ["overview"], production_state: "HUMAN_APPROVAL_REQUIRED",
      production_lock: {locked: true, released_units: [], source: "server_production_grants"}},
  });
  await page.goto("/");
  await expect(page.locator("#critical-state")).toBeVisible();
  await expect(page.locator("#critical-state")).toContainText("Aguardando aprovação humana");
  await expect(page.locator("#kpi-production-state .nf-kpi-value")).toHaveText("Bloqueada");
});

test("full issuer profile edit keeps the CNPJ and posts a new audited version", async ({page, context}) => {
  const edits = [];
  await portal(page, context, {
    permissions: ["portal.read", "audit.read", "configuration.write"],
    projection: {available_surfaces: ["overview", "tax-reform"], configured_fiscal_operations: [], onboarding_stage: "basic_setup_complete"},
    operations: {
      updateFiscalProfile: (route) => {
        expect(route.request().headers()["idempotency-key"].length).toBeGreaterThan(10);
        edits.push(route.request().postDataJSON());
        return route.fulfill({json: {status: "profile_superseded", version: 2, replay: false}});
      },
    },
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Reforma Tributária", exact: true}).click();
  await page.getByText("Editar cadastro completo do emitente").click();
  const form = page.locator("#rtc-profile-edit");
  await expect(form.locator("input[name=cnpj]")).toHaveValue(SYNTHETIC_CNPJ);
  await expect(form.locator("input[name=cnpj]")).toHaveAttribute("readonly", "");
  await expect(form.locator("input[name=street]")).toHaveValue("Rua Sintética");
  await form.locator("input[name=district]").fill("Jardim Sintético");
  await form.locator("input[name=confirm_profile_edit]").check();
  await form.getByRole("button", {name: "Salvar nova versão do perfil"}).click();
  await expect.poll(() => edits.length).toBe(1);
  expect(edits[0]).toMatchObject({unit_id: "cliente-sbc", environment: "homologation", expected_version: 1,
    cnpj: SYNTHETIC_CNPJ, district: "Jardim Sintético", street: "Rua Sintética", state_registration_exempt: true, crt: 1});
  await noBrowserStorage(page);
});

test("wizard reuses the API CNPJ and closes when the header selector changes the unit", async ({page, context}) => {
  await portal(page, context, {
    permissions: ["portal.read", "configuration.write", "certificate.manage", "integration.manage", "document.query"],
    projection: {available_surfaces: ["overview", "companies"], onboarding_stage: "basic_setup_complete",
      configured_fiscal_operations: [], customer_configuration_operations: ["configureProviders"]},
    surfaces: {companies: [{tenant_id: "tenant-contabil", legal_name: "Contabilidade sintética", status: "onboarded"}]},
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Empresas", exact: true}).click();
  await page.locator("#client-hub-review").click();
  const wizard = page.locator("#client-wizard");
  await expect(wizard).toContainText("CNPJ do emitente");
  await expect(wizard).toContainText(SYNTHETIC_CNPJ);
  await expect(page.locator("#client-wizard-cnpj")).toHaveCount(0);
  await expect(page.locator("#client-wizard-profile-edit")).toHaveCount(1);

  await page.locator("#global-unit-selector").selectOption("cliente-dois");
  await expect(page.locator("#client-wizard")).toHaveCount(0);
  await expect(page.locator("#client-wizard-closed")).toContainText("assistente de cliente foi fechado");
  await expect(page.locator("#global-unit-selector")).toHaveValue("cliente-dois");
  await noBrowserStorage(page);
});

test("wizard updates an existing provider binding with the version it read", async ({page, context}) => {
  const posted = [];
  const existing = ["authorize", "query", "cancel"].map((operation) => ({unit_id: "cliente-sbc", environment: "homologation",
    record_type: "providers", binding_id: `vinculo-antigo-${operation}`, document_kind: "nfse", state_code: "SP",
    municipality_ibge_code: SAO_BERNARDO, operation, provider_id: "provedor-antigo", enabled: true, version: 3}));
  await portal(page, context, {
    permissions: ["portal.read", "configuration.write", "certificate.manage", "integration.manage", "document.query"],
    projection: {available_surfaces: ["overview", "companies", "providers"], onboarding_stage: "basic_setup_complete",
      configured_fiscal_operations: [], customer_configuration_operations: ["configureProviders"]},
    surfaces: {companies: [{tenant_id: "tenant-contabil", legal_name: "Contabilidade sintética", status: "onboarded"}],
      providers: existing},
    operations: {
      configureProviders: (route) => {
        const body = route.request().postDataJSON();
        posted.push(body);
        return route.fulfill({json: {status: "configuration_recorded", version: body.expected_version + 1}});
      },
    },
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Empresas", exact: true}).click();
  await page.locator("#client-hub-review").click();
  await page.getByRole("button", {name: "Continuar para o certificado A1"}).click();
  await page.locator("#client-wizard-next").click();
  await page.locator("#client-wizard-doc-nfse").check();
  await page.getByRole("button", {name: "Gerar vínculos em homologação"}).click();
  await expect(page.locator("#client-wizard-documents [role=status]")).toContainText("0 vínculo(s) gravado(s), 3 atualizado(s)");
  expect(posted).toHaveLength(3);
  for (const body of posted) {
    expect(body.expected_version).toBe(3);
    expect(body.values.binding_id).toBe(`vinculo-antigo-${body.values.operation}`);
    expect(body.values.provider_id).not.toBe("provedor-antigo");
  }
});

test("fiscal settings save ISS defaults and a masked CSC, then prefill the NFS-e form", async ({page, context}) => {
  const settings = {unit_id: "cliente-sbc", environment: "homologation", vault_available: true,
    nfse: {configured: false, version: 0}, nfce: {configured: false, version: 0, csc_configured: false},
    usage: "prefill_only_reviewed_per_document"};
  const saved = [];
  await portal(page, context, {
    permissions: ["portal.read", "configuration.write", "certificate.manage", "document.issue", "document.query", "audit.read"],
    projection: {available_surfaces: ["overview", "settings", "issuances"], configured_fiscal_operations: [],
      customer_configuration_operations: []},
    routes: {"/v1/portal/fiscal-settings": (route, url) => {
      expect(url.searchParams.get("unit_id")).toBe("cliente-sbc");
      return route.fulfill({json: settings, headers: {"Cache-Control": "no-store"}});
    }},
    operations: {
      configureNfseDefaults: (route) => {
        expect(route.request().headers()["idempotency-key"].length).toBeGreaterThan(10);
        const body = route.request().postDataJSON();
        saved.push(body);
        settings.nfse = {configured: true, version: body.expected_version + 1, ...body.values, updated_at: "2026-12-24T12:00:00+00:00"};
        return route.fulfill({json: {status: "fiscal_settings_saved", kind: "nfse", version: settings.nfse.version, ...body.values}});
      },
      configureNfceCsc: (route) => {
        const body = route.request().postDataJSON();
        saved.push(body);
        const masked = "••••••••" + body.values.csc.slice(-4);
        settings.nfce = {configured: true, version: body.expected_version + 1, csc_configured: true,
          csc_id: body.values.csc_id.padStart(6, "0"), csc_masked: masked, updated_at: "2026-12-24T12:00:00+00:00"};
        return route.fulfill({json: {status: "fiscal_settings_saved", kind: "nfce", version: settings.nfce.version,
          csc_id: settings.nfce.csc_id, csc_masked: masked}});
      },
    },
  });
  await page.goto("/");
  await page.getByRole("button", {name: "Configurações", exact: true}).click();
  const panel = page.locator("#fiscal-settings-panel");
  await expect(panel.locator("#fiscal-settings-nfse")).toBeVisible();

  await page.locator("#fiscal-settings-iss-rate").fill("2.5");
  await page.locator("#fiscal-settings-national-taxation-code").fill("010101");
  await page.locator("#fiscal-settings-iss-withheld").selectOption("false");
  await page.getByRole("button", {name: "Salvar padrões de NFS-e"}).click();
  await expect(page.locator("#fiscal-settings-nfse-current")).toContainText("Salvo na versão 1: ISS 2.5%");
  expect(saved[0]).toMatchObject({unit_id: "cliente-sbc", environment: "homologation", expected_version: 0,
    values: {iss_rate: "2.5", national_taxation_code: "010101", municipal_service_code: "", iss_withheld: false}});

  const secret = "SYNTHETICCSC0000ABCD1234";
  await page.locator("#fiscal-settings-csc-id").fill("1");
  await page.locator("#fiscal-settings-csc").fill(secret);
  await expect(page.locator("#fiscal-settings-csc")).toHaveAttribute("type", "password");
  await page.getByRole("button", {name: "Salvar CSC"}).click();
  await expect(page.locator("#fiscal-settings-nfce-current")).toContainText("identificador 000001, ••••••••1234");
  // O CSC nunca volta à tela: o campo novo vem vazio e o valor completo não aparece em lugar nenhum.
  await expect(page.locator("#fiscal-settings-csc")).toHaveValue("");
  await expect(page.locator("body")).not.toContainText(secret);
  expect(saved[1]).toMatchObject({expected_version: 0, values: {csc_id: "1", csc: secret}});
  await noBrowserStorage(page);

  await mkdir(evidenceDir, {recursive: true});
  await page.screenshot({path: evidenceDir + "/onda2-configuracao-fiscal-claro.png", fullPage: true});
  await page.locator("#theme-toggle").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.locator("#fiscal-settings-panel")).toBeVisible();
  await page.screenshot({path: evidenceDir + "/onda2-configuracao-fiscal-escuro.png", fullPage: true});

  // Os padrões salvos só preenchem os campos vazios da preparação; a revisão continua obrigatória.
  await page.getByRole("button", {name: "Emissões", exact: true}).click();
  await expect(page.locator("#native-nfse-national-taxation-code")).toHaveValue("010101");
  await expect(page.locator("#native-nfse-preparation select[name=iss_withheld]")).toHaveValue("false");
  await page.locator("#native-nfse-gross-amount").fill("1000.00");
  await page.locator("#native-nfse-deduction-amount").fill("0.00");
  await expect(page.locator("#native-nfse-defaults-hint")).toContainText("R$ 25.00");
  await expect(page.locator("#native-nfse-iss-amount")).toHaveValue("");
  await page.screenshot({path: evidenceDir + "/onda2-nfse-preenchida-escuro.png", fullPage: true});
});
