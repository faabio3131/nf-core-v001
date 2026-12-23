import {expect, test} from "@playwright/test";

for (const width of [390, 1280]) {
  test(`Central ERP e revisão de vínculo em ${width}px`, async ({page}) => {
    await page.setViewportSize({width, height: 860});
    await page.route("**/v1/portal/bootstrap", route => route.fulfill({json: {
      tenant_id: "tenant", role:"owner", unit_ids:["unit"],
      permissions:["portal.read","integration.manage","document.issue"],
      projection:{available_surfaces:["integrations"],authorized_units:[
        {unit_id:"unit",display_name:"Empresa",environments:["homologation","production"]},
      ]},
    }}));
    await page.route("**/v1/portal/surfaces/integrations*", route => route.fulfill({json:{rows:[]}}));
    await page.route("**/v1/portal/integrations/catalog*", route => route.fulfill({json:{rows:[
      {name:"Odoo",kind:"sandbox",version:"19",capabilities:["Parceiros"],payload:"NAO_EXIBIR"},
      {name:"Fortes",kind:"file",version:"v1",capabilities:["CSV"]},
    ]}}));
    await page.route("**/v1/portal/integrations/bling/**", route => {
      const path = new URL(route.request().url()).pathname;
      if (path.endsWith("/installations/available")) return route.fulfill({json:{rows:[
        {installation_id:"a".repeat(32),company_id:"um",state:"connected",revision:5,mapping:{authorized:31,rejected:42}},
        {installation_id:"b".repeat(32),company_id:"dois",state:"not_configured",revision:1},
      ]}});
      if (path.endsWith("/jobs")) {
        const more = new URL(route.request().url()).searchParams.get("offset") === "25";
        return route.fulfill({json:{rows:[{operation:"Retorno",status:more?"concluído":"pendente",attempt_count:1}],next_offset:more?null:25}});
      }
      if (path.endsWith("/metrics")) return route.fulfill({json:{sample_limit:100,has_dead_letter:true,order_states:{},job_states:{}}});
      return route.fulfill({json:{rows:[]}});
    });
    await page.goto("/");
    await page.getByRole("button",{name:"Integrações",exact:true}).click();
    const center=page.locator(".erp-center");
    await expect(center.getByText("Odoo · 19")).toBeVisible();
    await expect(center).not.toContainText("NAO_EXIBIR");
    await center.getByRole("button",{name:"Arquivos contábeis"}).click();
    await expect(center.getByText("Fortes · v1")).toBeVisible();
    expect(await center.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
    await expect(page.getByText(/Revisão 5 · Autorizada 31/)).toBeVisible();
    await page.getByRole("button",{name:"Mais registros do histórico"}).click();
    await expect(page.getByText(/Retorno · concluído/)).toBeVisible();
    await page.getByLabel("Instalação Bling vinculada à unidade").selectOption("b".repeat(32));
    await expect(page.getByText(/Revisão 5 · Autorizada 31/)).toHaveCount(0);
    await expect(page.getByRole("button",{name:"Salvar mapeamento de situações"})).toBeDisabled();
    await page.locator("#fiscal-environment-filter").selectOption("production");
    await expect(center).toContainText("Selecione uma unidade em homologação");
    await expect(page.locator(".bling-operations")).toHaveCount(0);
  });
}
