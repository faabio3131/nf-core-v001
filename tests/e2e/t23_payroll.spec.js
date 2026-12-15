import {test,expect} from "@playwright/test";

for (const width of [390,1280]) test("Cadastros de folha por unidade "+width,async({page})=>{
  await page.setViewportSize({width,height:860});
  await page.route("**/v1/portal/bootstrap",route=>route.fulfill({json:{
    tenant_id:"tenant",role:"owner",unit_ids:["unit","branch"],
    permissions:["portal.read","payroll.manage","configuration.write"],
    projection:{available_surfaces:["units"],authorized_units:["unit","branch"].map(unit_id=>({
      unit_id,display_name:unit_id,environments:["homologation"]
    }))}
  }}));
  await page.route("**/v1/portal/surfaces/units*",route=>route.fulfill({json:{rows:[]}}));
  const records=[];
  await page.route("**/v1/portal/payroll?unit_id=unit",route=>{
    if(route.request().method()==="POST"){
      const body=route.request().postDataJSON();
      expect(body).not.toHaveProperty("tenant_id");
      if(body.record) records.push({record:body.record,revision:1});
      else records.splice(records.findIndex(x=>x.record.code===body.code),1);
      return route.fulfill({json:{revision:body.revision+1}});
    }
    return route.fulfill({json:{records,natures:[{code:"1000",name:"Base",start:"2014-01-01"}]}});
  });
  await page.goto("/");
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  await click("Unidades");
  await click("Consultar folha");
  const panel=page.locator(".dp-panel");
  for(const [category,code] of [["Trabalhador","A"],["Vínculo","B"],["Rubrica","C"]]){
    await click("Cadastrar · "+category);
    await panel.getByLabel("Código interno").fill(code);
    await panel.getByLabel("Nome",{exact:true}).fill("Exemplo "+code);
    if(code!=="A")await panel.getByLabel("Início").fill("2026-01-01");
    if(code==="B"){
      await panel.getByLabel("Trabalhador vinculado").selectOption("A");
      await panel.getByLabel("Tipo do vínculo").selectOption("clt");
      await panel.getByLabel("Horista").check();
    }
    if(code==="C")await panel.getByLabel("Natureza eSocial").selectOption("1000");
    await click("Salvar cadastro");
    await expect(panel.getByRole("heading",{name:code+" · Exemplo "+code})).toBeVisible();
  }
  expect(records[1].record.bases).toEqual(["hourly"]);
  await click("Editar C");
  page.once("dialog",dialog=>dialog.accept());
  await click("Arquivar");
  await expect(panel.getByText("C · Exemplo C")).toHaveCount(0);
  expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
  await panel.getByLabel("Unidade da folha").selectOption("branch");
  await expect(panel.getByText("A · Exemplo A")).toHaveCount(0);
});

test("Folha pela sessão HTTPS e PostgreSQL",async({page})=>{
  test.skip(!process.env.NFCORE_TEST_POSTGRES_DSN,"Requer PostgreSQL descartável");
  await page.goto("https://127.0.0.1:4174");
  await page.locator("#login-email").fill("owner@example.com");
  await page.locator("#login-password").fill("synthetic-p02-http-password-2026");
  await page.locator("#login-form button[type=submit]").click();
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  await click("Unidades");
  await click("Consultar folha");
  const panel=page.locator(".dp-panel");
  await click("Cadastrar · Trabalhador");
  await panel.getByLabel("Código interno").fill("P23");
  await panel.getByLabel("Nome",{exact:true}).fill("Teste sintético");
  await click("Salvar cadastro");
  await click("Editar P23");
  await panel.getByLabel("Nome",{exact:true}).fill("Revisão interna");
  await click("Salvar cadastro");
  await expect(panel.getByText("P23 · Revisão interna")).toBeVisible();
  await panel.getByLabel("Unidade da folha").selectOption("unit-b");
  await click("Consultar folha");
  await expect(panel.getByRole("status")).toHaveText("0 cadastros ativos.");
  await panel.getByLabel("Unidade da folha").selectOption("unit-a");
  await click("Consultar folha");
  await click("Editar P23");
  page.once("dialog",dialog=>dialog.accept());
  await click("Arquivar");
  await expect(panel.getByRole("status")).toContainText("0 cadastros ativos.");
});
