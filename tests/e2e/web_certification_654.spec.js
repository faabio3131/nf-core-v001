import { expect, test } from "@playwright/test";

// Synthetic read-only reproduction of production Web findings, not production certification.
const surfaces = ["overview", "onboarding", "capabilities", "providers", "webhooks", "integrations", "billing", "plans", "usage", "support", "settings"];
const projection = {
  organization_onboarded: true, legal_name: "Organização sintética para regressão visual",
  authorized_units: [{unit_id:"synthetic-unit", display_name:"Matriz sintética", environments:["homologation"]}],
  production_state: "HUMAN_APPROVAL_REQUIRED", onboarding_stage: "basic_setup_complete",
  basic_onboarding_complete: true, capability_readiness_configured:true, unit_scope:"all",
  configured_fiscal_operations:["issueFiscalDocument","queryCapabilities","cancelNationalNfse","reviewCajamarSubstitution","reconcileNationalNfseCancellation"],
  customer_configuration_operations:["configureProviders","configureWebhooks","configureIntegrations","configureSettings"],
  accounting_dossier_available:false, fiscal_registry_units:[], available_surfaces:surfaces,
};
const plans = ["business","enterprise","pro","starter"].flatMap((plan_id, index) =>
  ["monthly","annual"].map((cadence, cadenceIndex) => ({
    plan_id, display_name:({business:"Business (Scale)",enterprise:"Enterprise (Hub)",pro:"Pro (Growth)",starter:"Starter"})[plan_id], edition_id:"nfcore-total-feature-parity", price_id:plan_id+"-"+cadence,
    cadence, currency:"BRL", base_amount:String(cadence==="annual" ? 1200+index+cadenceIndex : 100+index)+".00",
    per_document_amount:"0.20", setup_amount:"0.00", current:plan_id==="starter",
    catalog_version:1, source:"published_pricing_catalog",
  })));
const scoped = {unit_id:"synthetic-unit", environment:"homologation"};
const rows = {
  onboarding:[projection],
  capabilities:[
    {...scoped, document_kind:"nfe", status:"blocked", code:"CAPABILITY_OR_PROFILE_NOT_CONFIGURED"},
    {...scoped, document_kind:"nfce", status:"not_declared", code:"CAPABILITY_NOT_DECLARED", readiness:"CONTRACT_ONLY", actions:[]},
    {...scoped, document_kind:"nfse", status:"declared", readiness:"CONTRACT_ONLY", actions:["query"]},
  ],
  plans,
  usage:[{metric_id:"cognitive.input_tokens",used:1,limit:100,remaining:99,status:"within_quota"}],
  billing:[{subscription_id:"synthetic-commercial-subscription-"+"a".repeat(30),plan_id:"starter",status:"active",entitlement_ids:["documents.query"]}],
  support:[{...scoped,record_type:"support_configuration",status:"operational_evidence_required",fiscal_executor:"configured_internal",capability_authority:"configured_internal",support_delivery:"not_configured",production:"not_authorized_by_portal"}],
  providers:[{...scoped,record_type:"providers",binding_id:"synthetic-binding",status:"configured"}],
  webhooks:[{...scoped,record_type:"webhooks",destination_id:"synthetic-destination",status:"pending"}],
  integrations:[], settings:[],
};

async function prepare(page, {unavailable=true, planRows=plans}={}) {
  await page.route("**/v1/portal/bootstrap", route => route.fulfill({json:{
    tenant_id:"synthetic-tenant-"+"a".repeat(32),unit_ids:["synthetic-unit"],role:"owner",
    permissions:["portal.read","configuration.write","integration.manage","billing.read"],projection,
  }}));
  await page.route("**/v1/portal/surfaces/**", route => {
    expect(route.request().method()).toBe("GET");
    const view = new URL(route.request().url()).pathname.split("/").pop();
    return route.fulfill({json:{rows:view==="plans"?planRows:rows[view]||[]}});
  });
  await page.route("**/v1/portal/integrations/bling/bindings/available*", route =>
    route.fulfill({json:{rows:[]}}));
  await page.route("**/v1/portal/integrations/bling/installations/available*", route =>
    unavailable ? route.fulfill({status:503,json:{detail:{code:"BLING_NOT_CONFIGURED"}}})
      : route.fulfill({json:{rows:[]}}));
  await page.goto("/");
  await expect(page.locator("#authority-context")).toContainText("synthetic-tenant");
}

async function openView(page, view) {
  await page.getByRole("button",{name:view,exact:true}).click();
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy","false");
  await expect(page.locator("#workspace .panel").first()).toBeVisible();
  await expect(page.locator("#critical-state")).toContainText("Aguardando aprovação humana");
}

async function geometry(page) {
  const bounds = await page.locator("#workspace .row").evaluateAll(nodes =>
    nodes.filter(node=>node.getClientRects().length).map(node=>{
      const box=node.getBoundingClientRect(), label=node.querySelector(":scope > strong");
      return {left:box.left,right:box.right,viewport:innerWidth,
        overflow:node.scrollWidth-node.clientWidth,
        labelWidth:label ? label.getBoundingClientRect().width : null};
    }));
  for (const box of bounds) {
    expect(box.left).toBeGreaterThanOrEqual(-1);
    expect(box.right).toBeLessThanOrEqual(box.viewport+1);
    expect(box.overflow).toBeLessThanOrEqual(1);
    if(box.labelWidth!==null) expect(box.labelWidth).toBeGreaterThan(65);
  }
  expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(1);
}

for (const [width,height] of [[1920,1080],[1366,768],[768,1024],[390,844]]) {
  test(`DEF-01..07 Web regression at effective viewport ${width}x${height}`, async ({page}, testInfo) => {
    await page.setViewportSize({width,height});
    await prepare(page);
    expect(await page.evaluate(()=>[innerWidth,innerHeight])).toEqual([width,height]);
    const workspace = page.locator("#workspace");
    await expect(workspace).toContainText("Configuração básica concluída");
    await expect(workspace).toContainText("Consultar capacidades");
    await expect(workspace).not.toContainText("basic_setup_complete");
    await expect(workspace).not.toContainText("queryCapabilities");
    await expect(workspace).not.toContainText("accounting dossier available");
    await geometry(page);
    await page.screenshot({path:testInfo.outputPath("overview.png"),fullPage:true});
    await openView(page,"Configuração inicial");
    await expect(workspace.locator(".projection-row > strong").filter({hasText:"Organização cadastrada"})).toBeVisible();
    await expect(workspace.locator(".row > strong").filter({hasText:/^Sim$/})).toHaveCount(0);
    await geometry(page);
    await page.screenshot({path:testInfo.outputPath("onboarding.png"),fullPage:true});
    await openView(page,"Capacidades");
    await expect(workspace.locator(".badge").filter({hasText:"Não declarada"})).toBeVisible();
    await expect(workspace).toContainText("Capacidade ou perfil fiscal não configurado");
    await expect(workspace).toContainText("Homologação");
    await expect(workspace).not.toContainText("CAPABILITY_OR_PROFILE_NOT_CONFIGURED");
    await expect(workspace).not.toContainText("homologation");
    await expect(workspace).not.toContainText("Pronto para homologação");
    await workspace.locator(".row summary").first().click();
    await geometry(page);
    await page.screenshot({path:testInfo.outputPath("capabilities.png"),fullPage:true});
    await openView(page,"Provedores");
    await expect(workspace.locator("#customer-configuration-form")).toContainText("O vínculo do provedor");
    await expect(workspace.locator("#customer-configuration-form")).not.toContainText("Webhook alterado");
    await openView(page,"Webhooks");
    await expect(workspace.locator("#customer-configuration-form")).toContainText("Webhook alterado aguarda nova aprovação");
    await geometry(page);
    await page.screenshot({path:testInfo.outputPath("webhooks.png"),fullPage:true});
    await openView(page,"Integrações");
    await expect(workspace.getByText(/Painel de várias empresas indisponível/)).toBeVisible();
    for (const selector of [".bling-operations-queue",".bling-operations-jobs",".bling-provider-recovery"]) {
      await expect(workspace.locator(selector)).toBeHidden();
    }
    await geometry(page);
    await page.screenshot({path:testInfo.outputPath("integrations.png"),fullPage:true});
    await openView(page,"Cobrança");
    await geometry(page);
    await page.screenshot({path:testInfo.outputPath("billing.png"),fullPage:true});
    await openView(page,"Planos");
    await expect(workspace.locator(".plan-card")).toHaveCount(8);
    for (const id of ["business","enterprise","pro","starter"]) {
      const cards = workspace.locator(`.plan-card[data-plan-id="${id}"]`);
      await expect(cards).toHaveCount(2);
      await expect(cards.first().locator(".badge")).toHaveText("Mensal");
      await expect(cards.last().locator(".badge")).toHaveText("Anual");
    }
    for (const price of plans) {
      const card = workspace.locator(`.plan-card[data-price-id="${price.price_id}"]`);
      await expect(card).toHaveCount(1);
      await expect(card.locator("strong").first()).toHaveText(price.display_name);
      const value = "R$ " + price.base_amount.split(".")[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".") + ",00";
      await expect(card.locator(".state")).toHaveText(value);
      await card.locator("summary").click();
      for (const label of ["Plano","Nome","Edição","Identificador do preço","Moeda","Periodicidade",
        "Valor da assinatura","Valor por documento","Taxa de implantação","Plano atual","Versão do catálogo","Fonte"]) {
        await expect(card.locator("dt").filter({hasText:new RegExp("^"+label+"$")})).toHaveCount(1);
      }
      await expect(card).toContainText("Real brasileiro (R$)");
      await expect(card).toContainText("Paridade integral de funcionalidades");
      await expect(card).toContainText("Catálogo de preços publicado");
      await expect(card).toContainText("R$ 0,20");
      await expect(card).toContainText("R$ 0,00");
      await expect(card).toContainText(price.price_id);
      await expect(card).not.toContainText("published_pricing_catalog");
      await expect(card).not.toContainText("nfcore-total-feature-parity");
      await expect(card.locator("dt").filter({hasText:/^(plan id|edition id|price id|currency|cadence|base amount|per document amount|setup amount|current|catalog version|source)$/})).toHaveCount(0);
      await card.locator("summary").click();
    }
    await geometry(page);
    await page.screenshot({path:testInfo.outputPath("plans.png"),fullPage:true});
    await openView(page,"Uso");
    await expect(workspace).toContainText("Tokens de entrada da IA");
    await expect(workspace).toContainText("Dentro da cota");
    await expect(workspace).not.toContainText("cognitive.input_tokens");
    await openView(page,"Suporte");
    await expect(workspace).toContainText("Homologação");
    await expect(workspace).toContainText("Configuração de suporte");
    await expect(workspace).not.toContainText("homologation");
    await openView(page,"Configurações");
    await geometry(page);
    await page.screenshot({path:testInfo.outputPath("settings.png"),fullPage:true});
  });
}

test("DEF-04 empty Bling state is distinct from unavailable state", async ({page}) => {
  await prepare(page,{unavailable:false});
  await openView(page,"Integrações");
  await expect(page.getByText(/Nenhuma empresa Bling cadastrada/)).toBeVisible();
  await expect(page.locator(".bling-operations-queue")).toBeHidden();
  await expect(page.locator(".bling-operations-jobs")).toBeHidden();
  await expect(page.locator(".bling-provider-recovery")).toBeHidden();
});

test("DEF-03 preserves independent monthly and annual canonical prices without a fixed card count", async ({page}) => {
  await prepare(page,{planRows:[plans[0],plans[1]]});
  await openView(page,"Planos");
  const cards = page.locator("#workspace .plan-card");
  await expect(cards).toHaveCount(2);
  await expect(cards.first().locator(".badge")).toHaveText("Mensal");
  await expect(cards.last().locator(".badge")).toHaveText("Anual");
  await expect(cards.first()).toHaveAttribute("data-price-id",plans[0].price_id);
  await expect(cards.last()).toHaveAttribute("data-price-id",plans[1].price_id);
});
