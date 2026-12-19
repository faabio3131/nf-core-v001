import {test,expect} from "@playwright/test";

if(process.env.NFCORE_TEST_POSTGRES_DSN) test("T33 · histórico, Fator R, CCT e provisão na unidade",async({page})=>{
  await page.setViewportSize({width:390,height:860});
  await page.goto("https://127.0.0.1:4179");
  await page.locator("#login-email").fill("owner@example.com");
  await page.locator("#login-password").fill("synthetic-p02-http-password-2026");
  await page.locator("#login-form button[type=submit]").click();
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  await click("Unidades");
  await click("Consultar folha");
  const panel=page.locator(".dp-panel");
  const open=name=>panel.getByText(name,{exact:true}).click();
  const fill=(name,value)=>panel.getByLabel(name,{exact:true}).fill(value);
  await open("Histórico por competência");
  await click("Consultar competências");
  await expect(panel.getByText(/2026-12 · Revisão 1/)).toContainText("Provisão atual");
  await open("Fator R da folha fechada");
  await panel.getByLabel(/Fator R da folha fechada · arquivo/).setInputFiles({
    name:"receitas.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify({
      scope:"reviewed_single_establishment",review:"book",uf:"SP",opened_month:"2026-01-01",
      prior:[],months:[{competence:"2026-01-01",trade:0,services:1000000,evidence:"book"}]}))
  });
  await click("Calcular Fator R");
  await expect(panel.getByText(/Fator R 20%/)).toBeVisible();
  await open("CCT e dissídio");
  await panel.getByLabel("Tipo de instrumento").selectOption("cct");
  await panel.getByLabel("Vínculo reajustado").selectOption("C");
  for(const [name,value] of [["Referência do instrumento","CCT-26"],["Categoria","retail"],
    ["Sindicato","local"],["Parecer coletivo","dp"],["SHA-256 do instrumento","a".repeat(64)],
    ["Primeira competência","2026-01"],["Última competência","2026-01"],["Liquidação","2026-03"],
    ["Reajuste em pontos-base (100 = 1%)","1000"]])await fill(name,value);
  await click("Conferir reajuste");
  await expect(panel.getByRole("button",{name:"Fechar reajuste"})).toBeEnabled();
  await fill("Parecer coletivo","outro");
  await expect(panel.getByRole("button",{name:"Fechar reajuste"})).toBeDisabled();
  await open("Provisões e centros de custo");
  await fill("Competência da provisão","2026-12");
  await fill("Revisão anterior","1");
  await fill("Parecer da provisão","dp");
  await panel.getByLabel("Vínculo do rateio").selectOption("C");
  await fill("Centro de custo","A");
  await click("Conferir provisão");
  await expect(panel.getByRole("button",{name:"Fechar provisão"})).toBeEnabled();
  expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
});

if(process.env.NFCORE_TEST_POSTGRES_DSN) test("T33 · salário manual, revisão e emissão interna de afastamento",async({page})=>{
  await page.goto("https://127.0.0.1:4179");
  await page.locator("#login-email").fill("owner@example.com");
  await page.locator("#login-password").fill("synthetic-p02-http-password-2026");
  await page.locator("#login-form button[type=submit]").click();
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  await click("Unidades");
  await click("Consultar folha");
  const panel=page.locator(".dp-panel");
  await panel.getByText("Ponto e benefícios · folha mensal").click();
  await panel.getByLabel("Preencher salário fixo").check();
  await panel.getByRole("combobox",{name:"Vínculo com salário fixo"}).selectOption("C");
  await panel.getByLabel("Rubrica salarial").selectOption("R");
  for(const [name,value] of [["Mês do salário","2026-12"],["Revisão da folha","1"],["Salário em centavos","200000"],
    ["Dependentes para IRRF","0"],["Base previdenciária anterior","0"],["Referência da análise","dp"],
    ["CPP em pontos-base","2000"],["RAT em pontos-base","200"],["FAP ×","15000"],["Terceiros em pontos-base","580"]])
    await panel.getByLabel(name).fill(value);
  await click("Conferir ponto e benefícios");
  await expect(panel.getByText(/Auditoria pré-fechamento/)).toBeVisible();
  await panel.getByLabel("Salário em centavos").fill("210000");
  await expect(panel.getByRole("button",{name:"Confirmar folha mensal"})).toBeDisabled();
  await panel.getByText("Férias, 13º, afastamentos e rescisões",{exact:true}).click();
  const events=[
  {
    "key": "evt",
    "identity": {
      "employer": "Empresa de teste",
      "cnpj": "12345678000195",
      "address": "Rua A, 1, SP",
      "employee_address": "Rua B, 2, SP",
      "cpf": "52998224725",
      "ctps": "digital",
      "birth": "1990-02-02",
      "mother": "Nome sintético",
      "pis": "123",
      "cnae": "1234567",
      "location": "São Paulo"
    },
    "facts": {
      "contract": "C",
      "contract_revision": 1,
      "person": {
        "worker": "W",
        "revision": 1,
        "dependents": 0,
        "prior_social_base": 0
      },
      "review": "checked",
      "salary": 300000,
      "variable_average": 0,
      "event": {
        "kind": "illness",
        "start": "2026-03-01",
        "days": 20,
        "episode": "episode",
        "medical_reference": "review"
      }
    }
  }
];
  await panel.getByLabel(/afastamentos e rescisões · arquivo/).setInputFiles({
    name:"evento.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify({events}))
  });
  await click("Conferir eventos");
  await expect(panel.getByText(/evt · C/)).toBeVisible();
  page.once("dialog",dialog=>dialog.accept());
  const download=page.waitForEvent("download");
  await click("Emitir documentos internos");
  expect((await download).suggestedFilename()).toBe("evento.pdf");
  await panel.getByLabel("Unidade da folha").dispatchEvent("change");
  await expect(panel.locator(".dp-operations")).toHaveCount(0);
});
