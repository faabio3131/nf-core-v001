import { expect, test } from "@playwright/test";

// #654 Block 3: scenarios that do not exist in the production tenant, proven against the
// REAL Portal + FastAPI backend + disposable PostgreSQL schema (tests/e2e/web_scenarios_pg_fixture.py).
// Synthetic tenant/units/profiles only. No route is mocked: the only interception below delays a
// real response to observe the loading state. Bling's external HTTP/OAuth boundary is never called.
const withBling = "https://127.0.0.1:4177";
const withoutBling = "https://127.0.0.1:4178";
const password = "synthetic-p02-http-password-2026";

test.beforeEach(() => {
  test.skip(!process.env.NFCORE_TEST_POSTGRES_DSN, "Disposable PostgreSQL required; mandatory in CI");
});

/** @param {import("@playwright/test").Page} page */
async function login(page, origin, account) {
  await page.goto(origin + "/");
  await page.locator("#login-email").fill(account + "@example.com");
  await page.locator("#login-password").fill(password);
  await page.locator("#login-form button[type=submit]").click();
  await expect(page.locator("#authority-context")).toContainText(account === "other" ? "tenant-b" : "tenant-a");
}
/** @param {import("@playwright/test").Page} page */
async function openView(page, id, label) {
  await page.locator('.nav-button[data-view="' + id + '"]').click();
  await expect(page.locator("#view-title")).toHaveText(label);
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy", "false");
}
/** @param {import("@playwright/test").Page} page */
async function selectScope(page, unit, environment = "homologation") {
  await page.locator("#fiscal-unit-filter").selectOption(unit);
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy", "false");
  await page.locator("#fiscal-environment-filter").selectOption(environment);
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy", "false");
}

test("G-04 positive: Extrema/MG effective profile in PostgreSQL enables the preparation form", async ({ page }) => {
  const writes = [];
  page.on("request", request => { if (request.method() !== "GET") writes.push(request.url()); });
  await login(page, withBling, "owner");
  await openView(page, "issuances", "Emissões");
  await selectScope(page, "unit-a");
  const form = page.locator("#extrema-nfse-preparation");
  await expect(form).toBeVisible();
  await expect(page.locator("#workspace")).toContainText("Somente para emitentes de Extrema/MG");
  await expect(page.locator("#critical-state")).toContainText("Aguardando aprovação humana");
  // Same unit in production: hidden (preparation exists only in homologation).
  await selectScope(page, "unit-a", "production");
  await expect(form).toHaveCount(0);
  // Read-only scenario: only login may write; the form was never submitted.
  expect(writes.filter(url => !url.endsWith("/v1/auth/login"))).toEqual([]);
});

test("G-04 negative: other municipality and missing profile stay fail-closed per unit", async ({ page }) => {
  await login(page, withBling, "owner");
  await openView(page, "issuances", "Emissões");
  const form = page.locator("#extrema-nfse-preparation");
  await selectScope(page, "unit-b");
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy", "false");
  await expect(form).toHaveCount(0);
  await expect(page.locator("#native-nfse-preparation")).toBeVisible();
  await selectScope(page, "unit-c");
  await expect(form).toHaveCount(0);
  await expect(page.locator("#workspace")).toContainText("não foi possível confirmar o perfil fiscal vigente");
  await selectScope(page, "unit-a");
  await expect(form).toBeVisible();
});

test("G-04 isolation: restricted user and another tenant never see unit-a Extrema data", async ({ page, browser }) => {
  await login(page, withBling, "operator");
  await openView(page, "issuances", "Emissões");
  const options = await page.locator("#fiscal-unit-filter option").evaluateAll(items => items.map(item => item.getAttribute("value")));
  expect(options).toEqual(["unit-a"]);
  await expect(page.locator("#extrema-nfse-preparation")).toHaveCount(0); // operator role cannot prepare
  const crossUnit = await page.evaluate(async () => (await fetch(
    "/v1/portal/surfaces/tax-reform?unit_id=unit-b&environment=homologation&limit=1&offset=0",
    {credentials: "same-origin"})).status);
  expect(crossUnit).toBe(403);
  // tenant-b owns a unit with the SAME id "unit-a" but no profile: no leakage of tenant-a's MG profile.
  const otherContext = await browser.newContext({ignoreHTTPSErrors: true, timezoneId: "America/Sao_Paulo"});
  const other = await otherContext.newPage();
  await login(other, withBling, "other");
  const profile = await other.evaluate(async () => (await (await fetch(
    "/v1/portal/surfaces/tax-reform?unit_id=unit-a&environment=homologation&limit=1&offset=0",
    {credentials: "same-origin"})).json()).rows[0]);
  expect(profile.status).toBe("fiscal_profile_not_configured");
  expect(JSON.stringify(profile)).not.toContain("3125101");
  await openView(other, "issuances", "Emissões");
  await selectScope(other, "unit-a");
  await expect(other.locator("#extrema-nfse-preparation")).toHaveCount(0);
  await otherContext.close();
});

for (const timezoneId of ["America/Sao_Paulo", "UTC", "Asia/Tokyo", "America/Los_Angeles"]) {
  test.describe("G-03 dates in " + timezoneId, () => {
    test.use({timezoneId});
    test("civil date stays 01/01/2026; instants follow the browser zone", async ({ page }) => {
      await login(page, withBling, "owner");
      await openView(page, "tax-reform", "Reforma Tributária");
      await selectScope(page, "unit-a");
      const workspace = page.locator("#workspace");
      await expect(workspace).toContainText("desde 01/01/2026");
      await expect(workspace).not.toContainText("2026-01-01");
      await expect(workspace).not.toContainText("31/12/2025");
      await openView(page, "audit", "Auditoria");
      // Instant persisted by the real backend in PostgreSQL (server UTC clock).
      const instant = await page.evaluate(async () => (await (await fetch(
        "/v1/portal/surfaces/audit?limit=1&offset=0", {credentials: "same-origin"})).json()).rows[0].occurred_at);
      expect(instant).toMatch(/[+-]00:00$|Z$/);
      const expected = new Intl.DateTimeFormat("pt-BR", {dateStyle: "short", timeStyle: "medium", timeZone: timezoneId})
        .format(new Date(instant));
      const rows = page.locator("#workspace .grid-list .row");
      await expect(rows.first()).toBeVisible();
      for (const summary of await rows.locator("summary").all()) await summary.click();
      await expect(workspace).toContainText(expected);
      await expect(workspace).not.toContainText(instant);
    });
  });
}

test("Capabilities: declared, not declared and blocked come from the governed authority", async ({ page }) => {
  await login(page, withBling, "owner");
  await openView(page, "capabilities", "Capacidades");
  await selectScope(page, "unit-a");
  const workspace = page.locator("#workspace");
  const read = async () => page.evaluate(async () => {
    const unit = /** @type {HTMLSelectElement} */ (document.querySelector("#fiscal-unit-filter")).value;
    const rows = (await (await fetch("/v1/portal/surfaces/capabilities?unit_id=" + unit
      + "&environment=homologation&limit=100&offset=0", {credentials: "same-origin"})).json()).rows;
    return Object.fromEntries(rows.map(row => [row.document_kind, row.status]));
  });
  expect(await read()).toEqual({nfe: "not_declared", nfce: "not_declared", nfse: "declared"});
  await expect(workspace).toContainText("Declarada");
  await expect(workspace).toContainText("Não declarada");
  await expect(workspace).not.toContainText(/HOMOLOGATION_READY|PRODUCTION_APPROVED|Produção aprovada/);
  await selectScope(page, "unit-b");
  expect(await read()).toEqual({nfe: "declared", nfce: "not_declared", nfse: "not_declared"});
  await selectScope(page, "unit-c");
  expect(await read()).toEqual({nfe: "blocked", nfce: "blocked", nfse: "blocked"});
  await expect(workspace).toContainText("Bloqueado");
  await expect(workspace).not.toContainText("Declarada");
});

test("Bling: loading, empty and success states against real PostgreSQL routes", async ({ page }) => {
  let release = () => {};
  const held = new Promise(resolve => { release = resolve; });
  let delayed = false;
  await page.route("**/v1/portal/integrations/bling/installations/available*", async route => {
    const upstream = await route.fetch(); // real backend response, only delayed once
    if (!delayed) { delayed = true; await held; }
    await route.fulfill({response: upstream});
  });
  await login(page, withBling, "owner");
  await openView(page, "integrations", "Integrações");
  const panel = page.locator(".bling-operations");
  await expect(panel).toContainText("Consultando instalações da unidade autorizada...");
  release();
  await expect(panel).toContainText("Nenhuma empresa Bling cadastrada");
  await panel.getByRole("button", {name: "Criar vínculo fiscal Bling"}).click();
  await expect(panel.locator("select").first().locator("option")).toHaveCount(1);
  await panel.getByLabel("ID da empresa no Bling").fill("987654321");
  await panel.getByRole("button", {name: "Cadastrar empresa Bling"}).click();
  await expect(panel.locator("option", {hasText: "Empresa 987654321"})).toHaveCount(1);
  await expect(panel).not.toContainText("Nenhuma empresa Bling cadastrada");
});

test("Bling: unavailable state when the multi-installation authority is not composed", async ({ page }) => {
  await login(page, withoutBling, "owner");
  await openView(page, "integrations", "Integrações");
  await expect(page.locator(".bling-operations")).toContainText("Painel de várias empresas indisponível");
  const status = await page.evaluate(async () => (await fetch(
    "/v1/portal/integrations/bling/installations/available?unit_id=unit-a", {credentials: "same-origin"})).status);
  expect(status).toBe(404); // same contract as production today (Bling not enabled)
});
