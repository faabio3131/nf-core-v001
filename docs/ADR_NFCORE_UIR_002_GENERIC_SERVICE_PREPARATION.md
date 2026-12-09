# ADR-UIR-002 — Preparação genérica de serviços NFS-e pelo Fiscal Bridge

**Status: APROVADO N2 (1C-2a, desenho somente; integração pendente).**  
**Data da decisão proposta:** 03/12/2026 BRT. **Branch:** docs/uir-1c2a-generic-preparation-design-20261204.  
**Proprietário / N2:** Fábio. **Parecer técnico do supervisor Claude (04/12/2026):** APROVADO tecnicamente após incorporação dos 3 ajustes (tomador inline como fato validado; revisão reutilizável por serviço/política/unidade/use case; sem SUBSCRIPTION no pack iron neste bloco). Aprovação N2 do proprietário Fábio registrada no HEAD de decisão `5ac442797779785c534eabea640f0ca023c00add` ([PR #649](https://github.com/faabio3131/nf-core-v001/pull/649#issuecomment-7398738528), [issue #447](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7398740540)).  
**Base CURRENT:** `d65f2f667a516a02f51853088cc36af5fff3b37f` (main, PR #648 integrada; CI push #47198892353 SUCCESS, 7588 Python / 90 E2E / RFB HIT).  
**Referência somente leitura:** PR #641 OPEN, HEAD `30273674480cde9b6af6a04b08ca5a63f03fdad8`, NÃO integrada.  
**Escopo:** membership, subscription, service, recurring_charge, saas_billing; NFS-e; homologação; sem transmissão. 1C-2b depende de parecer técnico e aprovação expressa N2 do proprietário. Não autoriza merge, deploy, DDL, credenciais reais, alteração da #641/#639/#642/#636 ou de outro repositório.

## Evidências e correções de premissas (CURRENT, não TARGET)

As referências abaixo são arquivo:linha na base imutável acima, exceto quando marcado #641. Caminhos Python relativos a `src/kordena_fiscal/`. Links para [main auditada](https://github.com/faabio3131/nf-core-v001/tree/d65f2f667a516a02f51853088cc36af5fff3b37f) e [candidata #641](https://github.com/faabio3131/nf-core-v001/tree/30273674480cde9b6af6a04b08ca5a63f03fdad8). AGENTS.md:317–344, 346–354, 413–445, 769–777 rege soberania, idempotência, fail-closed, escopo e contrato; ADR-UIR-001:13–15,43–49,60–68 rege neutralidade e catracas. Manifesto v2:3–29,31–48 confirma dois passos, cinco famílias indisponíveis e erro legado.

| Premissa | Evidência e precisão |
|---|---|
| Emissão em dois passos; preparação S2S hoje limitada a venda | `web/app.py:131–135`, `runtime/sales_preparation.py:47–71,87,110–143`, `runtime/fiscal_runtime.py:367–374`, `contracts/v2/manifest.json:8–29`. Existem **duas** extensões de venda, direta e governada; a NFS-e governada na main é somente classificação (`runtime/governed_sale_review.py:122–161`), não preparação de documento. |
| Portal NFS-e existente | `web/native_nfse_preparation.py:140–183,187–200,253–270,287–364,365–444,490–539`. A função exige autoridade humana e aceita valores fiscais revisados; não é API S2S reutilizável diretamente. Nacional e municipais já têm caminhos distintos por provider. |
| #641 | `runtime/governed_nfse_preparation.py:48–71,72–119,120–174` (#641). Restrição Nacional/homologação, uma linha, tratamento ordinário sem retenção/dedução/benefício, política revisada. Usa chaves da venda. Seu callback `before_preparation` não existe na assinatura da main `application/service.py:894–909`; não copiar a função isoladamente e presumir compatibilidade. |
| Packs | `contract_packs/iron.py:40–95`: MEMBERSHIP, RECURRING_CHARGE **e SERVICE** (correção da enumeração incompleta do enunciado); `contract_packs/campaia.py:40–82`: SERVICE e SAAS_BILLING, não SUBSCRIPTION como operation_kind; `contract_packs/sales.py:41–87`: SALE para NF-e/NFC-e e quatro extensões de vendas. `operations/contract.py:24–33`: SUBSCRIPTION existe no enum; não é por isso admitida por um pack. |
| Preflight não ligado no HTTP | `contract_packs/onboarding.py:115–168` define a validação; `runtime/fiscal_runtime.py:265–338,341–390` autentica, vincula e faz guardas de extensão, sem chamar esse preflight no fluxo observado; ADR-UIR-001:9,49 registra a dívida. |
| Capabilities vazias | `compliance/capability_declarations_v1.py:10`, `runtime/composition.py:226–239`, `runtime/capability_handler.py:100–112`: perfil/unidade válidos e ausência de regra retornam CONTRACT_ONLY, capabilities vazias e proveniência versionada. **Não** é 200 incondicional: falhas de perfil, escopo, ambiente e ambiguidade permanecem bloqueadas. `compliance/capability_api.py:170–194` exige readiness e ação explícitas. |
| Iron Fit formato legado | ADR-UIR-001:9,15,62 e manifesto:31–48 documentam o contrato legado; `runtime/fiscal_runtime.py:367–374` confirma HTTP 400 CONTRACT_MIGRATION_REQUIRED para operação autorizada com corpo legado, respeitando precedência de autenticação/idempotência. O envio efetivo pelo Iron Fit foi informado pelo supervisor; não reinspecionado no outro repositório (fora do escopo). |

## 1. Endpoint e contrato

**Opções:** (A) alargar /v1/sales/preparations, misturando serviço e venda; (B) aceitar operation+document diretamente em /v1/issuances, desfazendo a emissão em dois passos; (C) extensão neutra de preparação de serviços. **Recomendação C:** POST `/v1/services/preparations`, operationId `prepareServiceSource`, capability S2S/bridge_extension proposta `fiscal.service.prepare`. URL /v1, versão do envelope `nfcore.service-preparation/v1`, publicada no contrato major v2 conforme manifesto (e SDKs sob responsabilidade deste repositório). Não modificar o contrato de venda nem aceitar corpo legado em emissão.

O corpo é projeção JSON estrita do `FiscalOperationSnapshot` (`operations/contract.py:61–147`), sem scope declarado no corpo: `operation_reference` com source_type e source_id, operation_kind, occurred_at com offset, totals monetários em strings BRL de duas casas, payments/settled_at/change_amount explícitos. `document` é intenção, não documento fiscal pronto: document_kind=nfse, data factual de prestação/competência pretendida (NFCore valida), referência de serviço, tomador inline como fato comercial, descrição e valor bruto. `use_case_id` seleciona uma declaração do pack autenticado; `review_ref` aponta para a revisão humana aprovada do serviço (escopo/unidade, serviço governado, política fiscal pinada e use case), com versão/pin, reutilizável por todas as cobranças enquanto vigente. Não é revisão por cobrança nem por tomador; nenhum booleano aprovado pelo cliente. Para 1C-2b, exatamente um serviço doméstico, gross positivo, discount/surcharge/change zero, net=gross, payments vazio e settled_at null (não se infere quitação, nem se exige PIX para serviço); desconto comercial distinto de dedução fiscal, ambos fora desta fatia. Datas sem futuro, limites e consistência validados; descrição do fato comparada ao cadastro/revisão, nunca usada para inferir código fiscal. Tomador é informado inline pelo SaaS (CPF/CNPJ, nome, endereço doméstico e e-mail opcional), sem `recipient_ref`, cadastro fiscal previamente aprovado ou revisão humana individual. O NFCore valida formato, dígitos verificadores, consistência de identidade, endereço e município/UF/IBGE válidos, além do formato do e-mail quando presente; dados inválidos são recusados. Centenas de alunos podem ser faturados sem revisão individual. A revisão aprovada do serviço permanece obrigatória e não autoriza dados inválidos nem tratamento fora do recorte. Não aceitar campos extras em qualquer nível, taxas, XML, tenant, provider, ambiente no JSON, assinatura ou credencial. Os pins abaixo são placeholders sintéticos, não aprovam nada.

Cabeçalhos canônicos: Authorization Bearer, X-FM-Workload-Credential-Id, X-FM-Host-Namespace, X-FM-Tenant-Id, X-FM-Unit-Id, X-FM-Environment=homologation, X-Correlation-Id, Idempotency-Key. Origem interna vem exclusivamente do binding. Exemplo TARGET:

```json
{
  "contract_version": "nfcore.service-preparation/v1",
  "use_case_id": "membership-billing",
  "operation": {
    "operation_reference": {"source_type": "billing-charge", "source_id": "charge-202612-0001"},
    "operation_kind": "membership",
    "occurred_at": "2026-12-01T09:00:00-03:00",
    "totals": {"gross_amount": "147.00", "discount_amount": "0.00", "surcharge_amount": "0.00", "net_amount": "147.00"},
    "payments": [],
    "settled_at": null,
    "change_amount": "0.00"
  },
  "document": {
    "document_kind": "nfse",
    "competence_date": "2026-12-01",
    "service_ref": {"external_id": "service-01", "version": 1, "pin": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
    "recipient": {
      "tax_id": "12345678909",
      "name": "Tomador Sintético",
      "address": {
        "street": "Rua Exemplo", "number": "100", "district": "Centro",
        "municipality_name": "São Paulo", "municipality_ibge_code": "3550308",
        "state_code": "SP", "postal_code": "01001000", "country_code": "BR"
      },
      "email": "tomador@example.invalid"
    },
    "description": "Mensalidade de serviço — dezembro",
    "gross_amount": "147.00"
  },
  "review_ref": {"external_id": "service-review-01", "version": 1, "pin": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"}
}
```

HTTP 200 tanto nova preparação quanto replay. Exemplo de projeção TARGET (identificadores ilustrativos; `status` é o estado real do lifecycle: a preparação nova chega a `ready_to_transmit`, conforme `application/service.py:1136–1163` e `lifecycle/state_machine.py:12–17`; replay devolve o estado atual, sem autorizar transmissão):

```json
{
  "contract_version": "nfcore.service-preparation/v1",
  "document_kind": "nfse",
  "document_id": "native-nfse-synthetic-001",
  "status": "ready_to_transmit",
  "environment": "homologation",
  "replay": false,
  "transmitted": false,
  "fiscal_authorization": "not_inferred_from_preparation",
  "provenance": {
    "issuer_profile_id": "profile-01",
    "issuer_profile_version": 1,
    "service_version": 1,
    "service_review_version": 1,
    "policy_id": "policy-01",
    "policy_version": 1,
    "policy_sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
    "provider_id": "synthetic-provider",
    "capability_version": "synthetic-declaration-v1"
  }
}
```

Proveniência é do servidor, limitada a metadados opacos autorizados, sem conteúdo sensível, segredos ou CPF em retorno/log. Na próxima etapa POST /v1/issuances recebe exclusivamente {"document_id":"native-nfse-synthetic-001"} com nova chave de comando, sujeita a gates próprios. Preparar não equivale a emitir. Erros propostos: 400 INVALID_FISCAL_REQUEST (schema/fatos inválidos); 401 autenticação; 403 autorização/binding/ambiente/pack/capability/readiness ausentes; 409 SERVICE_PREPARATION_CONFLICT (origem/chave/modelo/fatos divergentes), SERVICE_REVIEW_REQUIRED (serviço ou revisão de serviço não efetiva, pin conflitante); 503 autoridade/persistência indisponível ou ambígua; 429 rate limit existente. Usar envelope de erro canônico e correlation_id; não devolver detalhes privados ou revelar existência de recurso alheio. Nomes novos são proposta N2, não erros CURRENT.

## 2. Divisão de autoridade

**Opções:** aceitar tributação pronta do host, inferir por descrição/vertical, ou resolver material fiscal governado. **Recomendação:** terceira opção, sem override.

| Dado | Autoridade |
|---|---|
| Identificador de cobrança, competência factual, ocorrência, valor, descrição, tomador, fato de pagamento se houver | SaaS declara fatos comerciais; NFCore valida tipos, conservação e consistência dos fatos e sua compatibilidade com a revisão do serviço vigente. Não infere regime ou liquidação. |
| Identidade externa e conta/unidade fiscal/ambiente | credencial S2S, grant, binding exato persistido; headers são claims confrontados. |
| CNPJ, endereço/jurisdição do emitente, regime, versão/vigência | FiscalProfile efetivo no escopo autorizado e instante competente; `runtime/governed_sale_review.py:108–117`, `web/native_nfse_preparation.py:287–298`. |
| Tomador (CPF/CNPJ, nome, endereço, e-mail opcional) | fato comercial inline fornecido pelo SaaS; NFCore valida formato, dígitos verificadores, endereço/município/UF/IBGE e consistência, sem exigir registro recipient aprovado, recipient_ref ou revisão humana por tomador. Dados pessoais não aparecem em logs nem na resposta. |
| Serviço, códigos municipal/nacional/NBS, município de incidência/prestação, fonte normativa, versão, retenção | registro service governado e aprovado, perfil, fatos de local de prestação e regra revisada; nunca pelo operation_kind, descrição, cidade do tomador ou nome do SaaS. |
| Tratamento ISS, alíquota, base, arredondamento, dedução, benefício, regime especial | política fiscal efetiva, exata, revisada e pinada do NFCore, domínio e preaudit; no recorte apenas ordinário tributado sem retenção/dedução/benefício, cálculo determinístico em Decimal. Política insuficiente/ambígua bloqueia. Não presumir que todo Simples ou mensalidade cabe nessa regra. |
| Provider, canal, DPS/RPS, série, numeração, assinatura, transporte | binding de provider + guardas de jurisdição/competência/regime + aplicação fiscal e sequências existentes; nenhum fallback automático municipal→Nacional. |

Reutilizar `GovernedRegistry` (`runtime/sales_governance.py:41–44,162–223,224–259,310–349`), registros service/review para revisão reutilizável do serviço por autoridade humana e revalidação do pin/estado/vigência sob lock; não exigir registro recipient aprovado neste fluxo. A preparação valida o tomador inline com as autoridades e tipos canônicos existentes. `runtime/governed_sale_review.py:59–81,100–161` comprova resolução existente; política `runtime/native_nfse_policy.py:141–178,195–244` é pinada por escopo e seleciona fatos exatos. **Limite CURRENT:** política nacional retorna None se configuração ausente; o Portal tem caminho ordinário sem política. Para Bridge genérico a política revisada é obrigatória e None bloqueia, sem remover fallback do Portal nesta fatia. Novo acesso declarativo às propostas/revisões existentes, quando necessário, usa as mesmas autoridades e extensão/capability próprias; nunca liberar autoaprovação. A revisão humana vincula unidade/escopo autorizado, serviço governado e sua versão/pin, política fiscal pinada e use case, para NFS-e. Uma aprovação por serviço é reutilizada em todas as cobranças compatíveis durante sua vigência; `review_ref` identifica essa revisão de serviço, nunca uma revisão de cobrança ou de tomador. A validação de cada cobrança e seu fingerprint imutável são independentes da aprovação humana. Ausência, expiração, revogação ou incompatibilidade da revisão bloqueiam novas preparações; nenhuma nova aprovação humana é exigida apenas pela mudança do aluno, referência de cobrança ou valor compatível com a política. A correspondência de competência e instante efetivo deve ser inequívoca; não reusar cadastro atual para documento histórico. Se não for possível classificar legitimamente, devolver revisão requerida.

## 3. Motor reaproveitado

**Opções:** chamar `prepare_native_nfse` com humano fictício (rejeitado), copiar a #641 como segundo motor (rejeitado), ou compartilhar núcleo determinístico com adaptadores separados (recomendado). `prepare_native_nfse` mantém RBAC/CSRF/humano e revisão próprios; novo adaptador S2S traduz fatos em material aprovado, nunca constrói AuthenticatedHuman. Extrair apenas o necessário da preparação de documento/roteamento/validação para função interna comum a ambos, com entrada tipada contendo scope, perfil, material fiscal aprovado, source, versão de política e estratégia de numeração. Mesmo `NfseCanonicalDocument`, `NfseServiceLine`, preaudit/validação DPS, `FiscalApplicationService.prepare_nfse_authorization` e lifecycle/arquivo/contador. Referências: `web/native_nfse_preparation.py:140–183,294–364,426–444,473–519`; `application/service.py:894–949,981–1067`. Preservar comportamentos municipais/estrangeiros/substituição já suportados pelo Portal; não generalizar automaticamente esses caminhos ao Bridge.

A #641 oferece padrão de material revisado, guardas e callback transacional (#641 `runtime/governed_nfse_preparation.py:92–174`). Portar seletivamente o padrão, não copiar seu corpo como segundo motor. Adotar **Nacional primeiro** para a nova extensão, apenas se binding exato e guardas de canal autorizarem; municipal devolve indisponível nesse recorte, sem fallback, com prova de regressão do Portal. Não declarar cobertura municipal genérica; expansão por evidência própria. Fluxo TARGET: HTTP → S2S/pack/binding/preflight → resolução governada material → serviço comum NFS-e → UoW única (reservas/arquivo/lifecycle) → document_id. Nenhuma chamada externa/A1/assinatura no preparo.

## 4. Admissão

**Opções:** autorizar por namespace fixo (vedado), por extensão apenas (insuficiente), por cadeia de gates declarativos (recomendado). Na fronteira S2S, resolver pack registrado pelo namespace autenticado (não pelo corpo), capability de workload `fiscal.service.prepare` e grant exato, binding e módulo governado; no executor, validar schema e use_case_id, mapear operação e modelo, validar preparação por ação **PREPARE** proposta no domínio, chamar `validate_product_mutation_preflight` com pack_id/namespace derivados, cabeçalhos verificados, idempotency_key e flags calculadas pelo servidor, nunca aceitas do host. A ação PREPARE é nova: `compliance/jurisdiction.py:37–46` hoje só tem ISSUE/QUERY/etc. Não representar PREPARE como ISSUE nem alterar a semântica da emissão. Ver §7 para autorização de PREPARE. Revalidar binding/revisão/ambiente na UoW; no passo de emissão, validar ISSUE e readiness independentes usando metadados imutáveis do documento preparado, não novo payload. Preservar /v1/issuances legado e autorização humana. `contract_packs/base.py:63–94,131–159`, `contract_packs/onboarding.py:115–168`, `runtime/fiscal_runtime.py:265–338,375–390`.

| Pack (somente declarações em contract_packs) | CURRENT → TARGET proposto |
|---|---|
| iron | membership-billing/MEMBERSHIP, recurring-membership-billing/RECURRING_CHARGE, fitness-service-billing/SERVICE → acrescentar PREPARE e extensão fiscal.service.prepare; somente os três use cases existentes, sem novo use case SUBSCRIPTION neste bloco. |
| campaia | service-billing/SERVICE, saas-billing/SAAS_BILLING → PREPARE e mesma extensão; não conceder SUBSCRIPTION implicitamente. |
| sales | manter exclusivamente SALE NF-e/NFC-e e suas extensões; não liberar serviço por ser venda, nem trazer acoplamento da #641. Novo caso de serviço exige aprovação/declaração própria. |
| kordena | manter mapeamentos SALE existentes (`contract_packs/kordena.py:49,64`) e exceção ADR-001; nenhuma ampliação. |
| quinto consumidor sintético | pack de teste registrado pela interface pública com os cinco tipos, use cases explícitos e PREPARE; sem nome reconhecido pelo motor, sem registro produtivo. |

SUBSCRIPTION no pack iron fica fora de 1C-2b e depende de decisão futura própria; não confundir recorrência com assinatura, não alterar a vertical fitness para antecipá-la. O quinto consumidor sintético pode declarar e provar os cinco tipos. Alterações de pack/SDK/runtime somente 1C-2b. Acesso ao cadastro governado de serviço e à revisão reutilizável: preservar os gates/grants existentes; neste bloco o pack iron recebe somente PREPARE nos três use cases existentes e fiscal.service.prepare, sem ampliar extensões de governança. Provisionamento/revisão pela autoridade humana existente; sem criar segunda aprovação ou autoaprovação. A extensão de vendas governadas permanece restrita ao pack de vendas. Os cinco tipos devem funcionar no quinto consumidor de teste quando provisionados, independentemente dos packs reais.

## 5. Idempotência e duplicidade

**Opções:** chave HTTP somente (insuficiente com novo retry/key), document_id por modelo somente (permite duplicidade cruzada), ou reserva dupla durável (recomendado). `domain/primitives.py:130–149,183–205` define partição e referência estável; venda usa reserva de fonte sem modelo e chave de comando, replay antes de política atual (`web/native_sale_preparation.py:159–224,437–464`); #641:72–91,145–169 replica as chaves da venda.

TARGET: identidade comercial canônica = hash serializado sem ambiguidade de namespace autenticado + escopo externo autorizado + binding estável/partição fiscal interna (tenant, unidade, ambiente) + referência de cobrança normalizada. Um identificador imutável por ocorrência de cobrança (mensalidade/debito individual, não ID da assinatura inteira). Não incluir modelo, operation_kind, use_case, pin, competência editável ou chave HTTP no identificador de origem; esses integram o fingerprint dos fatos/modelo e podem gerar conflito, não outra nota. `source_type` é vocabulário estável da origem, não sinônimo de tipo de operação; manter a mesma referência em todos os retries. Chave de comando = hash da Idempotency-Key na mesma partição, sem alterar o escopo autorizado. Persistir via `reserve_configuration_command` / `complete_configuration_command` já existentes, com chave de origem comum a preparadores e fingerprint canônico normalizado (inclui refs/version/pin, valores, intenção). document_id determinístico, armazenado no recibo; não recalcular a partir de regra atual no replay. Ordem: autorizar ingresso → verificar reserva existente e identidade/escopo → retornar mesmo document_id e estado real se fingerprint idêntico, mesmo com outra chave; revalidar autorização atual sem recalcular fiscal histórico → em nova origem validar revisão/política → transação única com locks e reservas antes da numeração, arquivo e lifecycle → commit. Divergência de modelo/fatos/chave ou referência alias conhecida: 409, zero novo documento/numeração/transporte. Timeout/resposta perdida: retry retorna recibo; rollback sem órfão, sem MAX+1. Sem reabertura automática por cancelamento: substituição/correção segue lifecycle existente e decisão humana.

Compatibilidade obrigatória com `bridge-sale-source:` e `bridge-sale-command:`: o hash legado de venda inclui CONTRACT, tenant/unit externos e snapshot_id, depois scope.identity_material; #641 segue o mesmo. Não assumir que hash genérico novo colide com o legado. Antes de habilitar tráfego, definir canonicalização/alias auditável da referência comercial comum para o snapshot legado quando a origem for compartilhada; ambos caminhos devem consultar/reservar mesma autoridade e bloquear troca de modelo. Manter os recibos existentes, sem rehash/renumerar; se não houver mapeamento comprovável, rejeitar origem em transição em vez de abrir dupla reserva. Testar corrida intermodelo e dois IDs HTTP contra uma referência. A decisão não promete detectar duas referências fraudulentamente diferentes, dois hosts sem vínculo comum ou duplo registro pelo Portal sem referência mapeada; exigir contrato de identificação estável do consumidor e reconciliação de alias em onboarding. Qualquer DDL necessário ao modelo de unicidade deve ser proposto em separado (N3), nunca presumido. Não criar segunda persistência.

## 6. Ambiente

**Opções:** preparar produção sem transmitir (risco de reserva e uso posterior), ou restringir toda preparação nova a homologação (recomendado). Checar ambiente na S2S, executor, preflight, resolver e UoW; unidade habilitada, grant específico, policy/binding/credencial no mesmo ambiente. Rejeitar produção antes de qualquer escrita, acesso ao vault ou numeração; nenhum fallback. Document_id preparado não cruza ambiente, nem migra por parâmetro. A emissão posterior deve passar pelos próprios gates de ISSUE e produção. Fixtures e testes em homologação interna com dados sintéticos e sem transmissão real; não ativar flag produtiva, não alterar /v1/issuances de outras trilhas. Referências: `runtime/sales_preparation.py:68–71`; `web/native_nfse_preparation.py:182–183`; #641:59–60.

## 7. Capacidades e readiness

**Opções:** (A) ignorar ausência por se tratar de preparo sem transporte (viola preflight/ADR-001 e grava estado), (B) exigir ISSUE + HOMOLOGATION_READY (mistura preparação e emissão e impede provar separação), (C) gate PREPARE explícito separado de ISSUE (recomendado). Definir PREPARE como ação canônica em `FiscalActionCapability`, acrescentar ao schema/contrato de queryCapabilities e aos packs autorizados; declarar uma regra explícita por jurisdição/modelo/ambiente/instante com PREPARE e nível HOMOLOGATION_READY para execução em homologação, sem ISSUE a menos que haja aprovação independente de emissão. HOMOLOGATION_READY é nível técnico da declaração, não homologação oficial; lista de ações é determinante. `require_action(PREPARE)` deve validar a mesma instância de CapabilityReadinessService usada pelo Bridge e Portal, sem inventar autoridade paralela. A preparação não pode promover a declaração ou mudar a matriz.

**Ausência de declaração bloqueia preparação mutante**, inclusive quando queryCapabilities responde 200 CONTRACT_ONLY, capabilities=[]; idem insuficiência de nível, ação ausente ou regra ambígua. Nenhum true hardcoded no preflight; nenhuma exceção por pack, opt-in de flag ou política fiscal. O arquivo real vazio permanece vazio enquanto não houver decisão/revisão de cobertura. Para construção e certificação interna, injetar matriz sintética explícita com PREPARE (composição já permite injeção, `runtime/composition.py:226–235`) e testar matriz default vazia → 403/zero escrita. Um segundo cenário sintético inclui ISSUE para provar a jornada HTTP emissão por document_id em transporte simulado, sem inferir autorização real. O gate da preparação não é bypass de ISSUE; rechecagem da ação ISSUE antes de emissão mesmo se preparado válido. Em 1C-2b exigir essa proteção para documentos de origem genérica; abrangência de endurecimento dos ingressos legados é decisão posterior, não rebaixar suas proteções.

Consequência assumida para N2: destrava engenharia/contrato Iron Fit, **não** consumo operacional com matriz real vazia. Qualquer ativação em ambiente compartilhado requer declaração real aprovada, por jurisdição e ação, fora do presente desenho; não inventar declarações ou promover readiness. Caso se queira permitir preparo com CONTRACT_ONLY, isso é alternativa de mudança constitucional e exige nova decisão explícita, não está recomendado.

## 8. Reaproveitamento da #641

**Opções:** mesclar a PR inteira (proibido), copiar tudo (duplicação), selecionar o delta neutro contra main atual (recomendado). Fontes imutáveis #641: `runtime/governed_nfse_preparation.py:48–179`, `runtime/governed_sale_review.py:75–174`, `runtime/governed_sales_bridge.py:86–120`.

Entra, após revisão de compatibilidade: resolução de serviço/revisão reutilizável do serviço/policy por referências aprovadas e validação canônica do tomador inline; guarda ordinária doméstica de uma linha, Decimal e regra pinada (validar estratégia de arredondamento no domínio, não copiar como nova regra); guardas Nacional/Guarulhos/MG e preaudit existentes; padrão de revalidação transacional de binding/review/receipts; callback before_preparation integrado com assinatura corrente da aplicação e rollback verificado; pin/arquivo de política imutável e replay; testes neutros pertinentes de rejeição de retenção/dedução/modelo/conflito. Preservar chaves antigas para fontes legadas (§5). Unificar cálculo e preparação com motor existente, evitando nova cópia de NfseCanonicalDocument builder.

Não entra: fonte `nfcore-bridge-sale`, prefixos `native-sale-` e contrato sales como identidade nova; roteamento por namespace ou produto, payload de snapshot/pagamento do consumidor, flag específica de extensão de vendas, pressuposto de serviço como venda; exigência de recipient aprovado ou revisão por cobrança da candidata #641; alteração de governança do pack de vendas ou PR #641. Esses nomes de chave legados permanecem apenas para compatibilidade de dados, não como regra de admissão. Não transportar funcionalidades concorrentes da #641 nem alterar sua branch; reavaliar reconciliação futura quando autorizada. A #641 não prova idempotência da extensão proposta nem readiness real.

## 9. Plano de testes 1C-2b

**Opções:** testes de funções apenas, E2E mockado apenas, ou pirâmide integrada com HTTP real e persistência (recomendado). Critérios de aceite cumulativos, sem suprimir testes anteriores:
- Domínio/schema: cinco tipos aceitos pelo contrato, SALE/OTHER e NFe/NFCe rejeitados no endpoint; refs/version/pin, moeda, centavos, datas, descrição, gross/net, tomador inline (CPF/CNPJ, nome, endereço/município/UF/IBGE válidos, consistência, e-mail opcional), sem recipient_ref, com rejeição de dados inválidos, campos extras e dados pessoais em logs/resposta; falhas de política/revisão, município/provider indevido, retenção/dedução/desconto/benefício/especial, múltiplas linhas e exterior bloqueados.
- HTTP real via app/routers/auth S2S e composição canônica; headers válidos + ausência de credencial → 401; credencial errada, grant/pack/extension/use case/ação/binding/ambiente incorretos → 403; perfil inexistente, revisão de serviço não aprovada/expirada, pin alterado e troca concorrente de serviço/política/revisão bloqueiam sem mutação. Duas cobranças distintas, dois tomadores inline diferentes, mesma revisão de serviço vigente → dois document_id distintos, exatamente dois documentos, sem revisão por cobrança/tomador; com revisão expirada, repetir cenário de duas novas cobranças → ambas bloqueadas, zero novos documentos/reservas/numeração. Validar incompatibilidade de escopo, serviço, política e use case; não exigir registro recipient nem nova aprovação humana. Não usar bypass de autenticação.
- Matriz default vazia e perfil válido: queryCapabilities 200 CONTRACT_ONLY, preparo 403, zero reservas/arquivo/lifecycle; matriz sintética PREPARE: 200 preparo e ISSUE negado; PREPARE+ISSUE sintético: emissão via document_id simulada, sem HTTP externo real. Testar matriz ambígua, readiness insuficiente, produção e isolamento host/tenant/unit/environment inclusive IDs/pins alheios.
- Quinto consumidor sintético registrado somente por pack/identidade/binding e política/revisão sintética, cinco famílias via HTTP sem mudar código do motor; não cadastrar nome fora dos packs (fixture de teste autorizada). Iron membership/recurring/service admitidos, subscription negada no pack iron; CampaIA service/saas admitidos, sales negado; negar pack sem extensão. Testar mesmo documento não migra de scope.
- PostgreSQL real em CI e SQLite de regressão: replay mesma key, nova key mesma referência, payload alterado, modelo concorrente, alias legado, mesmo ID em outro tenant, rollback forçado após reserva, resposta perdida, concorrência 2+ clientes e mudança de política pós-preparo; assert igualdade do document_id, exatamente um lifecycle/numeração/arquivo e zero efeitos adicionais, não apenas código HTTP. Provar compatibilidade legado e Portal. Rejeitar intermodelo também no sentido inverso.
- Contrato v2: rota/opId/schema/exemplos/manifest, resposta/erros strict, queryCapabilities PREPARE, teste de conformidade `tests/contracts/test_v2_runtime_conformance.py` com HTTP; SDK interno/versionamento, envelope legado 400 preservado; inventário exato de handlers e projeções, auditoria preventiva por git grep antes de CI.
- Catracas lexical/AST `tests/hardening/test_uir_001_host_neutral_engine.py:22–51,94–179`, redução real de dívida quando aplicável; não aumentar limites ou contornar por strings dinâmicas. Segurança, Ruff, Mypy, Pytest completo, lint/typecheck/build/frontend, E2E, container, SBOM, migrations, PG backup/restore e governança no SHA exato; CI pós-merge de cada fatia. Sem mudar asserções existentes sem autorização específica. Provas: runs, logs, contagens, diff e escopo.

## 10. Fatiamento 1C-2b

**Opções:** PR monolítica (rejeitada), endpoint incompleto publicamente disponível (rejeitado), ou fatias sequenciais pequenas e verdes (recomendado). Cada uma deriva da main certificada anterior, tem escopo congelado, diff auditado, CI própria, parecer do supervisor e autorização do proprietário conforme gate; não iniciar automaticamente nesta ADR.

| Fatia | Entrega isolável e gate |
|---|---|
| 2b-1 — admissão | PREPARE ação/extension, packs, preflight, queryCapabilities/schema v2 correspondente e testes negativos/sintéticos; sem rota de preparo ainda, manifesto mantém indisponibilidade. |
| 2b-2 — núcleo | Extrair serviço NFS-e comum com adaptador Portal preservado, resolver material revisado, política e numeração; nenhum endpoint novo. Testes de paridade Portal/Nacional/municipal, sem promover cobertura. |
| 2b-3 — atomicidade | Reserva comum origem/comando, compatibilidade/aliases legados, callback UoW, prova PG concorrência/rollback/replay. Sem disponibilizar rota parcial; nenhum DDL sem N3. |
| 2b-4 — Bridge | Conectar ingresso autenticado, contrato v2 e exemplos/manifest/SDK do repo no mesmo delta, handler e inventários, erros, gating default vazio e emissão por referência com ISSUE separado. HTTP e regressões cumulativas verdes. |
| 2b-5 — consumidor e fechamento | quinto consumidor sintético, matriz dos cinco tipos, jornadas Iron/CampaIA simuladas, catracas, prova final PG/HTTP/E2E e documentação. Sem tocar SDKs externos/repositórios consumidores. |

Se uma fatia exigir contrato público diferente, publicar seu contrato e conformidade na mesma PR; não habilitar comportamento sem testes. O gate de aprovação deste desenho precede a primeira fatia. Nenhuma fatia permite deploy.

## 11. Riscos e o que NÃO será provado

**Opções:** alegar prontidão por CI ou separar certificação técnica e operação real (recomendado).
- P0: duplicidade entre famílias/modelos/hosts/Portal por identidade incompatível; mitigar alias explícito, unicidade/lock, recusa de ambiguidade e testes de corrida; não prometer deduplicação de fatos sem identificador comum. Dependência de eventual DDL é N3 separada.
- P0: spoofing de binding, pin e revisão, privilégio por nome/pack; mitigar S2S, preflight, verificação governada no commit, isolamento PG e catracas. Não aceitar segredo real, PIIs nos logs ou booleanos de autorização do consumidor.
- P1: confundir PREPARE/ISSUE e CONTRACT_ONLY; default deny, declarações sintéticas só em testes, resposta explícita sem transmissão e nenhum fallback. Bloqueio real de capacidade não é defeito da construção.
- P1: política ordinária indevida para MEI, Simples, retenção, exportação, benefícios, competência retroativa, município ou regime; não inferir por vertical. Restringir primeira fatia Nacional/doméstica/revisada e falhar fechado; preservar demais caminhos do Portal.
- P1: cópia da #641 quebra API de aplicação ou reintroduz dívida; extrair mudanças pequenas verificadas e revalidar CURRENT, sem cherry-pick amplo.
- P2: referência comercial e revisão precisarem de onboarding/adaptação no consumidor; documentar contrato e pré-condições, não modificar outros repos nem prometer mudança remota.
- Não provados neste ADR: implementação, testes executáveis do novo fluxo, homologação municipal/nacional real, cobertura nacional, autorização fiscal oficial, produção, credenciais A1, emissão real, pagamento/settlement, dedução/retenção, benefícios, estrangeiro, múltiplas linhas, disponibilidade comercial do Iron Fit ou CampaIA, atualização de seus SDKs externos e operação ponta a ponta com cliente real. CI documental não certifica o TARGET. Requisitos externos ficam separados, não impedem construir/testar em ambiente sintético.

## Gate de decisão N2

Parecer técnico e decisão N2 do proprietário registrados no SHA de decisão indicado no cabeçalho. O conteúdo decisório das 11 seções permanece intacto. O proprietário autorizou iniciar a sequência aprovada; integrar o ADR mediante autorização específica de merge e CI verde no HEAD documental atualizado e na base real, verificar CI pós-merge e somente então iniciar 2b-1 sobre a main certificada. Não autoriza deploy. As PRs concorrentes ficam intocadas. Este documento é a única alteração da PR 1C-2a; issue #447 recebe o pedido N2 e referência ao HEAD. 
