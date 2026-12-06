import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";

// Production audit G-01..04, synthetic browser fixtures only. No real credentials or writes.
const views = [
  ["overview","Visão geral"], ["documents","Documentos"], ["issuances","Emissões"],
  ["inutilizations","Inutilização"], ["errors","Erros"], ["reconciliation","Conciliação"],
  ["tax-reform","Reforma Tributária"], ["onboarding","Configuração inicial"],
  ["companies","Empresas"], ["units","Unidades"], ["environments","Ambientes"],
  ["capabilities","Capacidades"], ["certificates","Certificados"], ["providers","Provedores"],
  ["users","Usuários"], ["webhooks","Webhooks"], ["integrations","Integrações"],
  ["usage","Uso"], ["billing","Cobrança"], ["plans","Planos"], ["audit","Auditoria"],
  ["support","Suporte"], ["settings","Configurações"],
];
const tenant = "tenant-" + "ab0123456789cdfe".repeat(2);
const units = [
  {unit_id:"other",display_name:"Extrema (nome sintético não é autoridade)",environments:["homologation","production"]},
  {unit_id:"extrema",display_name:"Unidade B",environments:["homologation","production"]},
  {unit_id:"missing",display_name:"Sem perfil",environments:["homologation"]},
  {unit_id:"invalid",display_name:"Projeção divergente",environments:["homologation"]},
  {unit_id:"unavailable",display_name:"Consulta indisponível",environments:["homologation"]},
];
const projection = {
  organization_onboarded:true, legal_name:"Organização sintética", unit_count:units.length,
  authorized_units:units, enabled_environments:["homologation","production"],
  production_state:"HUMAN_APPROVAL_REQUIRED", onboarding_stage:"basic_setup_complete",
  basic_onboarding_complete:true, capability_readiness_configured:true,
  configured_fiscal_operations:["issueFiscalDocument","queryCapabilities"],
  customer_configuration_operations:["configureProviders","configureSettings"],
  available_surfaces:views.map(([id])=>id), fiscal_registry_units:[], unit_scope:"all",
};
const timestamp="2026-11-11T22:19:24.950440+00:00";
const billing={subscription_id:"synthetic-subscription-id",plan_id:"starter",status:"trial",
  entitlement_ids:["archive.reference","documents.issue","documents.query","webhooks.delivery",
    "reconciliation","usage.documents","support.premium","future.entitlement"],
  period_start:timestamp, period_end:"2026-11-25T22:19:24+00:00",source:"canonical_subscription"};
const user={account_id:"synthetic-account-id",email:"owner@example.test",role:"owner",
  unit_ids:["other"],enabled:true,platform_admin:false,version:0,mutable:false,activation:"password_recovery"};
const audit={event_id:"synthetic-event",occurred_at:timestamp,action:"organization.onboarded",
  target_type:"organization",target_id:"synthetic-org",correlation_id:"synthetic-correlation",unit_id:"other"};
const rowsByView={onboarding:[projection],billing:[billing],users:[user],audit:[audit],
  usage:[{metric_id:"000750000",used:540000,limit:750000,remaining:210000}],
  environments:[{unit_id:"other",environment:"homologation",enabled:true}]};
const fullPermissions=["portal.read","configuration.write","document.issue","integration.manage","billing.read","audit.read"];
test.use({timezoneId:"America/Sao_Paulo"});

async function fixture(page,{permissions=["portal.read"], profileHook=null}={}) {
  await page.route("**/v1/**",async route=>{
    const request=route.request(), url=new URL(request.url());
    expect(request.method()).toBe("GET");
    if(url.pathname==="/v1/portal/bootstrap") return route.fulfill({json:{
      tenant_id:tenant,unit_ids:units.map(u=>u.unit_id),role:"owner",permissions,
      supported_documents:["nfe","nfce","nfse"],projection,
    }});
    const view=url.pathname.split("/").pop();
    if(url.pathname.startsWith("/v1/portal/surfaces/")){
      if(view==="tax-reform"){
        const unit=url.searchParams.get("unit_id"), environment=url.searchParams.get("environment");
        if(profileHook) await profileHook(unit,environment);
        if(unit==="unavailable") return route.fulfill({status:503,json:{detail:{code:"PORTAL_RUNTIME_NOT_READY"}}});
        const profile=unit==="missing"?{unit_id:unit,environment,record_type:"rtc_issuer",status:"fiscal_profile_not_configured"}:
          {unit_id:unit==="invalid"?"extrema":unit,environment,record_type:"rtc_issuer",status:"profile_effective",
            state_code:unit==="other"?"SP":"MG",municipality_ibge_code:unit==="other"?"3550308":"3125101"};
        return route.fulfill({json:{surface:view,rows:[profile]}});
      }
      return route.fulfill({json:{surface:view,rows:rowsByView[view]||[]}});
    }
    return route.fulfill({json:{rows:[]}});
  });
  await page.goto("/");
  await expect(page.locator("#authority-context")).toContainText(tenant);
}
async function openView(page,id,label){
  await page.locator('.nav-button[data-view="'+id+'"]').click();
  await expect(page.locator("#view-title")).toHaveText(label);
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy","false");
  await expect(page.locator("#critical-state")).toContainText("Aguardando aprovação humana");
}
async function headerGeometry(page,width,height){
  expect(await page.evaluate(()=>[innerWidth,innerHeight])).toEqual([width,height]);
  await page.evaluate(()=>window.scrollTo(0,0));
  const metrics=await page.evaluate(()=>{
    const chip=document.querySelector("#authority-context"),title=document.querySelector("#view-title");
    const range=document.createRange();range.selectNodeContents(chip);
    const lines=[...range.getClientRects()].filter(r=>r.width>0&&r.height>0);
    const cs=getComputedStyle(chip), box=chip.getBoundingClientRect();
    const limit=2*parseFloat(cs.lineHeight)+parseFloat(cs.paddingTop)+parseFloat(cs.paddingBottom)
      +parseFloat(cs.borderTopWidth)+parseFloat(cs.borderBottomWidth);
    const byLine=new Map();
    const walker=document.createTreeWalker(chip,NodeFilter.SHOW_TEXT);
    let node;
    while((node=walker.nextNode())){
      for(let i=0;i<node.textContent.length;i++){
        if(!node.textContent[i].trim())continue;
        const r=document.createRange();r.setStart(node,i);r.setEnd(node,i+1);
        const rect=r.getBoundingClientRect(), y=Math.round(rect.top);
        byLine.set(y,(byLine.get(y)||0)+1);
      }
    }
    const bounds=Array.from(document.querySelectorAll(".top-actions > *")).map(el=>{
      const r=el.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom};
    });
    let overlaps=0;
    for(let i=0;i<bounds.length;i++)for(let j=i+1;j<bounds.length;j++){
      const a=bounds[i],b=bounds[j];
      if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)overlaps++;
    }
    const h=title.getBoundingClientRect();
    return {lines:lines.length, minChars:Math.min(...byLine.values()),chipHeight:box.height,
      limit,titleTop:h.top,titleBottom:h.bottom,overlaps,bounds,
      chipOverflow:chip.scrollWidth-chip.clientWidth,overflow:document.documentElement.scrollWidth-innerWidth};
  });
  // Put the concrete regression first: the previous release is red here at 768px.
  expect(metrics.lines,"G-01 header text must occupy at most two lines").toBeLessThanOrEqual(2);
  expect(metrics.minChars,"G-01 no character-by-character header wrapping").toBeGreaterThan(3);
  expect(metrics.chipHeight).toBeLessThanOrEqual(metrics.limit+2);
  expect(metrics.titleTop).toBeGreaterThanOrEqual(0);
  expect(metrics.titleBottom).toBeLessThanOrEqual(height/3);
  expect(metrics.chipOverflow).toBeLessThanOrEqual(1);
  expect(metrics.overflow).toBeLessThanOrEqual(1);
  expect(metrics.overlaps).toBe(0);
  for(const b of metrics.bounds){
    expect(b.left).toBeGreaterThanOrEqual(-1);
    expect(b.right).toBeLessThanOrEqual(width+1);
    expect(b.top).toBeGreaterThanOrEqual(0);
    expect(b.bottom).toBeLessThanOrEqual(height+1);
  }
  await expect(page.locator("#authority-context")).toHaveText(tenant+" · Proprietário");
  for(const id of ["theme-toggle","security-action","logout-action"]) {
    await expect(page.locator("#"+id)).toBeVisible();
    await expect(page.locator("#"+id)).toBeEnabled();
  }
}
const required=[[1920,1080],[1366,768],[768,1024],[390,844]];
const intermediate=[760,761,900,980,1024,1180,1250].map(w=>[w,900]);
const evidenceDir=".artifacts/p02-t07";
for(const [width,height] of [...required,...intermediate]){
  test("G-01 shared header all 23 routes at "+width+"x"+height,async({page})=>{
    test.setTimeout(150000);
    await page.setViewportSize({width,height});
    await fixture(page);
    await mkdir(evidenceDir,{recursive:true});
    for(const [id,label] of views){
      await openView(page,id,label);
      await headerGeometry(page,width,height);
      if(required.some(([w,h])=>w===width&&h===height)||id==="onboarding"){
        await page.screenshot({path:evidenceDir+"/web-residual-"+width+"x"+height+"-"+id+".png"});
      }
    }
    // Existing control still changes the theme and must not collapse the header.
    const original=await page.locator("html").getAttribute("data-theme");
    await page.locator("#theme-toggle").click();
    await expect(page.locator("html")).not.toHaveAttribute("data-theme",original);
    await headerGeometry(page,width,height);
    await page.screenshot({path:evidenceDir+"/web-residual-"+width+"x"+height+"-theme.png"});
  });
}

test("G-02/G-03 localized customer presentation, original identity and fiscal log preserved",async({page})=>{
  await page.setViewportSize({width:1366,height:768});
  await fixture(page,{permissions:fullPermissions});
  await expect(page.locator("#authority-context")).toHaveText(tenant+" · Proprietário");
  await openView(page,"billing","Cobrança");
  const card=page.locator("#workspace .grid-list .row").first();
  await expect(card.locator("strong")).toHaveText("Starter");
  await expect(card.locator(".badge")).toHaveText("Período de teste");
  await expect(card.locator("strong")).not.toContainText(billing.subscription_id);
  await card.locator("summary").click();
  await expect(card).toContainText(billing.subscription_id);
  await expect(card).toContainText("Consultar referências arquivadas");
  await expect(card).toContainText("Emitir documentos fiscais");
  await expect(card).toContainText("Consultar documentos fiscais");
  await expect(card).toContainText("Direito de acesso não catalogado (future.entitlement)");
  await expect(card).not.toContainText("archive.reference");
  await expect(card).not.toContainText("documents.issue");
  await expect(card).toContainText("11/11/2026");
  await expect(card).toContainText("19:19:24");
  await expect(card).not.toContainText(timestamp);
  await openView(page,"audit","Auditoria");
  await page.locator("#workspace .row summary").first().click();
  await expect(page.locator("#workspace")).toContainText("organization.onboarded");
  await expect(page.locator("#workspace")).toContainText("11/11/2026");
  await expect(page.locator("#workspace")).toContainText("19:19:24");
  await expect(page.locator("#workspace")).not.toContainText(timestamp);
  await openView(page,"users","Usuários");
  const userCard=page.locator("#workspace .grid-list .row").first();
  await expect(userCard.locator("strong")).toHaveText(user.email);
  await userCard.locator("summary").click();
  for(const label of ["Identificador da conta","E-mail","Papel","Unidades","Habilitado","Administrador da plataforma"]){
    await expect(userCard.locator("dt").filter({hasText:new RegExp("^"+label+"$")})).toHaveCount(1);
  }
  await expect(userCard).toContainText(user.account_id);
  await expect(userCard).toContainText("Proprietário");
  await openView(page,"environments","Ambientes");
  await page.locator("#workspace .row summary").first().click();
  await expect(page.locator("#workspace dt").filter({hasText:/^Habilitado$/})).toBeVisible();
  for(const [id,label] of [["documents","Documentos"],["issuances","Emissões"],["inutilizations","Inutilização"],["errors","Erros"],["reconciliation","Conciliação"],["tax-reform","Reforma Tributária"],["capabilities","Capacidades"],["support","Suporte"]]){
    await openView(page,id,label);
    await expect(page.locator("#workspace")).not.toContainText("Readiness declarado");
    await expect(page.locator("#workspace")).toContainText("Prontidão declarada não autoriza operação");
  }
  await openView(page,"providers","Provedores");
  await expect(page.locator("#customer-configuration-form")).toContainText("Provedor");
  await expect(page.locator("#customer-configuration-form")).not.toContainText("Provider");
  await expect(page.locator("#customer-configuration-form")).not.toContainText("gates fiscais");
  await openView(page,"settings","Configurações");
  await expect(page.locator("#customer-configuration-form")).toContainText("Tempo limite de conexão");
  await expect(page.locator("#customer-configuration-form")).toContainText("Variação aleatória da espera");
  await expect(page.locator("#customer-configuration-form")).not.toContainText(/Provider|Timeout|Jitter/);
});

test("G-04 uses existing scoped profile, fail closed on missing, mismatched or unavailable projection",async({page})=>{
  await fixture(page,{permissions:fullPermissions});
  await openView(page,"issuances","Emissões");
  const form=page.locator("#extrema-nfse-preparation");
  const unit=page.locator("#fiscal-unit-filter");
  await expect(form).toHaveCount(0);
  await expect(page.locator("#native-nfse-preparation")).toBeVisible();
  await unit.selectOption("extrema");
  await expect(form).toBeVisible();
  await expect(page.locator("#critical-state")).toContainText("Aguardando aprovação humana");
  await page.locator("#fiscal-environment-filter").selectOption("production");
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy","false");
  await expect(form).toHaveCount(0);
  await page.locator("#fiscal-environment-filter").selectOption("homologation");
  await expect(form).toBeVisible();
  for(const id of ["missing","invalid","unavailable","other"]){
    await unit.selectOption(id);
    await expect(page.locator("#workspace")).toHaveAttribute("aria-busy","false");
    await expect(form).toHaveCount(0);
    await expect(page.locator("#native-nfse-preparation")).toBeVisible();
  }
});

test("G-04 stale Extrema response cannot enable another authorized unit",async({page})=>{
  let release=()=>{}, signal=()=>{};
  const held=new Promise(resolve=>{release=resolve;});
  const requested=new Promise(resolve=>{signal=resolve;});
  await fixture(page,{permissions:fullPermissions,profileHook:async(unit)=>{
    if(unit==="extrema"){signal();await held;}
  }});
  await openView(page,"issuances","Emissões");
  await page.locator("#fiscal-unit-filter").selectOption("extrema");
  await requested;
  await page.locator("#fiscal-unit-filter").selectOption("other");
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy","false");
  const response=page.waitForResponse(r=>r.url().includes("/tax-reform?")&&r.url().includes("unit_id=extrema"));
  release();
  await response;
  await expect(page.locator("#fiscal-unit-filter")).toHaveValue("other");
  await expect(page.locator("#extrema-nfse-preparation")).toHaveCount(0);
});

test("G-04 no preparation or profile request without required permission",async({page})=>{
  let profileReads=0;
  await fixture(page,{permissions:["portal.read","document.issue"],profileHook:async()=>{profileReads++;}});
  await openView(page,"issuances","Emissões");
  await page.locator("#fiscal-unit-filter").selectOption("extrema");
  await expect(page.locator("#workspace")).toHaveAttribute("aria-busy","false");
  await expect(page.locator("#extrema-nfse-preparation")).toHaveCount(0);
  expect(profileReads).toBe(0);
});

test("four residual presentation defects preserve canonical identifiers", async ({page}) => {
  await fixture(page, {permissions:fullPermissions});
  const workspace = page.locator("#workspace");
  const unitsRow = workspace.locator(".projection-row").filter({hasText:"Unidades com cadastro fiscal"});
  await expect(unitsRow.locator("span")).toHaveText("Nenhuma");

  await openView(page, "users", "Usuários");
  await workspace.locator("summary").first().click();
  await expect(workspace.locator("dt").filter({hasText:/^Editável$/})).toBeVisible();
  await expect(workspace.locator("dt").filter({hasText:/^Ativação$/}).locator("+ dd")).toHaveText("Recuperação de senha");

  await openView(page, "inutilizations", "Inutilização");
  await expect(workspace).toContainText("Produção exige autoridade específica do servidor.");

  await openView(page, "usage", "Uso");
  await workspace.locator("summary").first().click();
  for (const [label, value] of [["Indicador de uso","000750000"], ["Utilizado","540.000"],
    ["Limite","750.000"], ["Saldo","210.000"]]) {
    await expect(workspace.getByText(label,{exact:true}).locator("+ dd")).toHaveText(value);
  }
});
