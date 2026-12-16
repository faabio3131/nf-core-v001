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

if(process.env.NFCORE_TEST_POSTGRES_DSN) test("T30 · prévia de ponto e benefícios sem alterar a folha",async({page})=>{
  await page.goto("https://127.0.0.1:4179");
  await page.locator("#login-email").fill("owner@example.com");
  await page.locator("#login-password").fill("synthetic-p02-http-password-2026");
  await page.locator("#login-form button[type=submit]").click();
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  await click("Unidades");await click("Consultar folha");
  await page.getByText("Ponto e benefícios · folha mensal",{exact:true}).click();
  const days=Array.from({length:31},(_,index)=>({day:index+1,scheduled:0,punches:[]}));
  days[0]={day:1,scheduled:480,punches:[480,1020]};
  const body={competence:"2026-12-01",revision:1,terms:{review:"r",cpp_bps:2000,rat_bps:200,fap_10000:15000,third_party_bps:580},
    people:[{worker:"W",revision:1,prior_social_base:0,dependents:0}],
    pay:[{contract:"C",revision:1,rubric:"R",rubric_revision:1,fixed:200000,attendance:{review:"r",rate:1200,days},benefits:{review:"r",vt:500,vr:0,va:0}}]};
  await page.getByLabel("Folha com ponto").setInputFiles({name:"folha.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(body))});
  await click("Conferir ponto e benefícios");
  await expect(page.getByText(/Extras 60/)).toBeVisible();
  await expect(page.getByText(/Auditoria pré-fechamento.*Análise parcial/)).toBeVisible();
  await page.getByLabel("Folha com ponto").setInputFiles({name:"zero.json",mimeType:"application/json",
    buffer:Buffer.from(JSON.stringify({...body,pay:[{contract:"C",revision:1,rubric:"R",rubric_revision:1,fixed:0}]}))});
  await expect(page.getByRole("button",{name:"Confirmar folha mensal"})).toBeDisabled();
  await click("Conferir ponto e benefícios");
  await expect(page.getByText(/Remuneração bruta zerada/)).toBeVisible();
  await page.getByLabel("Folha com ponto").setInputFiles({name:"folha.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(body))});
  await click("Conferir ponto e benefícios");
  await expect(page.getByText(/Saldo inicial 0 · Saldo final 0/)).toBeVisible();
  await expect(page.getByRole("button",{name:"Confirmar folha mensal"})).toBeEnabled();
});

if(process.env.NFCORE_TEST_POSTGRES_DSN) test("T30 · AFD nativo e lotes bancários em homologação",async({page})=>{
  await page.setViewportSize({width:390,height:860});
  await page.goto("https://127.0.0.1:4179");
  await page.locator("#login-email").fill("owner@example.com");
  await page.locator("#login-password").fill("synthetic-p02-http-password-2026");
  await page.locator("#login-form button[type=submit]").click();
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  await click("Unidades");await click("Consultar folha");
  const panel=page.locator(".dp-panel");
  await panel.getByText("Ponto e benefícios · folha mensal",{exact:true}).click();
  const crc=line=>{
    let n=0;
    for(const byte of Buffer.from(line,"latin1")){
      n^=byte;
      for(let i=0;i<8;i++)n=(n>>>1)^((n&1)?0x8408:0);
    }
    return line+n.toString(16).padStart(4,"0");
  };
  const cnpj="12345678000195",cpf="52998224725";
  const head="00000000011"+cnpj+"0".repeat(14)+"Teste".padEnd(150)+"9".repeat(17)+
    "2026-12-012026-12-312026-12-31T23:00:00-03000041"+cnpj+" ".repeat(30);
  const text=[crc(head),...["08","17"].map((h,i)=>crc("00000000"+(i+1)+"32026-12-01T"+h+":00:00-03000"+cpf)),
    "999999999"+"000000000000000002"+"0".repeat(36)+"9","ASSINATURA_DIGITAL_EM_ARQUIVO_P7S".padEnd(100),""].join("\r\n");
  const days=Array.from({length:31},(_,i)=>({day:i+1,scheduled:i===0?480:0,punches:[]}));
  const body={competence:"2026-12-01",revision:1,afd_bindings:{[cpf]:"C"},
    terms:{review:"r",cpp_bps:2000,rat_bps:200,fap_10000:15000,third_party_bps:580},
    people:[{worker:"W",revision:1,prior_social_base:0,dependents:0}],
    pay:[{contract:"C",revision:1,rubric:"R",rubric_revision:1,fixed:200000,attendance:{review:"r",rate:1200,days}}]};
  await panel.getByLabel("Folha com ponto").setInputFiles({name:"folha.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(body))});
  await panel.getByLabel("AFD 004 sintético").setInputFiles({name:"AFD.txt",mimeType:"text/plain",buffer:Buffer.from(text,"latin1")});
  await click("Conferir ponto e benefícios");
  await expect(panel.getByText(/Extras 60/)).toBeVisible();
  await expect(panel.getByText(/Auditoria pré-fechamento/)).toBeVisible();
  await panel.getByText(/CNAB 240 e Pix Folha/).click();
  await panel.getByLabel("Competência do lote").fill("2026-12");
  await panel.getByLabel("Data simulada do crédito").fill("2027-01-05");
  const file=page.waitForEvent("download");
  await click("Baixar lotes de teste");
  expect((await file).suggestedFilename()).toBe("simulacao-folha-2026-12.zip");
  expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
});
