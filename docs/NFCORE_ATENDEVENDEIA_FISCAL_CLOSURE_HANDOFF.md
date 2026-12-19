> **CURRENT — 09/12/2026 — DONE_CERTIFIED_INTERNAL da reconciliação 1E:** PR #641 integrada em `a25c87aa57d0f33d7c9bc9505db031d28123180f`, árvore idêntica à candidata; [CI pós-merge #3921](https://github.com/faabio3131/nf-core-v001/actions/runs/48333204014) SUCCESS (8.126 Python PASS/1 skip, 127 Playwright, 31 frontend, 3 SDK; 47 etapas aprovadas), governança #3325 SUCCESS. A correção de recusa pré-dispatch e regressões estão aprovadas. A extensão de serviço ao pack SALES continua N2 própria; sem homologação operacional. Próxima frente única #639/T21. Sem deploy.

# HISTÓRICO — 09/12/2026 — UIR-001 1E, reconciliação seletiva final da #641

**Base de engenharia:** main `2212f820b9f5b5247dff1fd846b2482a39391a65`, #664 integrada, árvore `d7d800fea2beb917907230e867013e0e26151678`, CI pós-merge [#3919](https://github.com/faabio3131/nf-core-v001/actions/runs/48293498531) SUCCESS (8.124 Python, 1 skip, 127 Playwright, 31 frontend, 3 SDK; governança #3323 e Contabo #378 SUCCESS). HEAD histórico da #641 `30273674480cde9b6af6a04b08ca5a63f03fdad8` preservado como pai da nova candidata, sem force push, sem merge amplo do código legado. #639 protegida; production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` intacta. Nenhum parecer Gemini R2 fictício: auditoria independente consolidada ao final da V1.

## Current → Target / escopo congelado
Concluir reconciliação de 1E, não recriar o preparo de serviço nem reverter a arquitetura aprovada. A candidata histórica adicionava NFS-e ao contrato de venda e acoplava o ciclo de vida ao namespace. A main já contém o caminho neutro de serviço (#665–#669), origem de serviço e recuperação (#670), origem histórica de NF-e/NFC-e, provider pinado e recuperação legada (#671). O único delta funcional selecionado da #641 é a classificação da falha de schema determinística do gateway SEFIN como `NfsePreDispatchError`, antes do A1, assinatura ou I/O. Se a release mudar entre preview e claim, o serviço existente já finaliza localmente como rejeitado; não deve ficar preso em TRANSMITTING aguardando consulta de algo que não foi enviado. Preservar validações de perfil, autoridade, confiança, política, grant, readiness e o comportamento incerto após início de envio.

## Mapa de reconciliação dos 16 caminhos históricos

| Caminho #641 | Tratamento sobre a main certificada |
|---|---|
| contracts/v1/extensions/sales-governance.schema.json | SUPERSEDED: manter venda NF-e/NFC-e. Serviço tem contrato neutro em contracts/v2/schemas/service-preparation.schema.json; não alterar contrato legado. |
| docs/NFCORE_ATENDEVENDEIA_FISCAL_CLOSURE_HANDOFF.md | PRESERVED: histórico integral abaixo; atualizar este handoff como autoridade de continuidade da #641. |
| src/kordena_fiscal/application/service.py | ABSORBED: UoW/guardas #667/#670/#671, reserva e ciclo de vida existentes; não portar callback incompatível. |
| src/kordena_fiscal/gateway/nfse_nacional_homologation.py | SELECTED: envolver exclusivamente validate_sefin_dps_input em FiscalValidationError -> NfsePreDispatchError, mantendo tipos específicos dos demais guards. |
| src/kordena_fiscal/runtime/canonical_fiscal_composition.py | ABSORBED: composição canônica e chave de registro existentes; nenhuma nova chave ou composição paralela. |
| src/kordena_fiscal/runtime/fiscal_runtime.py | SUPERSEDED: envelopes internos tipados, admissões/grants/ações/readiness genéricos #665/#668/#670/#671; vedado despacho por namespace. |
| src/kordena_fiscal/runtime/governed_nfse_preparation.py | SUPERSEDED: nfse_preparation_core.py, governed_service_nfse.py, atomic_service_preparation.py e service_preparation_handler.py; não criar módulo legado. |
| src/kordena_fiscal/runtime/governed_sale_origin.py | ABSORBED: implementação neutra #671, prova pinada/HMAC e identidade histórica; legado/raw com limites documentados. |
| src/kordena_fiscal/runtime/governed_sale_review.py | SUPERSEDED: classificação de serviço na venda preservada; revisão reutilizável no núcleo neutro. |
| src/kordena_fiscal/runtime/governed_sales_bridge.py | SUPERSEDED: preparação de venda governada mantida; nenhuma flag específica de NFS-e em sales. |
| src/kordena_fiscal/runtime/provider_issuance_handler.py | ABSORBED: guardas genéricos e recuperação independente #670/#671; nenhuma autoridade fornecida pelo corpo. |
| src/kordena_fiscal/runtime/provider_operation_wiring.py | ABSORBED: handlers e seletores atuais, sem chave específica de consumidor. |
| src/kordena_fiscal/security/s2s.py | SUPERSEDED: identidade/grant/binding/pack e ação exatos, neutros ao consumidor. |
| tests/runtime/test_governed_sales_http.py | SUPERSEDED no opt-in NFS-e de vendas; manter test_service_review_policy_and_no_nfse_preparation e provas da venda. Ciclo de vida/revogação/replay #670/#671 cobrem os cenários relevantes; não copiar testes que exigem autorização vetada. |
| tests/runtime/test_p2_nfse_production_gate.py | ABSORBED: clock controlado e matriz builder/gateway já em main. SELECTED: dois testes de recusa local com estado persistido antes/depois do claim; nenhuma asserção existente alterada. |
| tests/web/test_native_nfse_preparation_http.py | ABSORBED: cenário Salto/Louveira já tem relógio fixo (JourneyDateTime, emissão 01/12 e prazo 16/01); preservar a prova e a janela legal. |

## Evidência de cobertura no código-base e novos gates
- `tests/runtime/test_uir_1c2b3_atomic_service_preparation.py`: reserva, conflito intermodelo, concorrência, rollback e replay SQLite/PG.
- `tests/runtime/test_uir_1c2b4_service_bridge_http.py` e `test_uir_1c2b5_pack_journeys.py`, `test_uir_1c2b5_service_closure.py`: fluxo HTTP autenticado, revisão reutilizável, tomadores múltiplos, quinto consumidor, cinco famílias, pack SALES/Kordena negados para serviço, matriz default fail-closed e emissão independente simulada.
- `tests/runtime/test_uir_1e_service_lifecycle.py`, `test_uir_1e_service_lifecycle_r2.py`, `test_uir_1e_governed_sale_origin.py`: origem, integridade, grants, revogação, provider, concorrência, resultado incerto, consulta independente e não retransmissão; preservar integralmente.
- `tests/contracts/test_v2_runtime_conformance.py`, `tests/product/test_service_preparation_sdk.py`, `sdks/typescript/tests/service-preparation.test.mjs`: contrato/SDK interno. CI #3919 certifica a base; nova candidata exige sua própria CI.
- Novas regressões em `test_p2_nfse_production_gate.py`: simular seleção datada antes do claim e após claim; usar SQLite real, request/grant sintéticos e selector real em data controlada. Antes: NfsePreDispatchError e READY_TO_TRANSMIT/RESERVED preservados. Depois: REJECTED durável, recovery_required falso, replay terminal, zero chamadas A1 e SEFIN. Não alterar asserções existentes; gates Ruff/Mypy, SQLite/PostgreSQL cumulativos, SDK, E2E e CI integral no novo HEAD ainda pendentes. Sem execução local integral comprovada.

## Contrato de entrega e limite de escopo
O contrato atual é `contracts/v2/manifest.json` (major 2, URLs /v1). Para consumidor com serviço declarado: POST /v1/services/preparations, `nfcore.service-preparation/v1`, use_case_id, fatos da operação, tomador inline, service_ref e review_ref aprovados; exemplo oficial do repo `contracts/v2/examples/prepareServiceSource.request.json`. SDK interno Python prepare_service, TypeScript prepareService. Depois, POST /v1/issuances com document_id e ação ISSUE independente; POST /v1/reconciliations para consulta de incerteza com ação RECONCILE independente. Nenhum payload contém autoridade/tenant fiscal/provider/segredo; identidade, cabeçalhos e chave de idempotência são validados no servidor. Preservar corpos legados rejeitados e as regras do contrato v2.

**DECISÃO APROVADA vigente (ADR-UIR-002, #649, seção 5/8):** SALES mantém SALE NF-e/NFC-e, não declara fiscal.service.prepare ou caso de serviço; o contrato antigo continua classificação-only para NFS-e. A implementação genérica de NFS-e foi provada sinteticamente para os packs autorizados e não representa autorização operacional do AtendeVendeIA. Novo caso de serviço SALES requer decisão N2 explícita e declaração própria, sem ressuscitar a #641 histórica ou inventar prontidão. A matriz real permanece vazia. Entrega deste bloco é reconciliação arquitetural e regressão do motor; não declarar integração NFS-e do consumidor, onboarding, staging autenticado real, homologação externa ou produção. Registrar eventual extensão SALES como escopo de decisão separado na issue existente #447, não criar PR paralela. Nenhum repositório consumidor, Command, pack, SDK ou contrato externo alterado nesta candidata.

## Aceite sequencial
Diff exclusivamente gateway, testes aditivos e documentação; base #664 certificada; preservar histórico, não alterar migrations, flags, catálogos, credenciais ou código concorrente. CI integral, governança, T2 efetiva, autorização específica e pós-merge verde. Revisão técnica de engenharia, auditoria final adversarial (Claude Code preferencial). Somente depois encerrar #641/1E no escopo reconciliado e retomar #639/T21. Não declarar conclusão da V1 ou comercialização por associação.

---

## HISTÓRICO INTEGRAL — candidata original de 02/12/2026

# NFCore × AtendeVendeIA — continuidade do fechamento fiscal interno

**02/12/2026 — em construção; sem certificação desta candidata.**

## CURRENT confirmado

- Repositório ativo `faabio3131/nf-core-v001`, main `f0cb6b44154a3bf415d7488f13553d703898d12c`, PR #640 integrada. CI pós-merge #46535257077 e governança #46535257015 SUCCESS. O nome histórico `kordena-fiscal-engine-v2` não foi resolvido pelo conector.
- Contraparte #44 AtendeVendeIA integrada em `fe33eb1e65c195428f88b1b22c91b74a68c5191b`: CI #46522999612 e qualificação cruzada #46522999099 SUCCESS, esta última pinada na engenharia NFCore `dcef6466`.
- #640 encerrou cadastro, revisão e preparação NF-e/NFC-e no pack SP/MG/BRL/PIX. Staging isolado implantado em 30/11, sem ativação e sem jornada positiva autenticada nesse ambiente. Gate documental posterior #46540068140 falhou por checklist interno incompleto; não ocultar.
- T21/#639 em candidata concorrente; preservada. C06 Command e construção AtendeVendeIA são responsabilidade dos respectivos agentes, fora deste bloco.

## Delta em validação

- Preparação governada Nacional NFS-e em homologação, uma linha de serviço doméstico, tributação ordinária com alíquota explicitamente revisada, sem deduções, retenções ou benefícios. Não infere pagamento.
- Opt-in `NFCORE_GOVERNED_NFSE_PREPARATION_ENABLED=true` dentro do runtime governado já restrito. OFF por padrão. Não habilitar no staging compartilhado ou produção antes dos gates.
- Reutiliza FiscalApplicationService, política National pinada, controle de provider, preaudit, numeração DPS durável e archive; revalida módulo, vínculo, revisão, material fiscal e provider antes da gravação, na mesma UoW. Reserva de fonte e chave HTTP compartilhada com NF-e/NFC-e. Contrato de resposta ampliado com nfse; exige alinhamento do consumidor antes de ativação, sem alterar seu repositório.
- Testes HTTP de opt-in, ausência de provider, persistência, replay após restart, conflito entre modelos, revogação e falta de ISSUE adicionados. **Não executados localmente**: estação Desktop Commander offline. CI oficial é a próxima evidência, não presumir aprovação.

## Pendências internas desta frente

1. Validar a candidata NFS-e nos gates Ruff/Mypy, SQLite/PostgreSQL, contrato e CI; corrigir qualquer regressão.
2. Ampliar o pack conforme autoridade fiscal comprovada (outros providers/regimes e métodos/jurisdições necessários), sem inferir tratamento nem alegar cobertura nacional.
3. Fechar emissão e reconciliação S2S vinculadas à origem/revisão, com grants separados, revalidação no despacho, recuperação de resultado incerto, idempotência e evidência de ciclo completo por modelo em ambiente sintético.
4. Validar implantação e jornada autenticada com identidades sintéticas, compatibilidade do consumidor e contrato entregue ao agente AtendeVendeIA; não confundir readiness com fluxo fiscal.
5. Reconciliar checklist #640 e prontidão produtiva/rotação de chave sem remover guardas, manter #639 e cronograma mestre intactos. Certificação independente consolidada Claude Code no fechamento V1.

Sem merge, deploy, credenciais/grants reais, mudança de main, produção, assinatura com A1 real ou transmissão fiscal. Homologações externas não bloqueiam construção interna.


## Continuidade 02/12/2026 — ciclo de vida fiscal vinculado à origem (candidata)

Baseline desta rodada: PR #641 HEAD `0f5493331eab873bb2d9bc77f5451337412baf4f`; main permanece `f0cb6b44154a3bf415d7488f13553d703898d12c`. Código de ciclo de vida e teste HTTP publicados até `542c7f6f2ec51821bb4d848d9b97916fa5b63609`.

- Recibo imutável de origem governada no ledger comercial já existente, com HMAC, escopo, binding externo, ID do documento, modelo e referência da revisão; reserva/commit na transação da preparação, sem nova tabela. Uma preparação anterior sem recibo não ganha autoridade de despacho automaticamente.
- Reutilização das rotas `POST /v1/issuances` e `POST /v1/reconciliations` e dos serviços de autorização/consulta existentes. Somente `document_id` é recebido nessa fronteira AtendeVendeIA. Identidade externa vem da autorização S2S, não do corpo.
- ISSUE e RECONCILE são grants distintos da preparação; para o host Atende exigem tenant/unidade exatos e homologação. Flags `NFCORE_GOVERNED_SALES_ISSUANCE_ENABLED` e `NFCORE_GOVERNED_SALES_RECONCILIATION_ENABLED` separadas, desligadas por padrão. Nenhum grant, flag real ou credencial foi provisionado. Não ativar antes dos gates.
- Emissão revalida origem, binding, módulo, revisão, política e catálogo no claim durável antes do despacho. O guard do application service impede o caminho genérico de transmitir um documento de venda Atende sem a autoridade requerida. Repetição de claim incerto não retransmite.
- Reconciliação consulta a autoridade configurada para resolver transmissão incerta, verifica origem/binding/módulo, e não transforma a revogação posterior de revisão em permissão para reenviar ou apagar histórico fiscal. Erros de conflito sanitizados.
- Teste HTTP sintético adicionado à suíte governada: flags desligadas, grant wildcard, ambiente produtivo, corpo indevido, origem ausente, resultado pendente, replay, revogação antes de novo despacho, recuperação após revogação e replay de consulta. Teste ainda **não executado**, inclusive seu trecho PostgreSQL. Não contabilizar como PASS.
- Limite desta execução: edição diretamente pelo GitHub; Desktop Commander offline durante atualização do computador. Consulta de workflows do SHA acima (pull_request e push) retornou zero registros; não há CI certificada. O conector disponível não expõe disparo de workflow novo. Verificar CI e estado de mergeabilidade, Ruff, Mypy, testes integrais, PostgreSQL, contratos e E2E no HEAD exato; corrigir falhas antes de liberar.
- Próximos itens internos: qualificar ciclo integral por NF-e/NFC-e/NFS-e (incluindo recuperação negativa/pendente, concorrência, segregação entre vínculos e integridade do recibo), ampliar packs NFS-e conforme autoridade existente, reconciliar contratos e entrega ao agente consumidor, validar staging sintético e atualizar checklist #640. Nenhuma integração, deploy, emissão real ou retomada T21 nesta rodada. Command e AtendeVendeIA permanecem intactos.
