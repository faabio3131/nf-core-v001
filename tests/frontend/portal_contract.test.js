import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const html = await readFile(new URL("../../portal/index.html", import.meta.url), "utf8");
const script = await readFile(new URL("../../portal/app.js", import.meta.url), "utf8");
const styles = await readFile(new URL("../../portal/styles.css", import.meta.url), "utf8");
const runtimeStyles = await readFile(new URL("../../portal/runtime.css", import.meta.url), "utf8");


test("portal uses authenticated backend contracts", () => {
  assert.match(script, /\/v1\/auth\/login/);
  assert.match(script, /\/v1\/portal\/bootstrap/);
  assert.match(script, /\/v1\/portal\/surfaces\//);
  assert.match(script, /\/v1\/portal\/operations\//);
  assert.match(script, /credentials: "same-origin"/);
});


test("browser never supplies tenant or role authority", () => {
  assert.doesNotMatch(script, /X-FM-Tenant-Id/);
  assert.doesNotMatch(script, /X-FM-Unit-Id/);
  assert.doesNotMatch(script, /localStorage/);
  assert.doesNotMatch(script, /sessionStorage/);
  assert.match(html, /O navegador nunca é autoridade/);
});


test("mutations carry CSRF and idempotency controls", () => {
  assert.match(script, /X-CSRF-Token/);
  assert.match(script, /Idempotency-Key/);
  assert.match(script, /crypto\.randomUUID\(\)/);
  assert.match(script, /onboardUnit/);
});


test("portal keeps accessible login and governed operation surfaces", () => {
  assert.match(html, /id="login-form"/);
  assert.match(html, /autocomplete="username"/);
  assert.match(html, /autocomplete="current-password"/);
  assert.match(html, /aria-labelledby="operation-dialog-title"/);
  assert.match(html, /role="alert"/);
  assert.doesNotMatch(html, /Payload JSON/);
  assert.match(html, /id="operation-access-key"/);
  assert.match(html, /id="operation-authorization-protocol"/);
  assert.match(html, /id="operation-inutilization-field"/);
  assert.match(script, /operationPayloadForSelection/);
});


test("commercial recovery is browser-usable without exposing reset token on request", () => {
  assert.match(html, /id="forgot-password-action"/);
  assert.match(html, /id="password-reset-request-form"/);
  assert.match(html, /autocomplete="new-password"/);
  assert.match(html, /minlength="12"/);
  assert.match(html, /maxlength="1024"/);
  assert.match(html, /aria-describedby="password-policy"/);
  assert.match(html, /gerenciadores de senha são aceitas/);
  assert.match(script, /PASSWORD_POLICY_INVALID/);
  assert.match(script, /PASSWORD_RESET_NOT_USABLE/);
  assert.match(script, /\/v1\/auth\/password-reset\/request/);
  assert.match(script, /\/v1\/auth\/password-reset\/complete/);
  assert.match(script, /reset_token/);
  assert.doesNotMatch(script, /console\.log/);
});


test("navigation is constrained by backend-declared durable surfaces", () => {
  assert.match(script, /available_surfaces/);
  assert.match(script, /availableSurfaces\(\)/);
  assert.match(script, /allowed === null \|\| allowed\.has\(id\)/);
});


test("premium design system preserves responsive and accessibility contracts", () => {
  assert.match(styles, /--brand-primary:/);
  assert.match(styles, /--brand-cyan:/);
  assert.match(styles, /--radius-lg:/);
  assert.match(styles, /@media \(max-width: 760px\)/);
  assert.match(styles, /@media \(prefers-reduced-motion: reduce\)/);
  assert.match(runtimeStyles, /:focus-visible/);
  assert.match(runtimeStyles, /button:disabled/);
  assert.match(runtimeStyles, /prefers-contrast: more/);
  assert.match(runtimeStyles, /prefers-reduced-motion: reduce/);
});


test("platform pricing administration is backend-authorized and zero-code", () => {
  assert.match(script, /pricing-admin/);
  assert.match(script, /\/v1\/admin\/pricing/);
  assert.match(script, /expected_version/);
  assert.match(script, /X-CSRF-Token/);
  assert.match(script, /platform_admin/);
  assert.match(script, /Sem preço comercial publicado|UNPRICED/);
  assert.doesNotMatch(script, /base_amount\s*:\s*["']\d/);
});


test("commercial release governance is explicit, human-controlled and separated from checkout", () => {
  assert.match(script, /commercial-release/);
  assert.match(script, /\/v1\/admin\/commercial-release/);
  assert.match(script, /commercial_approved/);
  assert.match(script, /human_decision_reference/);
  assert.match(script, /A aprovação comercial nunca é inferida/);
  assert.match(script, /Pagamento e produção fiscal permanecem autoridades separadas/);
});


test("Cakto checkout administration reuses governed bindings without secret material", () => {
  assert.match(script, /checkout-admin/);
  assert.match(script, /\/v1\/admin\/checkout\/cakto/);
  assert.match(script, /cakto:\/\/PRODUCT_ID\/OFFER_ID/);
  assert.match(script, /X-CSRF-Token/);
  assert.match(script, /Client secret, token e webhook secret nunca pertencem/);
  assert.doesNotMatch(script, /client_secret\s*[:=]/i);
});

test("activation delivery consumes the reset token from the URL fragment", () => {
  assert.match(script, /window\.location\.hash/);
  assert.match(script, /fragment\.get\("token"\)/);
  assert.match(script, /fragment\.delete\("token"\)/);
});

test("tenant user administration is session-authorized and cannot grant platform authority", () => {
  assert.match(script, /createUser/);
  assert.match(script, /updateUser/);
  assert.match(script, /user\.manage/);
  assert.match(script, /user-administration-form/);
  assert.match(script, /target_role/);
  assert.match(script, /target_unit_ids/);
  assert.match(script, /administrador da plataforma não pode ser concedido aqui/);
  assert.match(script, /sessões anteriores revogadas/);
  assert.doesNotMatch(script, /platform_admin\s*:\s*true/);
});

test("billing plans and usage remain read-only canonical projections", () => {
  assert.match(script, /usage.*Uso/);
  assert.match(script, /billing.*Cobrança/);
  assert.match(script, /plans.*Planos/);
  assert.match(script, /autoridades comerciais canônicas do NFCore/);
  assert.match(script, /Provedores externos permanecem adaptadores e não definem assinatura, plano, direitos de acesso ou uso/);
  assert.doesNotMatch(script, /updateSubscription|setBillingStatus|recordUsage/);
});

test("customer configuration forms use existing portal commands and distinguish approval from delivery", () => {
  for (const operation of ["configureCertificates", "configureProviders", "configureWebhooks", "configureIntegrations", "configureSettings"]) assert.ok(script.includes(operation));
  assert.match(script, /customer_configuration_operations/);
  assert.match(script, /customer-configuration-form/);
  assert.match(script, /Verificação operacional não confirmada/);
  assert.match(script, /Solicitar entrega após aprovação da plataforma/);
  assert.match(script, /egress-decision-form/);
  assert.match(script, /if \(!bootstrapState\?\.platform_admin\) return/);
});


test("password visibility and creation guidance use the canonical policy", () => {
  assert.ok(html.includes('id="login-password-guidance"'));
  assert.ok(html.includes("12 a 1.024 caracteres"));
  assert.ok(html.includes("letras, números, espaços e símbolos são aceitos"));
  assert.ok(html.includes('data-password-toggle="login-password"'));
  assert.ok(html.includes('data-password-toggle="password-reset-new-password"'));
  assert.ok(html.includes('aria-pressed="false"'));
  assert.ok(script.includes('input.type = show ? "text" : "password"'));
  assert.ok(script.includes('button.setAttribute("aria-pressed", String(show))'));
});

test("user administration keeps success acknowledgement after refreshed workspace", () => {
  assert.match(script, /await renderSurface\("users"\);\s*\/\/ Re-render replaces the form/);
  assert.match(script, /workspace\.querySelector\("#user-administration-form \[role='status'\]"\)/);
  assert.match(script, /visibleStatus\.textContent = confirmation/);
});

test("outdated portal requests cannot overwrite current navigation on success or error", () => {
  assert.match(script, /const response = await api\(`\/v1\/portal\/surfaces\/.*?\n\s*\/\/ A prior request cannot overwrite/);
  assert.match(script, /if \(generation !== surfaceGeneration\) return;\s*const grid/);
  assert.match(script, /catch \(error\) \{\s*if \(generation !== surfaceGeneration\) return;\s*loading\.textContent/);
});

test("fiscal actions require current authorized unit and environment", () => {
  assert.match(script, /const authorizedScope = authorizedFiscalUnits\(\)\.some/);
  assert.match(script, /unit\.unit_id === selectedFiscalUnit && unit\.environments\.includes\(selectedFiscalEnvironment\)/);
  assert.match(script, /option\.disabled = !authorizedScope \|\| !configured\.includes\(option\.value\)/);
});


test("RTC screen uses the existing authenticated scoped portal and does not invent tax results", () => {
  assert.match(script, /\["tax-reform", "Reforma Tributária"\]/);
  assert.match(script, /appendRtcIssuerSummary\(article, rows\)/);
  assert.match(script, /issuer\.status === "profile_effective"/);
  assert.match(script, /Lucro Real \/ Presumido \/ Simples/);
  assert.match(script, /O CRT não define sozinho o regime de IRPJ\/CSLL/);
  assert.match(script, /nenhuma emissão ou cálculo fiscal é executado nesta tela/);
  assert.doesNotMatch(script, /\/v1\/rtc\/calculate/);
});

test("fiscal profile CRT has no silent default and record details are readable", () => {
  assert.match(script, /crtPlaceholder\.value = ""; crtPlaceholder\.textContent = "Selecione o CRT"/);
  assert.match(script, /crtPlaceholder\.disabled = true; crtPlaceholder\.selected = true/);
  assert.match(script, /crt\.name = "crt"; crt\.required = true/);
  assert.match(script, /display_name: "Nome"/);
});


test("RTC issuer profile enrollment uses governed portal operation and no browser tenant authority", () => {
  assert.match(script, /registerFiscalProfile/);
  assert.match(script, /rtc-profile-registration/);
  assert.match(script, /configuration\.write/);
  assert.match(script, /Idempotency-Key/);
  assert.match(script, /X-CSRF-Token/);
  assert.match(script, /state_registration_exempt/);
  assert.match(script, /unit_id: selectedFiscalUnit/);
  assert.match(script, /environment: selectedFiscalEnvironment/);
  assert.doesNotMatch(script, /tenant_id:\s*.*payload/);
  assert.doesNotMatch(script, /localStorage/);
});

test("cognitive advisor is advisory-only, session-scoped and renders model text as plain text", () => {
  const start = script.indexOf("function appendCognitiveAdvisor");
  assert.ok(start > 0);
  const render = script.indexOf("function renderCognitiveAnswer(", start);
  const end = script.indexOf("function appendOpportunityRadar(", render);
  assert.ok(render > start && end > render, "advisor and renderer must have explicit boundaries");
  const advisor = script.slice(start, end);
  assert.match(advisor, /\/v1\/portal\/cognitive\/advise/);
  assert.match(advisor, /X-CSRF-Token/);
  assert.match(advisor, /Idempotency-Key/);
  assert.match(advisor, /unit_id: selectedFiscalUnit/);
  // Authority comes from the session: the browser never sends tenant, role or permissions.
  assert.doesNotMatch(advisor, /tenant_id|permissions|host_namespace/);
  // Model/provider text must never be interpreted as markup.
  assert.doesNotMatch(advisor, /innerHTML|insertAdjacentHTML|outerHTML/);
  assert.doesNotMatch(script.slice(start), /innerHTML|insertAdjacentHTML|outerHTML/);
  assert.match(advisor, /Requer aprovação humana/);
  assert.match(advisor, /IA desligada/);
  // Only the two read-only explanation views expose the panel.
  assert.match(script, /viewId === "errors" \|\| viewId === "reconciliation"\) appendCognitiveAdvisor/);
});

test("T21 economy center is session-scoped, gated and renders fiscal data as text", () => {
  const requestStart = script.indexOf("function economyRequest(");
  const centerStart = script.indexOf("function renderEconomyCenter(", requestStart);
  const recoveryStart = script.indexOf("function appendRecoveryLedger(", centerStart);
  assert.ok(requestStart > 0 && centerStart > requestStart && recoveryStart > centerStart);
  const request = script.slice(requestStart, centerStart);
  const center = script.slice(centerStart, recoveryStart);
  const economy = script.slice(requestStart);
  assert.match(request, /X-CSRF-Token/);
  assert.match(request, /body: JSON\.stringify\(body\)/);
  assert.doesNotMatch(request, /tenant_id|permissions|host_namespace/);
  assert.match(center, /economy_center_available !== true/);
  assert.match(center, /permissions\.includes\("audit\.read"\)/);
  assert.match(center, /unit_id: selectedFiscalUnit, environment: selectedFiscalEnvironment/);
  assert.match(center, /competence: economyMonth \+ "-01"/);
  // Reading permissions gates the UI; authority is never sent in the fiscal payload.
  assert.doesNotMatch(economy, /(?:tenant_id|host_namespace|permissions|role)\s*:/);
  assert.doesNotMatch(economy, /innerHTML|insertAdjacentHTML|outerHTML/);
  assert.match(economy, /section\.isConnected/);
  assert.match(economy, /library\.isConnected/);
  assert.match(economy, /request === generation/);
  assert.match(economy, /stillCurrent\(\)/);
});


test("A1 portal displays real scoped vault readback without sending certificate again", () => {
  assert.match(script, /Verificar A1 armazenado/);
  assert.match(script, /\/v1\/portal\/certificates\/a1\/status/);
  assert.match(script, /fingerprint_sha256 === result\.fingerprint_sha256/);
  assert.match(script, /Persistência após reinício e backup ainda/);
  assert.match(script, /Não reenvie o certificado antes de investigar o erro/);
});


test("A1 file validator accepts exported .pfx/.p12 instead of requiring a backslash", () => {
  const start = script.indexOf("function appendA1UploadForm(");
  const form = script.slice(start, script.indexOf("article.append(form);", start));
  // Regression: the old /\\.(pfx|p12)$/i incorrectly required a literal slash.
  assert.ok(form.includes(String.raw`!/\.(pfx|p12)$/i.test(chosen.name)`));
  assert.ok(!form.includes(String.raw`!/\\.(pfx|p12)$/i.test(chosen.name)`));
  const acceptsA1File = (name, size) =>
    size > 0 && size <= 2 * 1024 * 1024 && /\.(pfx|p12)$/i.test(name);
  assert.equal(acceptsA1File("SISTEM_A1_2026.pfx", 9554), true);
  assert.equal(acceptsA1File("certificado.P12", 1024), true);
  assert.equal(acceptsA1File("certificado.pfx.txt", 1024), false);
  assert.equal(acceptsA1File("certificado.pfx", 0), false);
  assert.equal(acceptsA1File("certificado.p12", 2 * 1024 * 1024 + 1), false);
});


test("Barueri PMB004 events are accessible through the same governed Portal", () => {
  assert.match(script, /function appendBarueriFiscalEvent\(article, operation\)/);
  assert.match(script, /function appendBarueriEventReconciliation\(article\)/);
  for (const operation of [
    "cancelBarueriNfse", "substituteBarueriNfse",
    "reconcileBarueriNfseCancellation",
  ]) {
    assert.ok(script.includes(operation));
  }
  assert.match(script, /substitution_justification_code: reason\.value/);
  assert.match(script, /human_approval: approved\.checked/);
  assert.match(script, /Idempotency-Key": attempt\.key/);
  assert.match(script, /No reenvie|Não retransmita|não reenvie/);
  assert.match(script, /reconciliation\.execute/);
  assert.match(script, /viewId === "issuances"\) appendBarueriFiscalEvent/);
  assert.match(script, /appendBarueriEventReconciliation\(article\)/);
  assert.doesNotMatch(script, /tenant_id:\s*selectedFiscalUnit/);
});


test("municipal SP5 event surfaces are discoverable in the authenticated portal", () => {
  const operations = [
    "cancelOsascoNfse", "substituteOsascoNfse",
    "cancelSantanaNfse", "substituteSantanaNfse",
    "reconcileSantanaNfseCancellation",
    "reconcileSantanaNfseSubstitution",
    "reconcileJundiaiNfseCancellation",
  ];
  for (const operation of operations) {
    assert.ok(script.includes('appendReviewedMunicipalWebAction(article, "' + operation + '")'));
    assert.ok(script.includes(operation + ": {"));
  }
  assert.match(script, /!configured\.includes\(operation\)/);
  assert.match(script, /permissions\.includes\("document\.cancel"\)/);
  assert.match(script, /permissions\.includes\("document\.issue"\)/);
  assert.match(script, /permissions\.includes\("reconciliation\.execute"\)/);
  assert.match(script, /selectedFiscalEnvironment !== "homologation"/);
  assert.match(script, /headers: \{"X-CSRF-Token": csrfToken\(\), "Idempotency-Key": key\}/);
  assert.match(script, /if \(!recovery\) attempted = true/);
  assert.match(script, /if \(recovery\) submit\.disabled = false/);
});

test("municipal SP5 form payload fields match reviewed runtime contracts", () => {
  assert.match(script, /reason: "cancellation_reason"/);
  assert.match(script, /reason: "reason_description"/);
  assert.match(script, /codes: \["1", "2", "9"\]/);
  assert.match(script, /codes: \["01", "02", "03", "04", "05", "99"\]/);
  assert.match(script, /"document_id", "ID da NFS-e original autorizada"/);
  assert.match(script, /"original_id", "ID da NFS-e original autorizada"/);
  assert.match(script, /"replacement_id", "ID da nova DPS previamente preparada"/);
  assert.match(script, /if \(!recovery\) payload\.human_approval/);
  assert.match(script, /"\/v1\/portal\/operations\/" \+ operation/);
  assert.match(script, /NÃO retransmita/);
});

test("Cajamar read-only investigation exposes evidence without claiming cancellation", () => {
  const start = script.indexOf("function appendReviewedMunicipalWebAction");
  const end = script.indexOf("function appendCajamarCancellation", start);
  const form = script.slice(start, end);
  assert.match(form, /operation === "inspectCajamarNfseCancellation"/);
  assert.ok(form.includes("Nota localizada; isso não comprova cancelamento."));
  assert.ok(form.includes("Código municipal: "));
  assert.ok(form.includes("Referência da evidência arquivada: "));
  assert.match(form, /reply\.official_fiscal_confirmation === true/);
  assert.doesNotMatch(form, /innerHTML|insertAdjacentHTML/);
});

test("portal never prints raw JSON objects and uses PT-BR choices for fixed technical values", () => {
  assert.match(script, /if \(typeof record\.display_name === "string" && record\.display_name\) return record\.display_name;/);
  assert.match(script, /choice:certificate=Certificado digital A1\|csc=CSC da NFC-e\|credentials=Credenciais do provedor/);
  assert.doesNotMatch(script, /Tipo: certificate, csc ou credentials/);
  assert.doesNotMatch(script, /"issued_at", "Data e hora da venda com fuso", new Date\(\)\.toISOString\(\)/);
  assert.match(script, /localIsoWithOffset\(new Date\(\)\)/);
});


test("RTC-02 federal regime is explicitly selected and submitted through the scoped API", () => {
  const start = script.indexOf("function appendFederalRegimeDeclaration");
  const end = script.indexOf("async function renderSurface", start);
  assert.ok(start > 0 && end > start);
  const form = script.slice(start, end);
  assert.match(form, /regime\.required = true/);
  assert.match(form, /placeholder\.value = ""; placeholder\.textContent = "Selecione o regime federal"/);
  assert.match(form, /"lucro_presumido", "Lucro Presumido"/);
  assert.match(form, /"lucro_real", "Lucro Real"/);
  assert.match(form, /"simples_nacional", "Simples Nacional"/);
  assert.match(form, /\/v1\/portal\/operations\/declareFederalRegime/);
  assert.match(form, /"Idempotency-Key": attempt\.key/);
  assert.match(form, /"X-CSRF-Token": csrfToken\(\)/);
  assert.doesNotMatch(form, /tenant_id|host_namespace|issuer_cnpj:/);
  assert.match(script, /configured && bootstrapState\?\.permissions\.includes\("configuration.write"\)/);
});


test("#654 P3 closure keeps localization presentation-only and identifiers verbatim", () => {
  assert.doesNotMatch(script, /autoridade específica do backend/);
  assert.match(script, /mutable: "Alteração permitida", activation: "Forma de ativação"/);
  assert.match(script, /password_recovery: "Recuperação de senha"/);
  assert.match(script, /fiscal_registry_units: "Nenhuma unidade com cadastro fiscal"/);
  // Only quantity fields receive PT-BR grouping; ids, versions, codes and amounts never do.
  const counts = script.match(/const countFields = new Set\(\[([^\]]*)\]\)/);
  assert.ok(counts);
  assert.deepEqual(counts[1].split(",").map(item => item.trim().replaceAll('"', "")),
    ["used", "limit", "remaining", "unit_count", "attempt_count"]);
  assert.doesNotMatch(script, /function friendlyValue/);
  // P3-05: federal regime start is a civil date, formatted without browser time-zone shift.
  assert.doesNotMatch(script, /federal_regime_effective_from \|\| ""\)\.slice\(0, 10\)/);
  assert.match(script, /civilDateLabel\(issuer\.federal_regime_effective_from\)/);
});
