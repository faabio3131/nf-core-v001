import {test,expect} from "@playwright/test";

for (const width of [390,1280]) test("eSocial por unidade "+width,async({page})=>{
  await page.setViewportSize({width,height:860});
  await page.route("**/v1/portal/bootstrap",route=>route.fulfill({json:{
    tenant_id:"tenant",role:"owner",unit_ids:["unit","branch"],
    permissions:["portal.read","payroll.manage","configuration.write"],
    projection:{available_surfaces:["units"],authorized_units:["unit","branch"].map(unit_id=>({
      unit_id,display_name:unit_id,environments:["homologation"]
    }))}
  }}));
  await page.route("**/v1/portal/surfaces/units*",route=>route.fulfill({json:{rows:[]}}));
  await page.route("**/v1/portal/payroll?unit_id=unit",route=>route.fulfill({json:{records:[],natures:[]}}));
  await page.route("**/v1/portal/payroll/esocial?unit_id=unit",route=>route.fulfill({json:{
    official_schemas:"available",certificate:"available",profile_sha256:"a".repeat(64),
    months:[{competence:"2026-01-01",revision:1,payroll_digest:"b".repeat(64)}],
    leave_sources:[],personnel_sources:[],rubrics:[{code:"VT",revision:2,name:"Transporte"}],simulation_available:true,
    history:[{event:"S-1000",revision:1,status:"simulated",receipt:"simulated-esocial:test",recorded_at:"2026-01-01"}]
  }}));
  let submitted;
  await page.route("**/v1/portal/payroll/esocial/reviewed-preview?unit_id=unit",route=>{
    submitted=route.request().postDataJSON();
    return route.fulfill({status:409,json:{detail:{code:"STALE_PAYROLL_REFERENCE"}}});
  });
  await page.goto("/");
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  await click("Unidades");
  await click("Consultar folha");
  await click("Consultar prontidão eSocial");
  const panel=page.locator(".dp-panel");
  await panel.getByText(/Histórico da fila simulada/).click();
  await expect(panel.getByText(/Recibo simulado/)).toBeVisible();
  const form=panel.locator('[data-esocial="events"]');
  const select=form.getByLabel("Evento eSocial a revisar");
  for(const event of ["S-1000","S-1020","S-2200","S-2206","S-2230","S-2299","S-1200","S-1210","S-1299"]){
    await select.selectOption(event);
    await expect(form.locator("legend")).toContainText(event);
    if(["S-1200","S-1210"].includes(event)){
      const discount=form.getByLabel("Vale-transporte · desconto mensal");
      await discount.selectOption("VT");
      await expect(discount).toHaveValue("VT");
      await expect(form.getByLabel("Faltas · desconto mensal")).toHaveValue("");
    }
    expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
  }
  await form.getByLabel("Competência fechada").selectOption("0");
  await form.getByLabel("Confirmo ausência").check();
  await form.getByLabel("Referência da revisão").fill("audit-1");
  await form.getByLabel("Revisei os dados").check();
  await form.getByRole("button",{name:"Baixar prévia XML assinada"}).click();
  await expect(panel.getByText(/Revise a fonte/)).toBeVisible();
  expect(submitted).toEqual({event:"S-1299",competence:"2026-01-01",payroll_digest:"b".repeat(64),
    profile_sha256:"a".repeat(64),no_other_periodic_events:true,approved:true,review:"audit-1"});
  await panel.getByLabel("Unidade da folha").selectOption("branch");
  await expect(form).toHaveCount(0);
});

if(process.env.NFCORE_ESOCIAL_SCHEMA_ARCHIVE && process.env.NFCORE_TEST_POSTGRES_DSN)
  test("S-1000 · HTTPS, A1, XSD, PostgreSQL e recibo simulado",async({page})=>{
    await page.goto("https://127.0.0.1:4174");
    await page.locator("#login-email").fill("owner@example.com");
    await page.locator("#login-password").fill("synthetic-p02-http-password-2026");
    await page.locator("#login-form button[type=submit]").click();
    const click=name=>page.getByRole("button",{name,exact:true}).click();
    await click("Unidades");
    await click("Consultar folha");
    await click("Consultar prontidão eSocial");
    const form=page.locator('[data-esocial="events"]');
    await form.getByLabel("Evento eSocial a revisar").selectOption("S-1000");
    for (const [key,value] of Object.entries({valid_from:"2026-02",classification:"99",construction:"0",
      payroll_relief:"0",small_business:"N",review:"review-1"}))
      await form.locator('[name="'+key+'"]').fill(value);
    await form.getByLabel("Empresa privada não cooperativa").check();
    await form.getByLabel("Revisei os dados").check();
    const download=page.waitForEvent("download");
    await form.getByRole("button",{name:"Baixar prévia XML assinada"}).click();
    expect((await download).suggestedFilename()).toBe("S-1000-sandbox-preview.xml");
    await form.getByRole("button",{name:/Arquivar e simular/}).click();
    await expect(page.getByText(/Recibo simulado · simulated-esocial:/)).toBeVisible();
    await click("Consultar prontidão eSocial");
    await page.getByText(/Histórico da fila simulada · 2/).click();
    await expect(page.getByText(/S-1000 · revisão 1 · .*Recibo simulado/)).toBeVisible();
  });
