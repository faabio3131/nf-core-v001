import { expect, test } from "@playwright/test";

// #654 P3-01..P3-04 regressions. Synthetic browser fixtures only: no real tenant,
// credentials, writes or production data. Every intercepted request must be a GET.
const tenant = "tenant-" + "5a5a0123456789ab".repeat(2);
const units = [
  {unit_id:"matriz",display_name:"Unidade sintética A",environments:["homologation"]},
  {unit_id:"filial",display_name:"Unidade sintética B",environments:["homologation"]},
];
const baseProjection = {
  organization_onboarded:true, legal_name:"Organização sintética", unit_count:units.length,
  authorized_units:units, enabled_environments:["homologation"],
  production_state:"HUMAN_APPROVAL_REQUIRED", onboarding_stage:"basic_setup_complete",
  basic_onboarding_complete:true, capability_readiness_configured:true,
  configured_fiscal_operations:["queryCapabilities","inutilizeFiscalRange"],
  customer_configuration_operations:["configureSettings"],
  available_surfaces:["overview","inutilizations","users","usage","onboarding","environments"],
  fiscal_registry_units:[], unit_scope:"all",
};
// Exact backend contract of HumanAdministrationService.list_users.
const users = [
  {account_id:"synthetic-owner-account",email:"owner@example.test",role:"owner",unit_ids:null,
    enabled:true,platform_admin:false,version:1234,mutable:false,activation:"password_recovery"},
  {account_id:"synthetic-operator-account",email:"operator@example.test",role:"operator",
    unit_ids:["filial"],enabled:true,platform_admin:false,version:0,mutable:true,
    activation:"password_recovery"},
];
// Exact backend contract of CommercialPortalReader._usage_rows.
const usage = [
  {metric_id:"cognitive.input_tokens",used:750000,limit:2500000,remaining:1750000,
    status:"within_quota",period_start:"2026-11-11T22:19:24+00:00",period_end:"2026-12-11T22:19:24+00:00"},
  {metric_id:"documents",used:1234567,limit:null,remaining:null,status:"unmetered",
    period_start:"2026-11-11T22:19:24+00:00",period_end:"2026-12-11T22:19:24+00:00"},
];

async function fixture(page,{projection=baseProjection,permissions=["portal.read","configuration.write","document.issue","billing.read"]}={}) {
  const seen=[];
  await page.route("**/v1/**",async route=>{
    const request=route.request(), url=new URL(request.url());
    expect(request.method()).toBe("GET");
    seen.push(url.pathname+url.search);
    if(url.pathname==="/v1/portal/bootstrap") return route.fulfill({json:{
      tenant_id:tenant,unit_ids:null,role:"owner",permissions,supported_documents:["nfe","nfce","nfse"],projection,
    }});
    const view=url.pathname.split("/").pop();
    const rows={users,usage,onboarding:[projection],
      environments:[{unit_id:"matriz",environment:"homologation",enabled:true}]}[view]||[];
    return route.fulfill({json:{surface:view,rows}});
  });
  await page.goto("/");
  await expect(page.locator("#authority-context")).toContainText(tenant);
  return seen;
}
async function openView(page,id,label){
  await page.locator('.nav-button[data-view="'+id+'"]').click();
  await expect(page.locator("#view-title")).toHaveText(label);
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy","false");
}
/** @param {import("@playwright/test").Locator} scope @param {string} term */
function definition(scope,term){
  return scope.locator("dt").filter({hasText:new RegExp("^"+term+"$")}).locator("xpath=following-sibling::dd[1]");
}

test("P3-01 Usuários shows every backend field and value in PT-BR",async({page})=>{
  await fixture(page);
  await openView(page,"users","Usuários");
  const cards=page.locator("#workspace .grid-list .row");
  await expect(cards).toHaveCount(2);
  const owner=cards.nth(0), operator=cards.nth(1);
  await owner.locator("summary").click();
  await operator.locator("summary").click();
  await expect(definition(owner,"Alteração permitida")).toHaveText("Não");
  await expect(definition(operator,"Alteração permitida")).toHaveText("Sim");
  await expect(definition(owner,"Forma de ativação")).toHaveText("Recuperação de senha");
  await expect(definition(owner,"Unidades")).toHaveText("Todas as unidades autorizadas");
  await expect(definition(operator,"Unidades")).toHaveText("filial");
  // Technical identifiers and version counters stay verbatim (no thousands separator).
  await expect(definition(owner,"Versão")).toHaveText("1234");
  await expect(definition(owner,"Identificador da conta")).toHaveText("synthetic-owner-account");
  const workspace=page.locator("#workspace");
  for(const raw of ["mutable","activation","password_recovery","password recovery"]){
    await expect(workspace).not.toContainText(raw);
  }
});

test("P3-02 Inutilização notice has no internal engineering vocabulary",async({page})=>{
  await fixture(page);
  await openView(page,"inutilizations","Inutilização");
  const workspace=page.locator("#workspace");
  await expect(workspace).toContainText("Estado da fila não confirma inutilização fiscal.");
  await expect(workspace).toContainText("A produção exige autorização específica concedida pelo NFCore.");
  await expect(workspace).not.toContainText(/backend/i);
});

test("P3-03 Visão geral shows an explicit empty state instead of a blank value",async({page})=>{
  await fixture(page);
  await openView(page,"overview","Visão geral");
  const row=page.locator("#workspace .projection-row").filter({has:page.locator("strong",{hasText:/^Unidades com cadastro fiscal$/})});
  await expect(row).toHaveCount(1);
  await expect(row.locator(".projection-value")).toHaveText("Nenhuma unidade com cadastro fiscal");
  // No projection value in the overview may render as an empty string.
  const values=await page.locator("#workspace .projection-row > span").allTextContents();
  expect(values.every(value=>value.trim().length>0)).toBe(true);
});

test("P3-03 populated registry units and other empty lists keep their meaning",async({page})=>{
  await fixture(page,{projection:{...baseProjection,fiscal_registry_units:["matriz","filial"],enabled_environments:[]}});
  await openView(page,"overview","Visão geral");
  const registry=page.locator("#workspace .projection-row").filter({has:page.locator("strong",{hasText:/^Unidades com cadastro fiscal$/})});
  await expect(registry.locator(".projection-value")).toHaveText("matriz, filial");
  const environments=page.locator("#workspace .projection-row").filter({has:page.locator("strong",{hasText:/^Ambientes habilitados$/})});
  await expect(environments.locator(".projection-value")).toHaveText("Nenhum ambiente habilitado");
});

test("P3-04 Uso formats counts in PT-BR without altering identifiers or payloads",async({page})=>{
  const seen=await fixture(page);
  await openView(page,"usage","Uso");
  const cards=page.locator("#workspace .grid-list .row");
  await expect(cards).toHaveCount(2);
  const tokens=cards.nth(0), documents=cards.nth(1);
  await tokens.locator("summary").click();
  await documents.locator("summary").click();
  await expect(definition(tokens,"Utilizado")).toHaveText("750.000");
  await expect(definition(tokens,"Limite")).toHaveText("2.500.000");
  await expect(definition(tokens,"Saldo")).toHaveText("1.750.000");
  await expect(definition(documents,"Utilizado")).toHaveText("1.234.567");
  await expect(definition(documents,"Limite")).toHaveText("Sem limite definido");
  await expect(definition(tokens,"Indicador de uso")).toHaveText("Tokens de entrada da IA");
  await expect(page.locator("#workspace")).not.toContainText("750000");
  // Read-only: the browser only issued GETs (asserted in the route handler).
  expect(seen.some(path=>path.startsWith("/v1/portal/surfaces/usage"))).toBe(true);
});

test("O-01 Ambientes: a boolean badge always names its field",async({page})=>{
  await fixture(page);
  await openView(page,"environments","Ambientes");
  const card=page.locator("#workspace .grid-list .row").first();
  await expect(card.locator(".badge")).toHaveText("Habilitado: Sim");
  await expect(card.locator("strong")).toHaveText("matriz");
  await expect(card.locator(".state")).toHaveText("Homologação");
});
