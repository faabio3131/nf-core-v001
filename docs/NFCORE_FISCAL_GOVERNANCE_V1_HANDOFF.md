# Handoff técnico — NFCore Fiscal Governance v1 (PR #640)

Ordem do Diretor: [execução](https://github.com/faabio3131/nf-core-v001/pull/640#issuecomment-7284045704) e [arquitetura universal](https://github.com/faabio3131/nf-core-v001/pull/640#issuecomment-7284959873). O pedido de continuidade de 30/11/2026, “Terminar implantação”, orienta o fechamento desta frente após os gates aplicáveis.

**Base comprovada desta reconciliação:** implementação NFCore `dcef6466d4f9679c3657ac5f035cad67852b100d`, com CI própria e integração consumidora aprovadas, conforme a tabela de evidências abaixo. As antigas pendências de rotas, revisão ligada à preparação e E2E cruzado foram resolvidas nesse alcance. O novo HEAD documental requer CI própria; T2 efetiva, merge NFCore, CI/Governança pós-merge e implantação devem ser registrados na [PR #640](https://github.com/faabio3131/nf-core-v001/pull/640) com seus SHA e resultados reais. Este texto não antecipa esses eventos.

## Contrato versionado

- Identificador `nfcore.sales-governance/v1`. [JSON Schema](../contracts/v1/extensions/sales-governance.schema.json) e [OpenAPI 3.1](../contracts/v1/extensions/sales-governance.openapi.json), aditivos à Bridge 1.1.0. No SHA de engenharia acima, os blobs Git canônicos são, respectivamente, `5661d929830b0823a880950dacd266f13e7bbbc6` e `d81f5bfa57902854e8d78d6eecb0927031e5e414`. Não alterar o contrato histórico sales-preparation/v1.
- Registro fiscal host-neutro: perfil canônico, destinatário, vínculo de produto, perfil de serviço, revisão de operação. Portal fiscal nativo em Configuração > Cadastros fiscais, visível somente com unidade habilitada e papel permitido; formulário administrativo de consulta e comandos estruturados, não CRM. Native fm-nfcore por conta/unidade autenticada, sem integração comercial obrigatória. Outros hosts precisam de binding explícito; não foram concedidas capacidades novas.
- Runtime da extensão inicial: staging, escopo fiscal homologation, módulo de unidade `fiscal-governance` habilitado e `NFCORE_SALES_GOVERNANCE_ENABLED=true`, chave AES-256/HMAC de 32 bytes em arquivo privado `NFCORE_SALES_GOVERNANCE_KEY_FILE`. A opção nativa `NFCORE_FISCAL_REGISTRY_ENABLED=true` independe do consumidor, mas também exige runtime durável não produtivo: `api.py` recusa esse registro ou `NFCORE_SALES_GOVERNANCE_ENABLED=true` em `production`. A preparação S2S exige especificamente `staging`; seu escopo fiscal permanece `homologation`. Não ligar essas flags em produção nem remover a guarda para concluir uma implantação. Chave indisponível, módulo desabilitado, binding ausente e política inválida falham fechados. Sem nova migration; reutiliza as tabelas transacionais de configuração em SQLite/PostgreSQL. Preservar a chave para histórico; rotação operacional ainda exige projeto/validação próprios.
- No modo governado a rota antiga /v1/sales/preparations não tem handler; não existe fallback que aceite pin produzido pelo consumidor. Modo histórico preservado quando o novo modo está desligado; mudança de modo é configuração explícita de runtime, nunca flag no request.
- Esta extensão permite preparação NF-e/NFC-e para a jornada anterior (SP/MG, PIX integral, BRL), não amplia o pack para NFS-e. Revisão de serviços valida perfil e política NFS-e nacional canônica, total bruto e tomador; não atesta liquidação ou habilita emissão.

| POST | Autoridade | Corpo |
|---|---|---|
| /v1/fiscal-registry/records/query | fiscal.governance.read | query |
| /v1/fiscal-registry/records/proposals | fiscal.governance.propose | proposal; somente propose |
| /v1/sales/governed-preparations | fiscal.sale.governed.prepare | preparation |
| /v1/portal/fiscal-registry/query | sessão humana, CSRF, MFA, permissão e módulo | adminQuery |
| /v1/portal/fiscal-registry/change | configuração para propor; contador designado para decidir | adminChange |

S2S: Authorization Bearer, X-FM-Workload-Credential-Id, X-FM-Host-Namespace=fm.vendedor-ia, X-FM-Tenant-Id, X-FM-Unit-Id, X-FM-Environment=homologation, X-Correlation-Id; Idempotency-Key obrigatório em proposta/preparação. Identidades e escopos são conferidos contra grants exatos. Portal usa cookie nfcore_session, X-CSRF-Token e cookie correspondente, MFA recente, Idempotency-Key para alteração, unit_id autorizado e binding_id explícito (null para cadastro nativo). Nenhuma sessão humana fornecida ao workload. Receitas S2S não retornam documento, endereço, ator, evidência ou dados decifrados.

## Jornada do consumidor

1. Consultar policy (external_id=nfe/nfce/nfse), obter SHA atual; para produto usar ID/versão do perfil canônico. Propor destinatário/serviço/vínculo com ID comercial opaco, expected_version=0; receber draft e aguardar aprovação humana no NFCore. Não enviar códigos tributários do produto como autoridade. Serviço guarda classificação e retenção declarada com fonte normativa; a regra ISS aplicável vem da política canônica.
2. Ler versão corrente approved, formar ref {external_id,version,pin}. As revisões são imutáveis; query com version retorna histórico, que não equivale a aprovação atual. Cada mudança é CAS; propose após aprovação gera nova versão draft e invalida uso anterior. reject/revoke são decisões humanas e não apagam histórico. Expiração/revogação bloqueiam preparação.
3. Propor review com external_id=snapshot_id de 64 hex, source com tenant/unit, fingerprint, amount_minor e BRL, issued_at, jurisdiction, policy_sha256, recipient_ref, lines com ref + fatos comerciais, payments, change_amount. NF-e exige destinatário, NFC-e anônima depende da regra canônica de consumidor final; NFSe exige tomador e serviço e payments=[] (classificação, não quitação). O consumidor deve reler a fonte e nunca reenviar fingerprint antigo depois de alteração. NFCore não consulta o banco comercial do consumidor. A revisão fixa as referências, política, fato temporal, totais e alocações; o servidor valida os perfis atuais e regras antes da preparação e novamente na transação de commit.
4. Depois de approved, enviar exclusivamente {contract_version, source, review:ref}. Não há recipient/items/policy_hash arbitrários na preparação. Retorno é documento preparado, status real, replay, transmitted=false, e ref da revisão; PREPARED não é AUTHORIZED. Não chamar emissão/reconcile. Repetição com chave diferente mas mesma fonte e fatos reproduz referência existente; mudança do fingerprint, regra, revisão, vínculo ou valor é recusada. Após revogação, mesmo replay de preparação é bloqueado; use consulta fiscal autorizada separada quando aplicável.

Erros sanitizados: 400 FISCAL_GOVERNANCE_INVALID (objeto inválido, cadastro ausente ou regra sem seleção); 401 credencial/sessão; 403 grant, módulo, CSRF, MFA ou contador; 409 FISCAL_GOVERNANCE_CONFLICT (CAS, pin stale/revogado, fonte divergente), SERVICE_CLASSIFICATION_ONLY (NFS-e); 413 limite de corpo; 503 handler/autoridade não configurada. Respostas do caminho de preparação canônico também preservam códigos de conflito e fatos inválidos existentes. Nunca repetir com novos fatos silenciosamente. Não logar PII, credenciais ou corpo da revisão.

## Fixture e testes

Executar na raiz do repositório, em ambiente de teste isolado. O runner local usa a composição `staging` exigida pelo adaptador, com dados sintéticos; não o executar no serviço de staging compartilhado nem em produção:

```bash
python -m pip install -e '.[dev]'
PYTHONPATH=src:tests:tests/runtime python -m pytest tests/runtime/test_governed_fiscal_registry.py tests/runtime/test_governed_sales_http.py tests/runtime/test_sales_source_preparation.py -q
PYTHONPATH=src python tests/runtime/run_governed_fixture.py --output /tmp/nfcore-governed-fixture.json --port 8765
```
O runner cria base SQLite descartável, perfil e política sintéticos do runtime, A1 sintético de teste com assinatura/XSD reais, binding, módulo, credencial aleatória de workload, sessões de identidades humanas sintéticas e aprovações através das APIs administrativas. O arquivo privado contém headers, URL loopback, refs e payload aprovado produzidos pela própria autoridade (não pins inventados); o consumidor lê esse arquivo local para o E2E real. Não versionar nem transportar o arquivo. O runner não monta handlers ISSUE/RECONCILE nem gateways de transmissão; não usa dados reais. Em outra sessão local, executar o consumidor contra 127.0.0.1; verificar recibo, replay e negação de fingerprint/pin alterado. O teste parametriza SQLite/PostgreSQL (CI fornece NFCORE_TEST_POSTGRES_DSN isolado). O E2E cruzado efetivo foi executado na etapa coordenada do consumidor e está identificado abaixo; ele não deve ser confundido com este runner isolado nem com homologação externa.

## Evidências verificadas e rastreabilidade

| Componente / SHA | Evidência | Resultado e alcance |
|---|---|---|
| NFCore `dcef6466d4f9679c3657ac5f035cad67852b100d` | [CI #3805](https://github.com/faabio3131/nf-core-v001/actions/runs/46467078167) | SUCCESS, 44/44 etapas; 7.478 Python aprovados, um skip preexistente; 30 frontend e 90 Playwright aprovados |
| Mesmo SHA NFCore | [Governança #3227](https://github.com/faabio3131/nf-core-v001/actions/runs/46467077976) | SUCCESS |
| Mesmo SHA NFCore, PR em Draft | [Completude #1589](https://github.com/faabio3131/nf-core-v001/actions/runs/46467077986) | SUCCESS no workflow em Draft; não comprova a verificação T2 fora de Draft |
| AtendeVendeIA `fe33eb1e65c195428f88b1b22c91b74a68c5191b` | [PR #44 integrada](https://github.com/faabio3131/ai-sales-saas-vendedor-ia/pull/44) e [CI pós-merge #793](https://github.com/faabio3131/ai-sales-saas-vendedor-ia/actions/runs/46522999612) | Consumidor integrado à main; CI SUCCESS, 50/50 etapas |
| Mesmo SHA consumidor × NFCore `dcef6466d4f9679c3657ac5f035cad67852b100d` | [NFCore cross-system #9](https://github.com/faabio3131/ai-sales-saas-vendedor-ia/actions/runs/46522999099) | SUCCESS, 17/17 etapas; runtime NFCore real em loopback com dados sintéticos |

O skip Python da CI #3805 é `tests/runtime/test_p02_t02_fiscal_surfaces.py:389`, motivo `runtime production composition requires PostgreSQL`. Não se apresenta como teste aprovado. A CI conserva os gates PostgreSQL, segurança, containers e restauração.

A qualificação cruzada pós-merge exercita duas empresas/contas fiscais sintéticas independentes na mesma instância HTTP, grants exatos e aprovação humana sintética separada. Contratos pinados são comparados, o transporte executa 2/2 testes e o journal 3/3; ACK, replay e revogação são revalidados. O [contrato consumidor vigente](https://github.com/faabio3131/ai-sales-saas-vendedor-ia/blob/fe33eb1e65c195428f88b1b22c91b74a68c5191b/docs/T13_FISCAL_NFCORE_CONTRACT.md) confirma adapter S2S, journal, interface autenticada e resolução multitenant por unidade. A antiga restrição de um workload por processo e a ausência de UI consumidora não devem permanecer como bloqueios dessa preparação.

Esses testes usam o SHA NFCore fixado acima. Merge e CI do consumidor não fazem merge da contraparte NFCore. Um novo SHA exige sua CI própria; se o delta for apenas documental, conferir a equivalência do runtime e dos contratos preserva a rastreabilidade, mas não transforma a CI antiga em execução contra o novo SHA. Não trocar o pin por uma referência flutuante.

## Gates de integração e implantação

Esta reconciliação altera somente documentação. Antes de encerrar a integração NFCore, conferir a CI e governança do novo HEAD, revisão do diff e T2 efetiva após retirar Draft. Registrar na PR #640 o SHA integrado e a CI/Governança pós-merge, quando ocorrerem. O workflow de completude que passou em Draft não substitui esse gate.

A implantação desta capacidade deve respeitar a composição suportada: extensão S2S em `staging`, escopo `homologation`, persistência durável, chave privada, módulo por unidade, bindings e grants exatos. A configuração nativa também permanece não produtiva neste incremento. Aprovação de deploy não elimina guardas de ambiente, validações de identidade, autorização fiscal ou requisitos de migration. A evidência de runtime implantado é distinta de merge/CI e deve registrar o SHA realmente executado, saúde do serviço e escopo habilitado. O runner sintético acima permanece exclusivo do ambiente isolado de testes.

No snapshot que fundamenta este documento, a PR NFCore #640 estava aberta e Draft. Não há nesta reconciliação declaração de deploy, grants/credenciais reais, flags produtivas, migração produtiva ou transmissão fiscal executados. Preservar T21/#639, #625, as branches concorrentes e o cronograma mestre.

## Limites internos e dependências de go-live

**Engenharia fora do alcance comprovado desta preparação:** ampliação do pack para preparação NFS-e, emissão/reconciliação S2S vinculadas à origem comercial, demais métodos/jurisdições e rotação operacional da chave. Serviços têm cadastro e classificação governados; não possuem preparação NFS-e neste pack. O runtime bloqueia ativação do registro em produção, que exige evolução e validação próprias. Nenhum desses itens deve ser chamado de mera homologação externa ou presumido concluído.

**Go-live externo/operacional:** dados e credenciais reais, habilitação contratual do módulo, autoridade humana fiscal real, homologações e autorizações aplicáveis à operação real. Esses requisitos não bloqueiam construção nem testes internos sintéticos; não são satisfeitos pela fixture.

**Certificação consolidada:** a revisão independente pelo Claude Code permanece reservada ao final de toda a V1.0. A entrega desta preparação não certifica o produto fiscal inteiro nem emissão real.

## Histórico das evidências

A CI #3798 certificou somente a fundação histórica em `bffc16f11a429a362644fda4ec59fde4f55f7456`. As candidatas intermediárias #3799/#3801 e #3802 tiveram falhas de lint, preservadas no histórico. A aprovação da implementação completa desta frente é a CI #3805 no SHA declarado na tabela; não reutilizar qualquer dessas execuções como certificação automática do novo HEAD documental.
