import {test,expect} from "@playwright/test";

if(process.env.NFCORE_TEST_POSTGRES_DSN) test("T29 · conferir, fechar e baixar guias e informe pelo Portal",async({page})=>{
  await page.setViewportSize({width:390,height:860});
  await page.goto("https://127.0.0.1:4179");
  await page.locator("#login-email").fill("owner@example.com");
  await page.locator("#login-password").fill("synthetic-p02-http-password-2026");
  await page.locator("#login-form button[type=submit]").click();
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  await click("Unidades");
  await click("Consultar folha");
  const panel=page.locator(".dp-panel");
  await panel.getByText(/Obrigações · DCTFWeb/).click();
  for(const [label,value] of [["Competência da apuração","2026-12"],["Referência da revisão","dp"],
    ["Recibo eSocial de controle","s2026-12-01"],["Previdenciário da folha","73168"],
    ["IRRF da folha","0"],["FGTS e multa","16000"]])await panel.getByLabel(label).fill(value);
  const upload=amount=>panel.getByLabel("Extrato EFD-Reinf").setInputFiles({
    name:"reinf.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify({
      cnpj:"12345678000195",receipt:"r2026-12-01",competence:"2026-12-01",inss:amount,irrf:0,entries:[]}))
  });
  await upload(1);
  await click("Conferir obrigações");
  await expect(panel.getByText(/retenções não conferem/)).toBeVisible();
  await upload(0);
  await click("Conferir obrigações");
  await expect(panel.getByText(/Valores conferidos/)).toBeVisible();
  await click("Fechar competência");
  await expect(panel.getByText(/Fechamento interno registrado/)).toBeVisible();
  await panel.getByLabel("Código do trabalhador · ano 2026").fill("W");
  for(const [button,filename] of [["Baixar holerites mensais","holerites-2026-12.zip"],["Baixar guias internas","guias-2026-12.zip"],["Gerar informe de rendimentos","informe-2026.pdf"]]){
    const download=page.waitForEvent("download");
    await click(button);
    expect((await download).suggestedFilename()).toBe(filename);
  }
  expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
  await panel.getByLabel("Unidade da folha").selectOption("unit-b");
  await expect(panel.getByText(/Baixar guias internas/)).toHaveCount(0);
});
