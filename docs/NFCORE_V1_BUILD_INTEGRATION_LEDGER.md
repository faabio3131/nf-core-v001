> **CURRENT — 13/12/2026 — ERP-08 DONE_CERTIFIED_INTERNAL; ERP-09 em fechamento técnico, ERP-10 bloqueada.** Main `7ea8634a7e2447dd15fe035fa5a19fa4b57714d2` (#681, CI pós-merge #3998/gov #3402 SUCCESS); production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Única frente: PR #682 OPEN/DRAFT, branch `feat/nfcore-erp09-olist-v3-universal`. Candidata de código `0492bcc17315286f5f0ef47e0d44c97889fc5a75`: [CI #4006](https://github.com/faabio3131/nf-core-v001/actions/runs/49126257326) SUCCESS, governança #3410 e completude em Draft #1865/#1866 SUCCESS; 8.553 Python PASS, 1 skip preexistente fora dos cenários Olist (tests/runtime/test_p02_t02_fiscal_surfaces.py:397), 128 Playwright, 32 frontend, 3 SDK TS = 8.716 PASS; Ruff/Mypy 536 fontes, segurança, containers, restore e readiness PASS. Checkout sintético `3b5093ead6d1eb3ef9d27cc444d85ed89d673c33`, árvore `234f4ab8c5b498943b55cfffda526889bb19bd8b` idêntica à candidata testada. Composição autenticada interna, vault local OAuth versionado, captura/replay, revalidação de consentimento, mapeamentos complementares e limite por conta no processo implementados/testados no recorte sandbox; sem alegar quota distribuída, cofre produtivo, contrato externo integral ou homologação real. Reconciliação Markdown posterior altera somente documentação: novo HEAD requer CI/governança próprias, revisão de engenharia conclusiva, T2 efetiva, autorização específica de merge, árvore integrada e CI pós-merge. Não promover ERP-09 a DONE_CERTIFIED_INTERNAL antes desses gates. Auditoria independente global pelo Claude Code reservada ao final de toda construção V1. Master permanece 30/51 (58,82%), ERP 8/18 (44,44%), Central 22/22, externas 0/6; XLSX certificado ERP-08 preservado: `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP08_CERTIFICADA.xlsx`, SHA-256 `63d8760f82988ff5c4642c446c4705d6ccc93eeb692a6f3bbba711041564708a`, biblioteca `libfile_49ebed9386d88191b28194369887b5c7`. Preservar 7 abas/277 fórmulas quando reconciliar XLSX, OLIST-G01–G15, 51 internas/18 ERP/59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. Sem merge, deploy, chamadas reais ou ativação externa. [Decisão e checkpoint](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7675699372). CI #4007 SUCCESS no HEAD documental d0f483b25b7b2e2a798bb07b325bd145fd498954, árvore ff71766af864c7e6a9ce4f8f06ab08de14191478 idêntica ao checkout 8a13661bb33037c0173454ee83bc61f12359a13f; gov #3411 e Draft #1868 SUCCESS, 8.716 PASS/1 skip preexistente, Mypy 536. Revisão conclusiva identificou duas lacunas internas não exercitadas na CI: assinatura de coleta lenta comparada ao relógio inicial e conflito semântico da mesma versão em nova varredura por mudança do timestamp de captura. Correção cirúrgica candidata: relógio confiável de recebimento após coleta, sem ampliar janela HMAC, e recibo mínimo imutável de primeira captura por chave semântica na inbox existente, com precedência/conferência do fato canônico já consumido; sem segundo checkpoint ou store. Regressões slow-page (135s) e rescan em SQLite/PostgreSQL escritas. Não provar incremental/ordenação externa ou cotas distribuídas. Nova CI integral necessária; manter ERP-09 IN_PROGRESS e ERP-10 bloqueada, contadores e XLSX certificado preservados.

> **Decisão vigente do proprietário — 13/12/2026: auditoria independente global ao final da construção interna integral da V1, pelo Claude Code.** [Registro](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7675699372). A auditoria independente de encerramento da V1 é obrigatória antes da aprovação comercial final (Go/No-Go), não um gate independente repetido a cada PR, ERP ou T. Por bloco permanecem obrigatórios: DoD, revisão técnica de engenharia do diff/contratos/segurança, testes focais/integrados/adversariais e E2E aplicável, CI integral e governança no HEAD exato, T2 efetiva, autorização específica de merge, conferência da árvore, CI pós-merge e reconciliação documental. Corrigir todos os bloqueadores internos conhecidos antes de avançar; rastrear riscos e achados anteriores sem apagá-los ou declarar parecer inexistente aprovado. Na etapa final, auditoria adversarial independente de toda a V1 integrada, incluindo regressão e revisão dos achados acumulados, remediação integral e revalidação das correções; nenhum Go/No-Go positivo com bloqueadores abertos. Esta decisão não adia teste, revisão técnica, evidência fiscal/contábil, controle de segurança, homologação externa nem autorização humana exigíveis. Não confundir auditoria de software com prova independente de identidade, validação normativa, curadoria fiscal ou auditoria de dados. Os registros anteriores de Gemini/EGM por PR permanecem históricos, e sua exigência processual de auditoria de software por bloco fica superada somente quanto à periodicidade. Não altera travas, IDs, ordem de entregas, código, testes, produção ou permissões.

> **HISTÓRICO — 12/12/2026 — ERP-08 DONE_CERTIFIED_INTERNAL; ERP-09 em execução.** PR #681 MERGED na main `7ea8634a7e2447dd15fe035fa5a19fa4b57714d2`, HEAD autorizado `beadbac4b13860fcf904f428eb12ab0717096bbe`, árvore idêntica `69aebd948425434977b1231cd7a96f903b6a405e`. CI pré #3997, gov #3401, T2 efetiva #1853, [CI pós-merge #3998](https://github.com/faabio3131/nf-core-v001/actions/runs/48997639584) e gov #3402 SUCCESS. 8.479 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS = 8.642 PASS; Mypy 529; segurança, containers e restore PASS. Master 30/51 (58,82%), ERP 8/18 (44,44%), Central 22/22, externas 0/6. Master certificado `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP08_CERTIFICADA.xlsx`, SHA-256 `63d8760f82988ff5c4642c446c4705d6ccc93eeb692a6f3bbba711041564708a`, 45.734 bytes, biblioteca `libfile_49ebed9386d88191b28194369887b5c7`; 7 abas/277 fórmulas preservadas, validação estrutural, não visual. [Checkpoint de certificação](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7657271807) e [Master](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7657306089). ERP-09 autorizada e única frente ativa na branch `feat/nfcore-erp09-olist-v3-universal`: extrato oficial revisado Olist v3 pinado localmente (não OpenAPI bruto), cliente read-only TLS e OAuth wire, projeção ERP-02, registry/ingress sandbox ERP-03/06 e testes escritos. Candidata parcial, IN_PROGRESS; identidade externa conta/filial e persistência/renovação de tokens pendentes; polling/recovery interno e autoridade de consentimento/state escritos, nenhuma ativação real. Preservar OLIST-G01–G15, 51 internas/18 ERP/59 IDs, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. ERP-10 bloqueada; production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. PR #682: CI #4000 falhou somente no Mypy (tipo do parceiro); Ruff, governança #3404 e Draft #1856 PASS. Correção de tipagem, status comercial/origem explícitos, proteção de timeout OAuth e clock, autoridade interna persistida via binding/configuration receipts/CAS/RBAC/CSRF/MFA/audit e state OAuth de uso único escritos. Testes SQLite/PostgreSQL adicionados; nova CI obrigatória. Sem token store, OAuth live, webhook, escrita XML ou homologação real. Revisão da composição: criação reserva a chave canônica antes de lock histórico; autoridade persistida usa a mesma UoW de ingresso/revisão para evitar transação SQLite aninhada e serializar consentimento por revisão; teste integrado escrito em ambos bancos. CI #4002 SUCCESS em 12/12/2026 19h54 BRT, HEAD 90c0fc1c, árvore 1e2e9541 idêntica ao checkout d43ba182; 8.522 Python/PG PASS, 128 Playwright, 32 frontend, 3 SDK TS = 8.685 PASS/1 skip preexistente, Mypy 534, gov #3406 e Draft #1859 SUCCESS. Nova fatia: ciclo OAuth interno, vault AES-GCM versionado reaproveitado, lease/CAS de recibos sem tokens, verificação independente de identidade/permissões e pausa/revisão fail-closed; testes escritos SQLite/PostgreSQL, nova CI necessária. Sem prova do fornecedor real, sem composição produtiva. CI #4003 FAILURE no Ruff (B023, duas referências de loop no callback de refresh OAuth); Mypy/Pytest não executados. Correção mínima na candidata: functools.partial vincula refresh_token e now no instante da chamada, preservando lease/CAS, validação, fencing e tratamento de falha. Nova CI integral obrigatória; testes locais não comprovados. Master 30/51, ERP 8/18, ERP-10 bloqueada; sem merge/deploy ou chamadas externas reais. CI #4004/Gov #3408/Draft #1862 SUCCESS no HEAD 3cb49739 (correção B023). Nova fatia candidata: fonte autenticada interna integra OAuth/GET/página/enriquecimento/captura ERP-06 com revalidação de seleção a cada leitura, permissão explícita de produto para vendas e prova independente para contato. Limites por conta no processo: cap configurável deslizante, serialização, headers/reset/429 fail-closed; sem retry cego. Mapeamento complementar documentado de fantasia e endereço; pagamentos/marketplace/referências fiscais incompletos continuam bloqueados. Testes novos SQLite/PostgreSQL e wire sintético escritos; nova CI obrigatória. Sem alegar quota distribuída, cofre produtivo ou homologação real. Master 30/51, ERP 8/18, ERP-10 bloqueada. Revisão adicional ERP-09: bloquear construção de pull desativado/produção antes de qualquer replay, redigir falha na criação da conexão e provar concorrência de instalações da mesma conta, 429 antes de completar página e recuperação sem avançar cursor; novos testes escritos. CI #4005 passou Ruff/Mypy no HEAD anterior afca32ae; nova certificação integral necessária para esta correção. Sem alteração de escopo ou promoção de contadores.

> **HISTÓRICO — 12/12/2026 — ERP-07 DONE_CERTIFIED_INTERNAL; ERP-08 em execução.** #680 MERGED na main `989da84ba58ee7244609a9ddff971efea29d6660`, candidata `a03a5b31ec272202e0b07fcea153765c6b180a12`, identidade de conteúdo confirmada. CI pré-merge #3990, gov #3394, T2 efetiva #1842, [CI pós-merge #3991](https://github.com/faabio3131/nf-core-v001/actions/runs/48920870403) e gov #3395 SUCCESS. 8.455 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.618 PASS), Mypy 528, 48 passos PASS/1 skip RFB cache HIT; auditorias de dependências verdes. Master 29/51 (56,86%), ERP 7/18, Central 22/22, externas 0/6. ERP-08 autorizada e única frente ativa na branch `feat/nfcore-erp08-bling-universal`: fatia nativa inicial, manifesto Bling v3 pinado e registry fechado, projeção da instalação canônica, gates de webhook/worker/OAuth ativo, provas SQLite/PostgreSQL escritas. CI inicial #3992 FAILURE em `057c1b1a7f800ebf1b912ca22a72222bac052e0d`: 8.462 Python PASS, 1 FAIL (ADR-UIR-001 por comparação literal de namespace no novo adaptador), 1 skip preexistente; Ruff/Mypy PASS. Correção na candidata: derivar namespace do binding canônico da instalação, preservar resolução exata/revisão e adicionar regressão de binding ausente/divergente; baseline e gates intactos. CI #3993, gov #3397 e completude Draft #1844 SUCCESS em `3e52a20866dc786ae81e7b9dd9858c4a76c0b815` (8.463 Python PASS/1 skip, 128 Playwright, Mypy 529). Nova fatia candidata: bootstrap OAuth e revalidação da instalação/revisão na recuperação, S2S de resultado ligado ao modo multi-instalação pela rota existente; testes escritos, nova CI exigida. Terceira fatia: state OAuth vinculado à revisão, CAS de refresh/revogação, revalidação do receipt de retorno, gates de manifesto no legacy, host S2S exato e fixture versionada; nova CI cumulativa e revisão de evidências necessárias. Não promover a certificação ou contadores. Auditoria completa de composições/ciclo/capacidades, T2, autorização e pós-merge pendentes. Pin OpenAPI histórico preservado; drift externo não comprovado nesta sessão. ERP-09 bloqueada. Master XLSX corrente (ERP-08 EM VALIDAÇÃO): `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP08_EM_VALIDACAO.xlsx` SHA-256 `0b7158aa3ea7515f8e960f76b66b0a4965b71aa40d607c7a5d3234befbced89f`, 45.728 bytes, biblioteca `libfile_74737cab6b64819186b95ed6b4f97225`; referência à candidata técnica `483d5db0d5eb867b3e7d7f31ee4579e1a1856bf9` e CI #3995, sem promoção de estado. Base certificada anterior `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP07_CERTIFICADA.xlsx` SHA-256 `b09831666e7532f7d631a18eaf69f3ed10a8276d2102dd347b7b16f6f9855730` preservada. 7 abas, 277 fórmulas preservadas, 0 violações de trava; auditoria estrutural, sem inspeção visual no Excel. [Checkpoint documental](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7652223915). Preservar OLIST-G01–G15, 51 internas, 18 ERP, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Sem deploy. CI #3996 SUCCESS em `a89820ed4d924eba910bfd40045b3145885abc77` (8.473 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS = 8.636 PASS; 529 fontes Mypy; árvore testada idêntica à candidata; gov #3400 e completude Draft #1849 PASS). Auditoria do caminho multi-instalação identificou lacuna: a prova positiva antiga substitui scoped_factory e não verifica toda a composição; após GET, BlingProcessingHandler não revalidava antes de persistir snapshot ou despachar emissão. Correção mínima: revalidar binding existente após GET no intake e imediatamente antes do despacho fiscal; teste real da composição com OAuth/HMAC/Portal/RBAC/CSRF/outbox/GET/PATCH, transportes externos simulados e pausa durante GET de intake e de emissão, em SQLite/PostgreSQL. Nova CI e revisão obrigatórias; não promover T2 nem contadores.

> **HISTÓRICO — 11/12/2026 — ERP-06 DONE_CERTIFIED_INTERNAL; ERP-07 em execução.** #679 MERGED na main `5e830f0e1f8d26defd2782eee2982fa143fd5523`, candidata `62cabe0b8194a7faae1a452e3666f6ec9bd1efab`, identidade de conteúdo confirmada. CI pré-merge #3971, gov #3375, T2 efetiva #1821, [CI pós-merge #3972](https://github.com/faabio3131/nf-core-v001/actions/runs/48887774695) e gov #3376 SUCCESS. 8.440 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.603 PASS), Mypy 525, 48 etapas PASS/1 skip RFB cache HIT. Master 28/51 (54,90%), ERP 6/18, Central 22/22, externas 0/6. ERP-07 autorizada e única frente ativa na branch `feat/nfcore-erp07-sdk-certification-sandbox`: SDK offline e CLI de candidatos declarativos, comparação de versões, template/fixture versionados, mapping ERP-05 pinado, transportes simulados de pull e mirror, provas escritas de onboarding/upgrade/credenciais ERP-04/HTTP/dedupe/worker/recuperação em SQLite/PostgreSQL e guia reproduzível. CANDIDATE_UNCERTIFIED: CI #3973 inicial passou Ruff/Mypy, governança #3377 e completude Draft #1822, cancelada durante ampliação; CI integral, revisão de evidências, T2 efetiva, autorização e pós-merge pendentes. ERP-08 bloqueada. Preservar OLIST-G01–G15, 51 internas, 18 ERP, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Sem deploy.

> **HISTÓRICO — 11/12/2026 — ERP-05 DONE_CERTIFIED_INTERNAL; ERP-06 em execução.** Main `88332a233073fb1066c8419b4dfa7acd0268a97e`, #678 MERGED com identidade da candidata, CI pré-merge #3939/gov #3343, T2 efetiva #1785, [CI pós-merge #3940](https://github.com/faabio3131/nf-core-v001/actions/runs/48701316002)/gov #3344 SUCCESS. 8.389 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.552 PASS), Mypy 519, auditorias de dependências verdes. Master 27/51 (52,94%), ERP 5/18, Central 22/22, externas 0/6. ERP-06 em candidata #679: ingresso HTTP autenticado opt-in, mapping ERP-05, dedupe e evidência histórica, páginas/checkpoint/pull, worker de revisão com retry/DLQ e espelho fiscal arquivado, capability outbound separada; testes SQLite/PostgreSQL/E2E escritos. Fundação CI #3941 SUCCESS (8.567 PASS); ampliação CI #3952 falhou no Ruff, correções publicadas, novo SHA ainda não certificado. CANDIDATE_UNCERTIFIED: verificar provas integrais e lacunas de composição das autoridades antes do fechamento; sem presumir compatibilidade real. Limites e gates conforme [handoff](NFCORE_ERP06_SYNC_INGRESS_HANDOFF.md). ERP-07 bloqueada. Preservar OLIST-G01–G15, 18 ERP, 51 internas, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15 e N2 SALES. XLSX ERP05_CERTIFICADA atualizado: 27/51, ERP-06 EM EXECUÇÃO. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Sem deploy.

> **HISTÓRICO — ERP-04 DONE_CERTIFIED_INTERNAL; ERP-05 em candidata.** Main `0c2ef837e0a650344ba3a993e54ef52785a92d79`, #677 MERGED, conteúdo idêntico à candidata; CI pré-merge #3937, gov #3341, T2 #1779, [CI pós-merge #3938](https://github.com/faabio3131/nf-core-v001/actions/runs/48676367837) e gov #3342 SUCCESS. 8.307 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.470 PASS), Mypy 518; 48 passos PASS/1 skip condicional RFB HIT. Master 26/51 (50,98%), ERP 4/18, Central 22/22, 0/6 externas. ERP-05 autorizada: mapping fechado v1, pin de bytes/manifesto/contrato/configuração e operação, transformação estrutural reversível, precisão, proveniência, revisão redigida de incompletos/drift, validação ERP-02 e autoridade ERP-03, sem inferência/cálculo fiscal. Testes escritos com dois ERPs sintéticos; execução local não comprovada. IMPLEMENTED_NOT_CERTIFIED até CI integral, governança, T2 efetiva, autorização específica e pós-merge. ERP-06 bloqueada. Preservar OLIST-G01–G15, 18 ERP, 51 internas, 59 IDs históricos, ERP-16 antes de ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. XLSX certificado ERP-04 26/51; não promover antes da certificação ERP-05. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Sem deploy.

> **HISTÓRICO — 10/12/2026 — ERP-03 DONE_CERTIFIED_INTERNAL; ERP-04 em candidata.** Main `0f4c23d63cccf94e2d87a299c7556631d32005c6`, árvore `fc0de6fbb9a060a396aa759257fb8c3a28de9b4b`; #676 MERGED por autorização expressa. CI #3935, gov #3339, T2 #1776 e [CI pós-merge #3936](https://github.com/faabio3131/nf-core-v001/actions/runs/48628888318)/gov #3340 SUCCESS. 8.238 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.401 PASS), Mypy 517, 48 passos PASS/1 skip condicional, RFB HIT; auditorias base/extra verdes. Master 25/51 (49,02%), ERP 3/18, Central 22/22, 0/6 externas. ERP-04 autorizada e em candidata: ports OAuth2/JWT, API key/mTLS, grant de consentimento escopado, vault e secret bindings existentes (pin/revisão), egress governado, S2S, administração de rotação/revogação com sessão/RBAC/MFA/CSRF/CAS, testes sintéticos e persistência SQLite/PostgreSQL. Desativado por padrão, apenas sandbox test/dev e homologation; nenhum transporte real ou novo cadastro/autoridade. IMPLEMENTED_NOT_CERTIFIED até CI, T2, merge específico e pós-merge; ERP-05 bloqueada. Provedores concretos, credenciais, transporte e homologação externos depois conforme etapas; não presumir compatibilidade. Preservar OLIST-G01–G15, 18 ERP, 51 internas, 59 IDs históricos, ERP-16 antes de ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. Atualizar XLSX somente conforme evidência. Sem deploy.

> **HISTÓRICO — 10/12/2026 — ERP-02 DONE_CERTIFIED_INTERNAL; ERP-03 em candidata de implementação.** Main `592eae0967a410e418592d32c3691efda01a37cf`, árvore `8153668b63753733cf2c4f7675a5861e0fb18f86`, #675 MERGED por autorização expressa, CI pré-merge #3933/T2 #1773/gov #3337 e [CI pós-merge #3934](https://github.com/faabio3131/nf-core-v001/actions/runs/48532192666)/gov #3338 SUCCESS. 8.190 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS, 8.353 PASS, 47 passos PASS/1 skip condicional, Mypy 516 fontes, RFB HIT. Master 24/51 (47,06%), ERP 2/18, Central 22/22, 0/6 externas. ERP-01 #673 e complemento #674 certificados, OLIST-G01–G15 preservadas. ERP-03 autorizada: manifesto versionado, catálogo imutável por provider/product/version, resolução de instalação via port da autoridade canônica, runtime sintético declarativo (somente validação de fatos ERP-02, desativado por padrão e vedado em ambiente fiscal production), Bling referência pinada sem despacho; extra erp nas imagens API/Worker e auditoria adicional sem remover gate base. IMPLEMENTED_NOT_CERTIFIED: CI, T2, merge específico e pós-merge pendentes; ERP-04 bloqueada. Sem segundo cadastro de instalação, auth, banco, API de emissão, motor fiscal ou transportes. Dependências externas registradas para depois de toda construção, contratos por capacidade fail-closed, auditoria independente final. Preservar 18 ERP, 51 internas, 59 IDs históricos, ERP-16 antes de ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. XLSX 24/51, ERP-03 em execução, não promover antes de certificação. Sem deploy.

> **HISTÓRICO — 10/12/2026 — ERP-01 DONE_CERTIFIED_INTERNAL; complemento Olist #674 integrado e certificado; ERP-02 em candidata de implementação.** Main `ad0f3e1795d82595769dabb47f27a5f33011d028`, árvore `eacfb9f03f652e4d6afe0ab765db9c0312157c49`, #674 MERGED, [CI pós-merge #3930](https://github.com/faabio3131/nf-core-v001/actions/runs/48461373915) SUCCESS, gov #3334 SUCCESS (8.127 Python, 128 Playwright, 32 frontend, 3 SDK TS; 8.290 PASS/1 skip preexistente; 47 passos PASS/1 skip cache RFB HIT, Mypy 515 fontes). ERP-01 #673 certificada por CI #3928 e gov #3332, T22 #672 por CI #3926; Central 22/22, Master 23/51 (45,10%), ERP 1/18, 0/6 externas. #674 preserva OLIST-G01–G15 e não é entrega extra. ERP-02 autorizada: contrato facts v1, schemas fechados, validador executável, vínculo canônico, 14 fixtures e provas negativas de contrato; sem endpoints ou efeitos novos, sem duplicar Bridge v2.0.0 (/v1/). IMPLEMENTED_NOT_CERTIFIED: testes remotos, T2, autorização específica e pós-merge pendentes; ERP-03 bloqueada. As dependências de homologação, credenciais e conexões reais ficam registradas para após toda a construção; lacunas de contrato específicas continuam fail-closed. Preservar 18 ERP, 51 internas, 59 IDs históricos, ERP-16 antes de ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. XLSX referência do Dot de 10/12, ERP-01 entregue e ERP-02 em execução quando candidata publicada; não promover percentuais até certificação. Sem deploy, migrações, clientes ou efeitos fiscais.

> **HISTÓRICO — 09/12/2026 — T22 DONE_CERTIFIED_INTERNAL; ERP-01 em candidata de auditoria arquitetural.** Main `80156b3e7186ed0b2cc8ba6d426902ce0115272c`, árvore `fce4b904e187db5b2e1d029b975af689989bcd18`, #672 MERGED. [CI pós-merge #3926](https://github.com/faabio3131/nf-core-v001/actions/runs/48416230818) SUCCESS (8.127 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS; 47 etapas PASS/1 skip cache RFB HIT; Mypy 515 fontes), gov #3330 SUCCESS. Central T01–T22 22/22 no escopo interno; Master 22/51 (43,14%), não prontidão comercial. T22 comprovada por testes HTTP/PostgreSQL reais e Playwright com transporte simulado, não homologação externa. ERP-01 autorizada pelo proprietário: inventário CURRENT, ADR-ERP-001, fronteiras, matriz por produto/versão, threat model, critérios de escala propostos. Bridge contrato v2.0.0 em URL /v1/, v1 superseded; reutilizar control plane, packs, vault, Bling, UoW, inbox/outbox e Core; nenhuma duplicação. ERP-01 IMPLEMENTED_NOT_CERTIFIED (artefatos de design), CI/T2/merge específico/pós-merge pendentes; ERP-02 bloqueada. Preservar 18 entregas ERP, sequência ERP-16 antes de ERP-13, T23 após ERP-15, 59 IDs históricos, 51 internas, 6 externas, #613/#616/#593 e N2 SALES. XLSX: registrar T22 ENTREGUE com CI, ERP-01 EM EXECUÇÃO, sem antecipar certificação. Auditoria independente consolidada final. Sem deploy, alteração de código de produção, DDL, credenciais ou efeito fiscal real.

> **HISTÓRICO — 09/12/2026 — T21 DONE_CERTIFIED_INTERNAL; T22 em validação integrada por reaproveitamento.** Main `6b8d25fae49a7c052bb824f35ff7181cda3cc902`, árvore `6c488138756861bfe4e289d055d4aefd1da61a95`, #639 MERGED, [CI pós-merge #3923](https://github.com/faabio3131/nf-core-v001/actions/runs/48355080762) SUCCESS (8.127 Python, 1 skip, 128 Playwright, 32 frontend, 3 SDK; 47 etapas PASS/1 skip cache); governança #3327 SUCCESS. T16–T19 e #625-01..05 já integradas e certificadas; não reconstruir. T22 é validação dos seis blocos, não novo motor ou nova UI. Reutilizar os testes existentes e acrescentar somente provas das lacunas de composição HTTP/PostgreSQL. T22 IMPLEMENTED_NOT_CERTIFIED na candidata, CI própria, T2 efetiva, merge específico autorizado e pós-merge obrigatórios; ERP-01 bloqueada até esse fechamento. Master 21/51 calculado após T21, XLSX ainda sem sincronização neste commit; não alterar IDs, fórmulas, gates ou B13/B14 por inferência. #613/#616/#593 e N2 SALES preservadas. Sem alteração de código de produção, migrations, workflows, flags produtivas, deploy ou efeito fiscal real. Auditoria independente global ao final da V1. [Checkpoint e auditoria](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7560800899).

> **HISTÓRICO — 09/12/2026 — #641 DONE_CERTIFIED_INTERNAL; T21 única candidata ativa (#639).** Main `a25c87aa57d0f33d7c9bc9505db031d28123180f`, árvore `0d5bcb652fcec5b99be80895b6c0fa5be6b2c31e`, [CI pós-merge #3921](https://github.com/faabio3131/nf-core-v001/actions/runs/48333204014) SUCCESS (8.126 Python PASS/1 skip, 127 Playwright, 31 frontend, 3 SDK; 47 etapas aprovadas), governança #3325 SUCCESS. #664 consolidada, #653/#642 absorvidas; #641 encerrada no escopo reconciliado. SALES permanece NF-e/NFC-e conforme ADR-UIR-002, novo caso de serviço exige N2 própria. #625 CLOSED, B13 liberada para registro pelo proprietário; #639 atualizada sobre main certificada, histórico `673e81218ed1f9de1bca4440a133ca774447fb7b` preservado. Central única no Portal, recuperação em homologação interna, biblioteca T20 imutável com exclusão lógica, filtros de unidade/competência e APIs canônicas. Causa #3797: teste do assistente abrangia todo o sufixo do JS e confundia leitura de permissões da Central com autoridade enviada; delimitar assistente/renderizador, manter as asserções e guarda de markup, adicionar prova T21. [Handoff T21](NFCORE_T21_ECONOMY_PORTAL_HANDOFF.md). T21 IMPLEMENTED_NOT_CERTIFIED até CI própria, T2, autorização e pós-merge; T22 bloqueada. Master 20/51 neste checkpoint histórico da Central; XLSX não alterada. Uma frente ativa, auditoria independente final, produção `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada, sem deploy ou efeito fiscal. Os registros anteriores abaixo são históricos nos fatos superados.

> **HISTÓRICO — 09/12/2026 — #664 DONE_CERTIFIED_INTERNAL; #641 reconciliação final em candidata.** Main `2212f820b9f5b5247dff1fd846b2482a39391a65`, [CI pós-merge #3919](https://github.com/faabio3131/nf-core-v001/actions/runs/48293498531) SUCCESS (8.124 Python, 1 skip, 127 E2E, 31 frontend, 3 SDK), governança #3323 e Contabo #378 aprovadas. Consolidação documental encerrada; somente #641 e #639 abertas. Retomar a #641 na própria branch sobre esta base, preservar HEAD histórico e absorver seletivamente os 16 deltas: motor neutro #665–#669 e guardas #670/#671 já integrados; candidato remanescente de gateway classifica recusa certa de schema antes do A1/I/O e adiciona duas regressões duráveis. [Mapa integral e contrato de entrega](NFCORE_ATENDEVENDEIA_FISCAL_CLOSURE_HANDOFF.md) contém escopo, provas e pendências. CI do novo HEAD, T2, merge autorizado e pós-merge ainda obrigatórios. SALES continua NF-e/NFC-e conforme ADR-UIR-002; caso de serviço novo exige N2 declarativa, sem promover readiness. #639/T21 é a próxima frente após fechamento 1E; T22 permanece bloqueada pela T21. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` intacta; publicação anteriormente autorizada depende dos gates do host. Auditoria independente apenas ao final da V1. Snapshots abaixo históricos quanto aos fatos supervenientes; sem mudar percentuais, checkboxes, IDs, flags ou ordem canônica.

> **HISTÓRICO EXECUTIVO — 09/12/2026 — reconciliação única de PRs e documentação.** Main `aa852ea75df5a409f47fb5bb4f4b0c3dcaca29a1`: #671 integrada, árvore idêntica à candidata; [CI pós-merge #3917](https://github.com/faabio3131/nf-core-v001/actions/runs/48235278836) SUCCESS (8.124 Python, 1 skip, 127 Playwright, 31 frontend, 3 SDK TS), governança #3321 SUCCESS. As duas primeiras fatias de 1E (#670/#671) estão integradas e com CI pós-merge aprovada; o fechamento cumulativo 1E ainda depende da reconciliação da #641. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`: promoção autorizada, ainda não executada, requer gates do host e publicação cumulativa. #625 encerrada, #638 certificada, T21 liberada desde 30/11, mas #639 ainda não integrada (CI frontend reprovada). Não promover percentuais nem checkboxes sem evidência. Fonte única da fila e dos deltas: [ledger de reconciliação CURRENT](audit/NFCORE_PR_RECONCILIATION_LEDGER_CURRENT.md) e [issue #447](https://github.com/faabio3131/nf-core-v001/issues/447). Os snapshots abaixo são históricos para os fatos substituídos por esta nota.

> **Disciplina de execução aprovada pelo proprietário:** uma frente interna ativa por vez; concluir bloco, testes integrais, governança, T2, autorização específica de merge, CI pós-merge e atualização de AGENTS/cronograma/ledger/handoff antes de iniciar outra. A #664 consolida a documentação das #653/#642 e o fechamento comprovado da #671; depois reconciliar #641 seletivamente (sem portar arquitetura antiga), então retomar #639/T21 e a ordem canônica subsequente. Curadoria externa #593 e publicação governada não autorizam atalhos nem bloqueiam a construção independente. Sem novas auditorias independentes por PR; auditoria adversarial global de toda a construção V1 pelo Claude Code, obrigatória antes do Go/No-Go comercial; decisão reafirmada em 13/12/2026. Não tratar CI verde como homologação ou aprovação comercial.

> **HISTÓRICO OPERACIONAL — 06/12/2026 13:35:05 BRT — #663 publicada; WEB_CERTIFICATION_PASS / OWNER_ACCEPTED; CRON_RELEASE_PASS.** Base de engenharia: main `6c054146875cfdc401026905396db87702970f91`; production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`; árvore comum `ab9777cf6ed7f1acbea7f9cac6517facf6d92603`. [CI production #47659020906](https://github.com/faabio3131/nf-core-v001/actions/runs/47659020906) SUCCESS, 7.592 Python (1 skip preexistente), 31 frontend, 127 Playwright; [#654](https://github.com/faabio3131/nf-core-v001/issues/654#issuecomment-7459937406) 92/92 Web e aceite formal. Causa do preflight anterior: consulta Compose sem overlays/perfil/referência da identidade montada; configuração efetiva 3/3 hashes iguais, rollback 3/3, saúde 4/4, schema READ_ONLY CURRENT e checksum do dump 243 entradas PASS. Freeze retirado sob lock às 13:33:41 BRT. Ciclo natural 13:35 observado cron→sh→flock→deploy.sh, FETCH_HEAD atualizado, marker/HEAD e containers invariantes, log sem delta, smoke/HTTPS PASS; sem publicação, restart ou DDL. Consulta independente exit 0 confirmou cron ativo e freeze ausente. [Prova operacional #447](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7460862237); detalhes e limites no [handoff #654](NFCORE_654_WEB_CLOSURE_HANDOFF.md). Próximo bloco: **UIR-001 1C-2b-1**, somente admissão PREPARE/extension, packs, preflight, schema/queryCapabilities e testes, sem rota ou antecipação das fatias 2b-2..5; [ADR-UIR-002 #649](https://github.com/faabio3131/nf-core-v001/pull/649) N2 e pós-merge certificados. Preservar #639/#641/#642/#653, #661/#662, SISTEM, A1, fiscal v23, Cakto v3 e flags. Sem Etapa B/v24–26, emissão real ou deploy por este bloco; auditoria integral independente Claude Code ao final. Este CURRENT prevalece apenas na frente Web/operacional e não altera estados/IDs/ordem/percentuais/checkboxes das demais trilhas.

> **HISTÓRICO operacional — promoção Contabo de 04/12/2026.** A matriz da promoção distingue a funcionalidade no Git, o ensaio e o produto Web efetivamente publicado. As contagens da construção seguem seus critérios anteriores. [Matriz de evidências e SHAs](operations/NFCORE_PROMOTION_MAIN_TO_PRODUCTION_P0_2026-12-04.md) · [estado vivo da promoção](https://github.com/faabio3131/nf-core-v001/pull/651).

> **HISTÓRICO — 29/11/2026 — T20 DONE_CERTIFIED_INTERNAL; #625-01/02/03 certificadas; #625-04 em validação.** #632 pós-merge CI #46163053756/gov #46163053849 SUCCESS; #633 integrada em `863d9300c66e2610f08d5cb7d9fe84c2fc8744f4`, CI #46187557927 44/44 e gov #46187557905 6/6 SUCCESS. [PR #637](https://github.com/faabio3131/nf-core-v001/pull/637) Draft. R1 reprovou 2408aa6a; remediação P1/P2 em `23f925431c71d61b22e91afa440d5de82b2f8401` aprovada nas CI PR #46278775989 e push #46278769704 (44/44, 7434 Python, 30 frontend, 90 E2E, Mypy 494, um skip preexistente). R2 preparatória: 16/30 partes, 85/96 arquivos, 88/107 segmentos lidos integralmente sem truncamento; restante de logs/SBOM/referências pendente. R1-P3-01/02a/02b, metadata PEP 639 de P3-03 e testes de ausência de lote fechado por recibo/hash R2-P3-05 publicados em `dce1f456be7c5c9f33ac2c8a5e11e5f71572e8d3`; CI #46305016684 e #46305011768 em validação na consulta; esta revisão adiciona cobertura do leitor histórico, compatibilidade de prazo terminal e falha explícita se reaparecer aviso Pydantic tenant_id na concorrência. Causa do aviso intermitente ainda não certificada; não ocultar warnings nem presumir nova licença. R2-P2-DOC: HEAD/árvore desta revisão identificados por Git e registrados na PR/issue após o commit, sem SHA autorreferencial. XLSX de validação deve manter 20/51, B13=PENDENTE, B14 vazia e zero violações. Novo HEAD exige sua própria CI e revisão R2 final. UX/artefatos Push devem ter inventários e evidências originais separadas, sem ZIP entregue ao auditor. #625-05 e exclusão do dossiê dos agregados obrigatórias pré-T21; T2 efetiva, autorização específica, merge e pós-merge pendentes. [Issue #625](https://github.com/faabio3131/nf-core-v001/issues/625) fonte canônica do estado atual. Nenhuma dependência externa bloqueia construção; sem merge/deploy/efeito fiscal real.

> **HISTÓRICO — 29/11/2026 — T20 DONE_CERTIFIED_INTERNAL; #625-01/02/03 certificadas; #625-04 em validação.** #632 CI pós-merge #46163053756 e gov #46163053849 SUCCESS; #633 integrada em `863d9300c66e2610f08d5cb7d9fe84c2fc8744f4`, CI #46187557927 44/44 e gov #46187557905 6/6 SUCCESS. A [PR #637](https://github.com/faabio3131/nf-core-v001/pull/637) continua Draft. Candidata histórica `39be91b2c240b112b94bc682ab4065cea07e6230`: CI PR #46219949756 e push #46219945348 SUCCESS, 7.421 Python, 30 frontend, 90 Playwright, 1 skip preexistente. Regressões PG de partições incompatíveis ±1 publicadas em 789057dc; restauração parcial com proveniência por liquidação e múltiplos componentes em 8e4969e1; Mypy identificou colisão de variável em #46265800981, corrigida no código `4336881853ab011c11d7ae4d485af843c4e1e43e`. Nova CI desse código #46266056082 em execução na consulta, gov #46266056057 SUCCESS; não reutilizar CI histórica como certificação. Esta reconciliação documental cria um novo HEAD, sujeito à própria CI e revisão segregada. XLSX R2 versionado em Biblioteca /NFCore  Commercial Launch/NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-29_625_04_validacao_R2.xlsx; SHA-256 6d07d7ed8b33552b3f69708d98bd4a813fea2305ae0e7184228505c339d34a0c, 277 fórmulas e caches preservados, B13=PENDENTE, B14 vazia, 20/51 e zero violações. Este CURRENT prevalece sobre checkpoints datados anteriores. #625-04 exige CI final, revisão segregada, T2 efetiva, autorização específica, merge e pós-merge; #625-05 e exclusão do dossiê dos agregados obrigatórias pré-T21. Preparação técnica permitida sem integração fora de ordem. [Issue #625](https://github.com/faabio3131/nf-core-v001/issues/625) governa evidências atuais. Nenhuma dependência externa bloqueia construção interna; sem homologação, efeito fiscal real ou deploy.

> **HISTÓRICO — 28/11/2026 — T20 DONE_CERTIFIED_INTERNAL; #625-01/02 certificadas; #632 MERGED_PENDING_POST_MERGE_CERTIFICATION; #625-03 em validação.** T20 #628/#629 certificadas, #626 CLOSED. #625-01 #630 e #625-02 #631 tecnicamente certificadas; evidências completas no snapshot anterior e [issue #625](https://github.com/faabio3131/nf-core-v001/issues/625). Reconciliação [#632](https://github.com/faabio3131/nf-core-v001/pull/632) integrada por autorização expressa no HEAD `b9bba7486694584c81a36c9aa286298f5667dfad`, main `356fa7157b13491d5bf223ec0adecdeb8f2162f0`, árvore idêntica `3f671e58021f8fc90f243f23aff2b4e184df1eb4`, pré-merge CI #46094707374, gov #46094707417, T2 efetiva #46142710543 SUCCESS (44/44, 7.372 Python, 30 frontend, 90 Playwright). [CI pós-merge #46163053756](https://github.com/faabio3131/nf-core-v001/actions/runs/46163053756) e [gov #46163053849](https://github.com/faabio3131/nf-core-v001/actions/runs/46163053849) iniciadas; verificar conclusão real no GitHub antes de certificar. [#633](https://github.com/faabio3131/nf-core-v001/pull/633) Draft, #625-03 pré-CI #46096435573 SUCCESS no HEAD histórico `31fb598fa45721afab280e949d343a1db5626b37`, 44/44, 7.383 Python, 1 skip fora do escopo, 30 frontend, 90 Playwright, governança #46096435620 SUCCESS. Candidata atual incorpora a base documental e correção da memória de taxas: T17 quantiza, T18 conserva, T19 rejeita reserva incompatível, diagnóstico usa memória autenticada da valoração de origem e confere o valor original; ausência/inconsistência não vira zero. Não redistribuir centavos, não alterar histórico, não revalorar por mês corrente; revisão de replay histórico dependente da tabela e transições de revaloração em #625-04. Nova CI, revisão segregada, T2, autorização específica e pós-merge obrigatórios; conferir HEAD/base na issue. **ORDEM DO PROPRIETÁRIO (27/11): 100% da construção V1 sem dependência externa.** Nenhuma resposta, contador, autoridade fiscal, certificado, credencial, homologação ou serviço de terceiros pode bloquear desenvolvimento, integração, testes ou certificação interna. Implementar adaptadores reais e validar contratos versionados, fixtures, simuladores e cenários sintéticos, incluindo falhas e recuperação; não inventar contratos nem substituir implementação por mocks. Registrar validações externas como EXTERNAL_BLOCKED com escopo e responsável, apenas gates de operação real aplicáveis. Revisão técnica independente/segregada e qualidade internas não dispensadas; não depender exclusivamente de fornecedor externo de IA, reconciliar gates específicos formalmente, sem presumir aprovação. A diretriz prevalece sobre snapshots que exigiam decisão contábil/fiscal profissional antes de implementar #625-03/04. #625-04/05 internos pendentes; preservar benchmark/locks, política de saturação/estornos, escrita multi-tenant, limites menores T19, replays e regressões residuais #625-01; Node 20 e limitações documentais rastreados. Exclusão comprovada de `nfcore.accounting-dossier/v1` dos agregados antes de T21. #625 aberta; Master 20/51 (39,2%), 59 IDs históricos, 51 internos, 18 ERP, BLD-00–08, DoD v4.1, #613/#616/#593 preservados. XLSX `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-28_632_633.xlsx`, 44.994 bytes, SHA-256 `c9ec911864e942994e18288db64e73a813bda0dbd67a72edc593f15d54db1016`, Biblioteca `libfile_3c493fd03d708191bb63684075dec1bc`; cinco textos, 277 fórmulas/caches, estilos e B13=PENDENTE/B14 vazia preservados, áreas alteradas conferidas. T21/T22/ERP bloqueados pelos requisitos INTERNOS restantes, não por dependências externas. Sem deploy, homologação externa, reconhecimento ou efeito fiscal real. Os snapshots anteriores são históricos.

> **HISTÓRICO — 27/11/2026 — T20 DONE_CERTIFIED_INTERNAL; #625-01 e #625-02 tecnicamente certificadas.** T20 #628 e reconciliação #629 certificadas, #626 CLOSED. #625-01 [PR #630](https://github.com/faabio3131/nf-core-v001/pull/630) integrada em `7464b350c1cc6e7b9b69067d6ac5b076f392defe`, CI pós-merge #46021885188 e governança #46021885090 SUCCESS. #625-02 [PR #631](https://github.com/faabio3131/nf-core-v001/pull/631) MERGED em `98e10ed6158a4d8e2c5b61175c48171297b0ae84`, HEAD auditado/autorizado `f71d160803fa2a179a3cbc154532ea4f5d7d9969`, árvore idêntica `50a79e6ea775beccb4a9de75eb51342c33fd5f25`. Gemini R1 APROVADO PARA SOLICITAR MERGE (0 P0/P1/P2, 4 P3); auditoria com limitações de hashes brutos, leitura parcial de dependências/documentos e CI não reexecutada pelo auditor. CI pré-merge #46066797486, gov #46066797559, T2 efetiva #46092639017 SUCCESS; autorização expressa do proprietário. [CI pós-merge #46092670577](https://github.com/faabio3131/nf-core-v001/actions/runs/46092670577) e [governança #46092670576](https://github.com/faabio3131/nf-core-v001/actions/runs/46092670576) SUCCESS no SHA real, 44/44 etapas, 7.372 Python PASS, 1 skip fora T18/T19/T20 (`tests/runtime/test_p02_t02_fiscal_surfaces.py:389`), 30 frontend PASS, 90 Playwright PASS, zero falhas; Ruff, Mypy 492 fontes, PostgreSQL, segurança, containers e recuperação aprovados. CI concluída 22h36 BRT; aviso Node 20 não bloqueante. Pin oficial RFB V0073 preservado; hash do banco gerado neste run difere do anterior, verificação do manifesto gerado PASS, sem alegação de reprodutibilidade byte a byte. Reconciliação documental #625-01 integrada pela #631; este snapshot documental #625-02 tem seus próprios gates CI/T2/autorização/merge/pós-merge, não declarar integrado antecipadamente. [Issue #625](https://github.com/faabio3131/nf-core-v001/issues/625) é CURRENT mutável, conferir GitHub antes de retomar. #625-03/04 exigem decisão fiscal/contábil explícita (arredondamento/resíduo SELIC e revaloração mensal), sem implementação monetária antes da decisão. #625-05: benchmark/locks, política de capacidade/estornos na saturação, escrita simultânea multi-tenant, limites menores T19, replays redundantes, testes residuais órfão intercompetência/versão booleana; P3-04 limitações documentais/Node 20 rastreadas. Exclusão comprovada da oportunidade documental `nfcore.accounting-dossier/v1` dos agregados obrigatória pré-T21. #625 ABERTA, T21 bloqueada, T22/ERP (18 etapas), T23–T33 e H01–H06 preservam sequência. T01–T20 certificadas internamente, Master 20/51, 39,2%, não prontidão comercial. XLSX versionado `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-27_625_02.xlsx`, 44.979 bytes, SHA-256 `80a1cc9e4cb0bec03d18371adedc18c159eaa63f75ffa9a82826fb2897a1a83d`, Biblioteca `libfile_18e4be582abc8191ab72c5d969b0056c`, 4 células textuais, 277 fórmulas/caches, estilos e trava B13=PENDENTE/B14 vazia preservados. Preservar 59 IDs históricos, 51 internos, BLD-00–08, DoD Master v4.1, #613/#616/#593. Escopo sandbox opt-in; sem homologação externa, crédito reconhecido, produção, efeito fiscal real ou deploy. Snapshots datados anteriores são históricos.

> **HISTÓRICO — 27/11/2026 — T20 DONE_CERTIFIED_INTERNAL; #625-01 tecnicamente certificada.** T20 #628 integrada em `943ca9d90b44a57a7869942b9397f2b542e04cfd`, CI #45916210955 e governança #45916210883 SUCCESS; documentação #629 integrada em `e33d889f3a23daed24713339ed3daa6391ab6a12`, CI #45925035769 e governança #45925035720 SUCCESS; #626 CLOSED. #625-01 [PR #630](https://github.com/faabio3131/nf-core-v001/pull/630) MERGED em `7464b350c1cc6e7b9b69067d6ac5b076f392defe`, HEAD auditado `8589cb2811a12ba5421f7a9420e7beb83dd56679`, árvore idêntica `41fc7263a291e56522f540745dadb32448b68d8c`. [Gemini R2](https://drive.google.com/file/d/17OrFbniCNhqjLX-JjNsETCIl7IjDI6lf/view) aprovado para solicitar merge (0 P0/P1/P2, 3 P3 residuais), CI pré-merge #46010146476, gov #46010146496, T2 efetiva #46020660461 SUCCESS. [CI pós-merge #46021885188](https://github.com/faabio3131/nf-core-v001/actions/runs/46021885188) e [governança #46021885090](https://github.com/faabio3131/nf-core-v001/actions/runs/46021885090) SUCCESS no SHA integrado: 44/44 etapas, 7.342 Python PASS, 1 skip fora T19/T20 (`tests/runtime/test_p02_t02_fiscal_surfaces.py:389`), 30 frontend PASS, 90 Playwright PASS, zero falhas; Ruff, Mypy 492 fontes, PostgreSQL, segurança, containers e recuperação aprovados. CI concluída 27/11 às 12h21 BRT. Auditor não recalculou hashes nem executou CI independente; integridade/CI confirmadas pela engenharia, benchmark de concorrência ainda não realizado. Próximo trabalho #625-02 — capacidade prospectiva T18/T19, candidata em revisão, sem certificação. Atualização documental #625-01 nesta mesma PR candidata em commit separado; somente integrada após seus gates, sem nova autorização de merge presumida. [Issue #625](https://github.com/faabio3131/nf-core-v001/issues/625) é o CURRENT mutável, conferir GitHub antes de retomar. #625-03/04 exigem decisão fiscal/contábil explícita; #625-05 (contenção/benchmark e replays redundantes), regressões residuais intercompetência/versão booleana, Node 20 e exclusão da oportunidade documental `nfcore.accounting-dossier/v1` dos totais permanecem rastreados. T21 bloqueada até todos os cinco refinamentos certificados e exclusão comprovada; T22, ERP (18 etapas), T23–T33 e H01–H06 preservam sequência. T01–T20 certificadas internamente; Master 20/51, 39,2%, não prontidão comercial. XLSX versionado `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-27_625_01.xlsx`, 45.008 bytes, SHA-256 `7d5d2acab3c404a8cad4cf03f2e26f0abb5639804e2e9b11ee7114dfd9ab9cbb`, Biblioteca `libfile_c32ac8a48b3881918c4fc884068e8b72`: somente 4 textos atualizados, fórmulas, caches, estilos e trava B13=PENDENTE/B14 vazia preservados. Preservar 59 IDs históricos, 51 internos, BLD-00–08, DoD Master v4.1, #613/#616/#593. Escopo sandbox opt-in; sem homologação externa, crédito reconhecido, produção, efeito fiscal real ou deploy. Snapshots datados anteriores são históricos.

> **HISTÓRICO — 26/11/2026 — T20 DONE_CERTIFIED_INTERNAL (escopo interno/sandbox); fechamento documental em revisão na #629.** [PR #628](https://github.com/faabio3131/nf-core-v001/pull/628) MERGED em `943ca9d90b44a57a7869942b9397f2b542e04cfd`, HEAD auditado/autorizado `32e805f356d778bd41f59249daf46af627a39e38`, árvore idêntica `b9b98b769bb2d7c4c8e2811cfaa5d2810d7cbe14`. [Gemini R2](https://drive.google.com/file/d/1SNQGoDVU_55QVMYk-NGkwoAAtWmvYsSx/view) APROVADO PARA SOLICITAR MERGE (0 P0/P1/P2, 3 P3 novos não bloqueantes). CI pré-merge #45912018413, governança #45912018406 e T2 efetiva fora de Draft #45916142009 SUCCESS. [CI pós-merge #45916210955](https://github.com/faabio3131/nf-core-v001/actions/runs/45916210955) e [governança #45916210883](https://github.com/faabio3131/nf-core-v001/actions/runs/45916210883) SUCCESS no SHA real, evento push/main: 44/44 etapas, 7.277 Python PASS, 1 SKIP fora T20, 30 frontend PASS, 90 Playwright PASS, zero falhas; Ruff/Mypy (491 fontes), segurança, containers, SBOM, backup/restore e readiness aprovados. Skip `tests/runtime/test_p02_t02_fiscal_surfaces.py:389` (runtime production composition requires PostgreSQL); aviso Node 20 não bloqueante. CI concluída 21h42 BRT. T01–T20 tecnicamente certificadas no escopo implementado (20/51 entregas internas, 33 T + 18 ERP; não é prontidão comercial). A próxima tarefa é o gate interno obrigatório [#625](https://github.com/faabio3131/nf-core-v001/issues/625), cinco refinamentos T18/T19; executar após integração e CI própria desta reconciliação. T21 bloqueada até #625 resolvida e certificada; também provar exclusão da oportunidade documental `nfcore.accounting-dossier/v1` de totais econômicos. T22 bloqueada; ERP somente após T22, folha T23–T33 após ERP-15 e H01–H06 após fechamento interno. Preservar 59 IDs históricos, BLD-00–08, 18 etapas ERP, #613/#616, #593 e DoD literal Master v4.1. O snapshot XLSX versionado `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-26_T20.xlsx` foi salvo na Biblioteca do proprietário e reaberto para conferência: SHA-256 `302243d4d61a6f0f17e405070a77313175fc5873baf12c6a61d1cdefbdbf25b2`, 44.930 bytes; T20 ENTREGUE, T21 BLOQUEADA (#625), 20/51. Originais históricos preservados. A única sincronização residual desse snapshot é registrar o merge e a CI pós-merge da [PR documental #629](https://github.com/faabio3131/nf-core-v001/pull/629) quando efetivamente concluídos; o gate #625 permanece PENDENTE. [Issue #626](https://github.com/faabio3131/nf-core-v001/issues/626) preserva evidências e será encerrada somente após CI/governança pós-merge documental. Limites T20: apenas sandbox opt-in, sem assinatura automática, reconhecimento de crédito, homologação externa, efeito fiscal real ou validação visual Microsoft Excel; browser E2E usa transporte simulado e HTTP/PG reais são testados separadamente. Sem deploy ou alteração de produção. Os registros datados anteriores são históricos, não CURRENT.

> **CONTINUIDADE CENTRAL — histórico T19 (26/11/2026):** T19 #624 integrada em `75542dd18d7a1521a33017f80395e24285c39fe4` e certificada no escopo interno; [CI pós-merge #45746332104](https://github.com/faabio3131/nf-core-v001/actions/runs/45746332104) e governança #45746332101 SUCCESS. T20 #626 foi integrada e certificada no escopo interno pela PR #628; a próxima tarefa é #625 após fechamento documental. Consulte o [cronograma da Central](NFCORE_CENTRAL_ECONOMIA_FISCAL_EXECUTION_SCHEDULE.md), [handoff T19](NFCORE_T19_RECOVERY_LIFECYCLE_HANDOFF.md) e [handoff T20](NFCORE_T20_ACCOUNTING_DOSSIER_HANDOFF.md). #625 permanece gate interno obrigatório pré-T21; #613/#616 preservadas. Os checkpoints antigos abaixo não mudam esse CURRENT. Os 59 IDs/checkboxes, critérios do mestre, gates BUILD/produção e Master v4.1 permanecem inalterados.

> **Entrega incremental 19/11/2026 — REC-03:** verificação OCSP offline complementar à LCR, CertID exato, resposta GOOD válida, assinatura da AC emissora ou responder delegado com EKU e revogação verificadas, mount existente opt-in. Nenhum endpoint externo ativado; materiais oficiais/identidade, LTV e certificação permanecem abertos. Código/testes no mesmo commit sobre `8cc67ababe091db76cf85b04d9636995aebf0f62`, sem execução de testes, nova CI, PR ou deploy. Fonte: RFC 6960. Dossiê `docs/operations/NFCORE_NATIONAL_RECEIPT_TRUST_SIGNER_PINS.md`.

> **Entrega incremental 19/11/2026 — REC-03:** verificação criptográfica do DPS antes de POST, vínculo com fingerprint do A1 do Vault e verificação do arquivo histórico usando seu instante de observação somente para a assinatura DPS. Signatário oficial da NFS-e continua sujeito à confiança atual; não equivale a LTV/OCSP. Mudança e testes no mesmo commit desta nota sobre `22a0c7da9d2f8b334d61ed606882cbbd64e764a1`, testes não executados. Sem nova CI, PR, promoção ou deploy. Dossiê: `docs/operations/NFCORE_NATIONAL_DPS_DISPATCH_EVIDENCE.md`.

> **Entrega incremental 19/11/2026 — REC-04:** contrato de deduções ampliado às espécies NFSeMun, NFNFS, nDocFisc e nDoc do XSD de fevereiro e docFiscalOutro/docOutro do NT009, com identificação de fornecedor, escolha por perfil, fingerprint/archive e reserva por identidade e hash contra alias na mesma unidade/emitente. Código e testes no mesmo commit desta nota, sobre `04305538178a097fdccd56273201c5257b39aea8`; testes não executados por ordem de construção. Política revisada e legitimidade dos comprovantes originais continuam obrigatórias; não promover REC-04/SP22/MG20 ou homologação a DONE. Detalhes em `docs/operations/NFCORE_REVIEWED_DOCUMENTARY_DEDUCTIONS.md`. Próxima dependência: integridade criptográfica e legado, lacunas municipais e gates de aceitação. Sem nova CI, PR, deploy ou expansão.

> **HISTÓRICO (CURRENT da data registrada) complementar — 19/11/2026:** branch `work/nfcore-closeout-20261119`, HEAD de engenharia `2224b3d0d6fca49029afa4fd41b194f65ac6562a`. As dez entregas registradas por commit em [cronograma executivo REC](audit/NFCORE_RECONCILIATION_CLOSEOUT_SCHEDULE_2026-11-17.md), [pendências CURRENT](audit/NFCORE_PENDING_REGISTER_CURRENT_2026-11-17.md) e [ledger de PRs](audit/NFCORE_PR_RECONCILIATION_LEDGER_CURRENT.md) reconciliam os avanços fiscais/municipais/Web/IRON desde 17/11. Incluem deduções documentais, reserva durável de comprovantes, DPS histórico, correção GISS, PKI e composição de release. Seis PRs Draft; zero runs na branch consolidada. Sem novo teste executado, EGM, promoção main/production, deploy ou aceite fiscal. Preservados os 59 IDs e seus checkboxes, critérios, ordem e independência dos gates BUILD/produção. As notas anteriores são históricas; não reutilizar CI de outro SHA. Não considerar SP22/MG20 completos.

---

> **ÍNDICE CURRENT — 17/11/2026:** o histórico BUILD-ONLY abaixo não é uma fotografia atual da candidata fiscal/Web. Para PRs abertas, integração #468/#498, falha temporal da CI, lacunas FIS-03/BH/SP-22/MG e gates Contabo, consultar [cronograma de reconciliação](audit/NFCORE_RECONCILIATION_CLOSEOUT_SCHEDULE_2026-11-17.md) e [inventário único](audit/NFCORE_PENDING_REGISTER_CURRENT_2026-11-17.md). Preservar os critérios/estados BUILD-ONLY sem promover por reflexo qualquer item do plano mestre de 59 IDs ou homologação fiscal.

# FM NFCORE V1 — Ledger da trilha BUILD-ONLY

> **HISTÓRICO — #625-05 (29/11/2026 BRT):** #625-04 certificada internamente após merge #637, main `5e91fea033adf0946e91a4ee5eb2e3aeda33a67d`, CI `46339462243` (44/44) e governança `46339462242`. #625-05 em implementação na PR #638 (Draft); #625 aberta, T21 bloqueada, Master 20/51. A decisão do proprietário transfere a auditoria independente abrangente com Claude Code para o fim da construção V1, antes do Go/No-Go comercial; referências históricas a Gemini por PR não são gates vigentes. Testes integrais, revisão de engenharia, governança, T2 efetiva, merge autorizado e CI pós-merge continuam obrigatórios. Ver [handoff #625-05](NFCORE_625_05_RECOVERY_SCALABILITY_HANDOFF.md) e issue #625. Não implica aprovação de produção ou homologação externa.

> **Decisão de escopo 25/11/2026 — issue #620:** [Trilha ERP (18 etapas, gate ERP-15)](NFCORE_V1_UNIVERSAL_ERP_INTEGRATION_EXECUTION_SCHEDULE.md) é parte obrigatória da construção V1; ERP (18 etapas, gate ERP-15) estão PROGRAMADAS / NÃO INICIADAS, com execução após T22 certificada e antes da folha T23–T33. As evidências e travas próprias estão no anexo, sem alterar os IDs/estados históricos deste ledger. Nenhuma homologação externa presumida, nenhuma conclusão, merge ou deploy implícito.

> Revisão v4.1 (25/11/2026, parecer técnico): 18 entregas ERP internas (ERP-12 substituída por ERP-12A/B/C; ERP-16 exportação contábil obrigatória). ERP-12 permanece agrupador histórico, não conta como tarefa adicional. Ordem: ERP-01–11 → ERP-12A → ERP-12B → ERP-12C → ERP-16 → ERP-13 → ERP-14 → ERP-15. Marketplace incorporado ao ERP-02. T01–T18 certificadas tecnicamente no escopo interno da Central; T18 #619 integrada em `e8ded78f3b3c5bd484b8d35b1904f0db7c61f317`, HEAD auditado `b2d682da66f62fcbe50c8b2465f1e5e1e8182c0a`, CI pós-merge #45696838699 SUCCESS (7.215 Python PASS, 1 skip, 87 E2E, 44/44 etapas) e governança #45696838637 SUCCESS. Atualização factual de 26/11/2026: #621 integrada e certificada; T19 #624 integrada em `75542dd18d7a1521a33017f80395e24285c39fe4`, árvore idêntica ao HEAD auditado `970701f600574a86e143ef01ebede8e7cc611488`, CI pós-merge #45746332104 e governança #45746332101 SUCCESS. T19 certificada no escopo interno; T20 #626 foi integrada e certificada no escopo interno pela PR #628; fechamento documental e #625 precedem T21. #625 permanece aberta como gate interno obrigatório pré-T21/Portal/produção; #613/#616 preservadas. Não rebaixar status certificados. T22 continua gate de início da implementação ERP; durante T18–T22 só preparação não invasiva (inventário documental, leitura de contratos, desenho de fixtures), sem iniciar tarefa formal, modificar branches concorrentes ou integrar código. Desde ERP-01–07, usar Bling como referência prática e testes de contrato desde o início; ERP-08 mantém seu gate formal após ERP-07. T23 exige T22 e ERP-15; H01 exige T33 e ERP-15. 51 entregas internas (33 T + 18 ERP) e 6 externas na planilha, sem renumerar os 59 IDs históricos de outro escopo mestre.

**Estado:** EM_EXECUCAO (trilha subordinada ao cronograma mestre de 59 IDs).
**Decisão:** autorização explícita do proprietário em 18/10/2026 para construir/corrigir autonomamente e **mergear PRs BUILD-ONLY 100% verdes**, preservando decisões humanas para credenciais, custos, preço, segurança nova, deploy, produção e atos irreversíveis.
**Cronograma de escopo:** `docs/NFCORE_V1_BUILD_INTEGRATION_EXECUTION_2026-10-18.md` — anexo, **não substitui** `docs/NFCORE_V1_EXECUTION_LEDGER.md`.
**CURRENT de continuidade (02/11/2026):** trilha BUILD é **secundária à construção fiscal RTC-04**, não é o próximo bloco a iniciar. `main@2e388071af68c63d63cdbf258b58c7fe4113f7d5`, CI #1466/Gov #897 SUCCESS. BLD-00/01/02 DONE internamente; BLD-03 já possui formulário/serviço de trial (#234/#235/#260/#279/#292); BLD-04 possui aquisição/checkout/fulfillment/Command (#281/#285/#293); BLD-06 possui infraestrutura de Worker e PG isolado (#294/#295); BLD-05..08 dependem de delta de contrato/prova/ambiente específicos, e não de reconstrução. Evidência parcial não equivale a certificação comercial ou implantação.
**Trabalhos abertos, não escolher como retomada fiscal:** #297 correção comercial histórica (176 commits atrás da `main` no último compare), #298 integração comercial opt-in, #299 decisão documental de planos, #313 teste documental RTC e #314 patch BLD-04, todos não integrados; #302 preflight Contabo e #296 release NO-GO de `production` também não são elegíveis para merge/deploy nesta trilha. Confirmar novamente o HEAD/estado antes de tratá-los. **Próxima ação principal: RTC-04 (Reforma Tributária / Simples Nacional), após PR #312, conforme cronograma RTC.**
**Histórico BUILD de 31/10/2026:** as instruções antigas abaixo são registros de seu momento, não CURRENT. PR #279 e #281 já foram integradas e não devem voltar à fila. Não criar segundo trial, checkout, API, tenant, Worker nem formulário.
**Snapshot histórico substituído:** em 27/10 a main era `aa04c8b2b63384880e3d6a98f41771b2f0415c8f` e o próximo era iniciar BLD-03; tal instrução não deve disparar reconstrução após o merge #260.

## Semântica de estado e prova

- `PENDING`: não iniciada/sem prova completa.
- `IN_PROGRESS`: existe PR ativa ou trabalho de auditoria efetivo, no máximo 1 bloco principal simultâneo.
- `BLOCKED_HUMAN_ACTION`: falta sessão/decisão específica; continua aberta e pode permitir **somente** tarefas internas independentes explicitadas.
- `BLOCKED_EXTERNAL`: depende de infraestrutura/terceiro, não pode virar PASS sem evidência.
- `DONE`: somente após PR(s) mergidas, `CI+Gov SUCCESS` no SHA exato, CI/Gov pós-merge SUCCESS, verificação de delta funcional e aceite definido no anexo; refs obrigatórias.
- `ALREADY_INTEGRATED`: implementação já existente e aceita com **PR/SHA/CI reais do CURRENT**; encerra bloco sem repetição de código, com evidência específica.
- `CONSTRUCTION_AND_WEB_INTEGRATION_COMPLETE` só é permitido após todos os blocos terminados e execução Web na revisão liberada. Merge de código não equivale a deploy.

Cada `Evidência` abaixo é levantamento de baseline, **não certificação do bloco**. Registrar PR, SHA e CI por item concluído. Alterações de site devem citar PR em `fm-site-novo`. Se uma PR falhar, consertar a causa no mesmo bloco. Nenhum avanço por checkpoint inventado.

## Blocos (ordem de execução)

### NFV1-BLD-00 — Inventário integral de paridade
- **Estado:** DONE
- **Depende de:** docs/NFCORE_V1_BUILD_INTEGRATION_EXECUTION_2026-10-18.md §4 BLD-00
- **CURRENT:** main 44cddbabb4e91b55dcc730e6976fcc2ce7f00d75 CI #1054/Gov #475 SUCCESS; checkpoint NFV1_WEB_PARITY_AND_FUNCTIONAL_INTEGRATION_2026-10-18.md histórico. Falta auditoria **completa de todas as ações** no CURRENT e matriz de gaps.
- **Target e aceite:** seção `NFV1-BLD-00` do anexo de execução.
- **Evidência final:** PR #226, HEAD `f42bc2f0916c0385b752d240028023979f9fa182`, CI #1062 SUCCESS / Gov #483 SUCCESS; merge SHA `b15527e725213c3c1cb848692306a95dd7c240df`, CI #1063 SUCCESS / Gov #484 SUCCESS (mesmo SHA); matriz `docs/checkpoints/NFV1_BLD00_CURRENT_FUNCTIONAL_PARITY_2026-10-19.md`, 26 áreas navegacionais, 2 ações especiais, gaps e limites de evidência explícitos. Sem deploy/produção/homologação.
- **Pendência / decisão humana:** se surgir, registrar o bloqueio exato com decisão necessária, sem gerar novo serviço, preço ou credencial.

### NFV1-BLD-01 — Identidade, onboarding e Portal operacional
- **Estado:** DONE
- **Depende de:** BLD-00 certificado (PR #226/#227).
- **CURRENT:** Sessão/login/logout, recuperação/ativação, onboarding e múltiplas unidades, usuário/OWNER e RBAC/CSRF/tenant já implementados no Portal e APIs canônicos, conforme testes dirigidos e matriz BLD-00. Sem segundo login. Deltas corrigidos nas PRs #228 (confirmação de usuários), #229 (respostas assíncronas antigas na navegação) e #230 (ação fiscal condicionada ao escopo autorizado).
- **Target e aceite:** seção `NFV1-BLD-01` do anexo de execução. Conclusão refere-se ao BUILD interno integrado, não a deploy, browser E2E atual de todos os papéis ou homologação externa.
- **Evidência final:** PR #228 merge SHA `74089d694b50f4809810e34e9fed6899a68c37e1`, CI #1067/Gov #488 e CI pós-merge #1068/Gov #489 SUCCESS; PR #229 merge SHA `8e07fa534d7fb488930b9e07e174363036635d53`, CI #1069/Gov #490 e CI pós-merge #1070/Gov #491 SUCCESS; PR #230 HEAD `e292a1b6f6d2a7bac2ac16fef706292045a37656`, merge SHA `caf9c8278c469d1b87aa15b49c73f824d2eda430`, CI #1071/Gov #492 e CI pós-merge #1072/Gov #493 SUCCESS. Provas: `tests/frontend/portal_contract.test.js`, `tests/e2e/portal.spec.js`, `tests/web/test_human_auth_routes.py`, `tests/runtime/test_p02_t04_users_rbac.py`, `tests/web/test_portal_api.py`, `docs/checkpoints/NFV1_BLD00_CURRENT_FUNCTIONAL_PARITY_2026-10-19.md`. Navegação Web publicada na revisão mais recente ainda não demonstrada; BLD-08 guarda essa evidência.
- **Pendência / decisão humana:** nenhuma nova para concluir este bloco de BUILD interno; deploy, testes reais no browser/staging e homologação ficam em seus gates próprios.

### NFV1-BLD-02 — Paridade fiscal Web e executores internos
- **Estado:** DONE
- **Depende de:** BLD-00 e BLD-01
- **CURRENT:** Construção interna integrada: consultas/arquivo, preparação NF-e/NFC-e/NFS-e, emissão e recuperação duráveis, cancelamento vinculado ao documento, inutilização/evidência, projeções de erros/pendências e configurações governadas. Portal usa autoridades existentes e bloqueia dependências ausentes. Publicação Web e homologação externa não certificadas.
- **Target e aceite:** seção NFV1-BLD-02 do anexo; ações internas com estado real ou bloqueio explícito. DONE é exclusivamente BUILD interno, não produção fiscal nem conclusão global das 59 tarefas.
- **Evidência final:** PR #253/#254/#255/#258; HEAD final 84e3345f284d653756ae046233a0137fde51cd50, merge aa04c8b2b63384880e3d6a98f41771b2f0415c8f; CI SUCCESS (40530810061), Governança SUCCESS (40530809955), CI pós-merge SUCCESS (40533251021), Governança pós-merge SUCCESS (40533250901). 2563 Python PASS/3 SKIP, 36 E2E PASS e 18 frontend PASS na candidata. Matriz por capacidade e demais SHAs em docs/checkpoints/NFV1_BLD02_INTERNAL_CLOSEOUT_2026-10-27.md; #256/#257 substituídas pela integração consolidada.
- **Pendência / decisão humana:** Provider/jurisdição, credenciais/certificados, transporte oficial e homologação permanecem externos/BLD-05. Publicação autorizada e demonstração do staging pertencem a BLD-08. Timeout/evento pendente exige evidência confiável, nunca reenvio ou protocolo inventado. Contrato legado sem document_id não recebe a certificação de lifecycle da jornada Web.

### NFV1-BLD-03 — Trial first-party no NFCore e site estático
- **Estado:** IN_PROGRESS
- **Depende de:** BLD-00 e interfaces de identidade BLD-01; código interno pode avançar se sessão admin/config comercial bloquearem operações
- **CURRENT:** 31/10/2026 — `portal/trial.*`, ingresso Web, catálogo/antiabuso e serviços canônicos estão integrados via #234/#235/#260; `main=d68c62d9`, CI/Gov pós-merge SUCCESS. **Não recriar UI/API/trial service.** PR #279 foi MERGED em `9564406e2c2af6cee99266301309f045dbbd878a` para exigir decisão canônica de liberação comercial; CI pós-merge #41198490385 e Governança #41198490371 SUCCESS; não inferir publicação em Contabo. PR #237 foi FECHADA sem merge: teste de concorrência já reaproveitado com schema isolado na main, evitando `DROP SCHEMA public CASCADE` do teste antigo. Oferta real, preço/duração, admin binding e Web publicada seguem sem comprovação de prontidão.
- **Target e aceite:** seção `NFV1-BLD-03` do anexo de execução.
- **Evidência final:** PENDENTE (fechamento BLD-03 ainda exige revisão/CI/merge apropriado da #279 e demais gates). Evidência parcial: PR #260 MERGED, `main=d68c62d9c7e90581ad5efd387927f83c40a59ba2`, CI #41167507102/Gov #41167507147 SUCCESS. Ver checkpoint cruzado de 31/10.
- **Pendência / decisão humana:** se surgir, registrar o bloqueio exato com decisão necessária, sem gerar novo serviço, preço ou credencial.

### NFV1-BLD-04 — Comercial interno e integração Command
- **Estado:** BLOCKED_HUMAN_ACTION
- **Depende de:** BLD-03 contratos, ou interfaces canônicas já verificadas; não ativar pagamentos
- **CURRENT:** Pricing/release e aquisição/fulfillment internos existem; #281 (testes HTTP autenticados do FM Command) MERGED em `5d894ffcf34c8a9ee6d66876ee35c2c9273ee32a` após CI pré-merge #41168608800 e Governança #41168608803 SUCCESS. Os gates registrados neste parágrafo pertencem ao snapshot de 31/10; não afirmam o status CURRENT. Checar eventual evidência de CI pós-merge se necessária ao aceite. Este incremento não encerra BLD-04: catálogo/release/checkout runtime sem readiness e E2E comercial integral ainda exigem evidência. Backend multi-tenant é autoridade; simular somente entrada de provedor em testes.
- **Target e aceite:** seção `NFV1-BLD-04` do anexo de execução.
- **Evidência final:** PENDENTE para fechamento integral de BLD-04. Evidência parcial: #281 merge `5d894ffcf34c8a9ee6d66876ee35c2c9273ee32a`, CI da PR #41168608800 e Gov #41168608803 SUCCESS; pós-merge em andamento. Não confundir testes de contrato com a cadeia inteira.
- **Pendência / decisão humana:** a ativação comercial real depende de aprovação de planos/checkout, credenciais, publicação e pagamentos; isso bloqueia o ACEITE integral do bloco, não sua implementação interna já existente. Deltas internos específicos ainda podem ser executados de forma independente, sem recomeçar. Classificação BLOCKED_HUMAN_ACTION atende à ordem estrutural do ledger e não equivale a trabalho não iniciado.

### NFV1-BLD-05 — Fiscal adapter/contratos para homologação futura
- **Estado:** PENDING
- **Depende de:** BLD-02 + scope de adapter revisado
- **CURRENT:** Provider transport real não está configurado. Não criar fake em runtime. Aprovação humana necessária para provedor/jurisdição específicos, porém infraestrutura neutra pode avançar.
- **Target e aceite:** seção `NFV1-BLD-05` do anexo de execução.
- **Evidência final:** PENDENTE (registrar PR + HEAD + merge SHA + CI/Gov PR e main + prova funcional apropriada).
- **Pendência / decisão humana:** se surgir, registrar o bloqueio exato com decisão necessária, sem gerar novo serviço, preço ou credencial.

### NFV1-BLD-06 — Persistência e Worker das jornadas Web
- **Estado:** PENDING
- **Depende de:** BLD-02/BLD-04/BLD-05 contratos relevantes
- **CURRENT:** Worker, PostgreSQL, outbox, retries, idempotência e recuperação preexistem; PRs #294/#295 foram integradas com isolamento do teste de claim e composição opt-in do Worker, sem ativação produtiva. Falta prova E2E específica e configuração externa, não reconstrução do Worker.
- **Target e aceite:** seção `NFV1-BLD-06` do anexo de execução.
- **Evidência final:** PENDENTE (registrar PR + HEAD + merge SHA + CI/Gov PR e main + prova funcional apropriada).
- **Pendência / decisão humana:** se surgir, registrar o bloqueio exato com decisão necessária, sem gerar novo serviço, preço ou credencial.

### NFV1-BLD-07 — Conectar site novo e jornada NFCore
- **Estado:** PENDING
- **Depende de:** BLD-03 ingresso seguro e catálogo quando aprovado; separar canal interno de liberação pública
- **CURRENT:** site canônico `faabio3131/fm-site-novo` PR #10 integrou acesso ao Portal; PR #12 contém proposta de trial/CTA e exigia reconciliação no último checkpoint cruzado (31/10). Este ledger não certifica o HEAD atual de outro repositório nem publicação de oferta; verificar antes de implementar.
- **Target e aceite:** seção `NFV1-BLD-07` do anexo de execução.
- **Evidência final:** PENDENTE (registrar PR + HEAD + merge SHA + CI/Gov PR e main + prova funcional apropriada).
- **Pendência / decisão humana:** se surgir, registrar o bloqueio exato com decisão necessária, sem gerar novo serviço, preço ou credencial.

### NFV1-BLD-08 — Aceite de construção e entrega demonstrável na Web
- **Estado:** PENDING
- **Depende de:** BLD-00 a BLD-07 sem lacunas de código/wiring não resolvidas
- **CURRENT:** Sem prova de CONSTRUCTION_AND_WEB_INTEGRATION_COMPLETE. CI green isolada não prova todas as superfícies disponíveis.
- **Target e aceite:** seção `NFV1-BLD-08` do anexo de execução.
- **Evidência final:** PENDENTE (registrar PR + HEAD + merge SHA + CI/Gov PR e main + prova funcional apropriada).
- **Pendência / decisão humana:** se surgir, registrar o bloqueio exato com decisão necessária, sem gerar novo serviço, preço ou credencial.

## Checkpoint permanente de execução

Para cada PR BUILD usar este registro, preenchido **depois** das provas:

```text
Data UTC:
Bloco:
Base main / SHA:
Autoridade reutilizada:
Current -> Target (delta concreto):
Branch / HEAD:
PR:
Testes dirigidos e resultado:
CI PR / Governança PR (mesmo SHA):
Aprovação automática de merge aplicável? [sim/não + motivo]:
Merge SHA:
CI main / Governança main:
Estado no staging (se houve deploy autorizado):
Evidência Web/API/PostgreSQL:
Pendências internas / externas / decisões humanas:
Próximo bloco:
```

## Backlog de homologação e produção: preservado, não confundido

P05-T03/T04/T05 **provas operacionais adicionais**, P08 canal de pagamento real, P09-T04 rotina periódica/retention/RPO/RTO de produção, P09-T05 runbooks finais, P10 homologação oficial, P11 infra definitiva, P12 certificação/Go-No-Go. Backup/restauração isolados **já realizados** em 12/10/2026; não reexecutar só para satisfazer checklist. Nenhum cliente real ou produção comercial ativa neste estágio.

### BLD-02 — emissão preparada com autoridade durável (26/10/2026)

Base confirmada: `364bd2822222db596173e822aadc62bb4c2733b4`, CI #1158 e
Governança #579 SUCCESS. Escopo BUILD-ONLY: ligar requests já preparados de
NF-e/NFC-e/NFS-e aos gateways existentes com claim transacional antes do I/O,
resultado terminal acoplado à tentativa correta e recuperação sem reenvio
após timeout/crash. `FiscalApplicationService` e `CanonicalFiscalOperationPath`
continuam sendo autoridades únicas. Handler opt-in exige resolver confiável
para documento preparado; payload Web não fornece XML/resultado/credencial.
A chave HTTP/UUID do intent permanece distinta da chave fiscal canônica.

Estado: IMPLEMENTED_NOT_CERTIFIED; BLD-02 permanece IN_PROGRESS. Testes dirigidos
iniciais: 21 PASS; teste PostgreSQL depende do serviço descartável de CI.
Ruff e Mypy de 225 fontes PASS no levantamento local. PR #245 aberta em Draft; CI do HEAD final pendente.
Sem migration, deploy, mudança de production ou provider real. Permanecem
pendentes a composição da preparação/assinatura por família, UI de emissão,
reconciliação de evidência externa confiável e certificação integral BLD-02.
Não confundir este caminho de emissão preparada com a jornada V1 concluída.


### BLD-02 — preparação NFC-e durável e pedido recuperável (26/10/2026)

Gate da PR #245 confirmado: HEAD `4d1c7ab0f701bfc4af6fa21501983b0f526eedb5`,
CI #1162/Gov #584 SUCCESS; merge `cf1896c07b3be952678f5ced34988133513467a7`,
CI pós-merge [#1163](https://github.com/faabio3131/nf-core-v001/actions/runs/40371609336)
e Gov #585 SUCCESS. Substitui o estado provisório do checkpoint anterior.

Incremento em `feat/nfv1-bld02-preparation-recovery-20261026`: o orquestrador NFC-e
existente aceita a autoridade persistente, reserva numeração nela e conserva as
transições de validação/assinatura. Pedido XML assinado e READY_TO_TRANSMIT são
gravados atomicamente no arquivo fiscal existente; o resolver recupera o pedido
por escopo após reinício. Retenção vem da composição, sem política legal inventada.
Artefato preparado usa OTHER, nunca AUTHORIZED_XML antes de autorização.

20 testes de orquestração PASS, incluindo reinício em autorizado/rejeitado/pendente,
crash antes do envio, timeout sem reenvio, isolamento e rollback de arquivo+lifecycle.
Ruff global e Mypy de 225 fontes PASS; validadores de plano/BUILD PASS.
CI remota deste incremento ainda pendente; BLD-02 permanece IN_PROGRESS.
Sem migration/deploy/provedor real. Faltam preparação completa das outras famílias,
composição/UI e reconciliação confiável de resultados; números reservados antes de
falha de preparação não são reutilizados automaticamente. Próximo delta: recuperar
resultado por consulta validada ao provedor, sem retransmissão.

### BLD-02 — reconciliação de autorização por consulta validada (26/10/2026)

Incremento dependente da preparação da PR #246, mantido em branch isolada
`feat/nfv1-bld02-provider-reconciliation-20261026`; integração condicionada aos
gates pré/pós-merge da predecessora e aos gates deste HEAD.
`FiscalApplicationService` recupera o pedido arquivado, consulta exclusivamente
`FiscalOperationsClient` configurado e grava evidência normalizada + autorização
+ tentativa na mesma UOW. Pendente/não encontrado/cancelado sem protocolo de
cancelamento não concluem nem reenviam emissão. Resultado terminal concorrente
não é sobrescrito. Handler canônico de reconciliação aceita somente referência;
nenhum resultado, XML ou seleção de provedor vem do navegador.

Testes dirigidos: 52 PASS/1 SKIP local (PostgreSQL), incluindo resposta incompatível,
timeout, rollback de evidência e concorrência de resultado terminal. Teste
PostgreSQL isolado existente ampliado para arquivo e recuperação por consulta;
prova efetiva depende da CI. Ruff e Mypy global/validadores de plano e BUILD PASS.
Estado IMPLEMENTED_NOT_CERTIFIED; BLD-02 IN_PROGRESS. Sem deploy/migration real,
credencial, decisão de provider ou emissão oficial. Próximo delta interno:
formulários de emissão preparada/reconciliação no Portal e composição explícita.

### BLD-02 — Portal para documentos preparados (26/10/2026)

PR #246 integrada: HEAD `30fae0e760002217744ba5a605dbd7d21c984ecc`, CI #1164/Gov
#586 SUCCESS; 2483 Python PASS/3 SKIP e 31 E2E PASS. Merge
`4bb9616ad6b03415f47ff6b8f456a7e740d67f2c`, pós-merge #1165 iniciado. Suíte
completa local também terminou sem falhas. PR #247 de reconciliação em Draft,
HEAD `e1bda2cb4c909d5cafdc28c094c1c8bcba098df8`, CI #1166 em execução;
Governança #589 SUCCESS. Nenhum deploy.

Incremento Portal dependente da #247: emissão preparada/reconciliação recebem
campo document_id e ocultam JSON; mantêm escopo autorizado, CSRF, intent e chave
HTTP originais. Recibo continua distinto de confirmação fiscal; resultado deve
ser consultado na projeção durável de Emissões. Teste browser adiciona jornada
real local HTTP/auth/intent/SQLite/reconciliação; só fronteira provider é sintética.
Teste HTTP local executado com sucesso até lifecycle autorizado. Testes frontend
18 PASS, lint/typecheck/build e Ruff/validadores PASS. Chromium local indisponível
por download inválido; E2E completo obrigatório na CI, sem desabilitação de testes.
BLD-02 continua IN_PROGRESS e integração exige gates das predecessoras e do HEAD.
### BLD-02 — preparação compartilhada NF-e/NFC-e e identidade NFS-e (26/10/2026)

Gate da #246 confirmado: merge `4bb9616ad6b03415f47ff6b8f456a7e740d67f2c`, CI
pós-merge #1165/Gov #588 SUCCESS. PR #247 integrada após CI #1166/Gov #589
SUCCESS, merge `f262ecade6b45da3267a3b4742bca3a1714f8acd`; pós-merge #1168 em
execução e Gov #591 SUCCESS. Portal #248, HEAD
`2b7af5ac827f0518b9e96209f7c097225a70a6dc`, CI #1167 em execução/Gov #590 SUCCESS.

Incremento na mesma autoridade de preparação: NF-e/modelo55 e NFC-e/modelo65
usam uma sequência comum de validação, numeração, assinatura e persistência,
com comandos e entradas que rejeitam família incompatível antes de efeitos.
Nomes públicos NFC-e preservados; numeração continua particionada por modelo.
NF-e usa propósito de assinatura nfe_xml e o pedido recuperado passa no envelope
NF-e existente. Nenhum XML builder/schema/provider fictício foi ligado ao runtime.

Lacuna concreta corrigida em NFS-e: identidade/fingerprint e vínculo do emitente
passam a incluir host_namespace, conforme contrato existente das outras famílias.
Hashes legados sem namespace preservados por regressão com valores conhecidos.
Identidades NFS-e com namespace mudam; não há migração automática de registros.
Isso não implementa nem certifica transporte/preparação municipal NFS-e.

Testes dirigidos issuance/XML/autorização durável: 79 PASS/1 SKIP PostgreSQL local;
37 casos de orquestração, incluindo modelo55 e isolamento de família/numeração.
Ruff global, Mypy 225 fontes e validadores plano/BUILD PASS. CI completa pendente.
BLD-02 IN_PROGRESS; merge exige gates anteriores e do HEAD. Próximos deltas:
preparação/recuperação NFS-e e composição explicitamente configurada; nenhuma
homologação, emissão oficial, deploy ou migration produtiva foi autorizada aqui.

Complemento do incremento compartilhado: `build_provider_operation_handlers`
reutiliza os handlers de emissão preparada e reconciliação quando recebe
explicitamente aplicação durável, gateway XML e retenção. Configuração parcial
falha fechada; uso antigo somente com cliente mantém consulta/cancelamento/
inutilização. Teste atravessa o mesmo OperationPath e a mesma persistência para
emitir pendente, reconciliar e repetir sem novo envio. Suite dirigida ampliada:
86 PASS/1 SKIP local; Ruff/Mypy PASS. A CI #1169 anterior ficou SUCCESS, mas este
acréscimo exige nova CI no novo HEAD antes de merge.

Gate #247 confirmado: pós-merge #1168/Gov #591 SUCCESS no merge
`f262ecade6b45da3267a3b4742bca3a1714f8acd`. #248 integrada após CI #1167/Gov #590
SUCCESS; merge `2f60be6d8ba6c9496e1cb1316c3cb047019acd42`, pós-merge pendente.
Estado continua IN_PROGRESS; nenhuma promoção fictícia do BLD-02 ou BLD-08.

Correção adicional por falha reproduzida no HTTP: uma referência preparada
inexistente retornava 200 no prepare, 500 no resume e 409 na repetição, deixando
um intent sem execução real preso. Preflight read-only nos handlers canônicos
agora valida permissão/escopo/referência antes de persistir o intent. Erro
normalizado INVALID_PREPARED_DOCUMENT (400), sem revelar outro escopo; correção
do campo pode prosseguir. UI descarta somente a tentativa de prepare rejeitada
com 400; falha de rede ou intent já existente conserva a identidade original.

Quatro regressões HTTP reais locais cobrem referência inexistente, outras
unidades/tenants, permissão antes da leitura e correção até autorização durável.
Suite dirigida HTTP/runtime: 45 PASS/15 SKIP PostgreSQL local; frontend 18 PASS,
lint/typecheck/build e Ruff/Mypy globais PASS. E2E de reconciliação ampliado com
referência inválida seguida da correção. HEAD anterior não certifica este delta;
exige nova CI completa antes de merge. Pós-merge #248 confirmado: #1170/Gov #593
SUCCESS no SHA `2f60be6d8ba6c9496e1cb1316c3cb047019acd42`. BLD-02 segue aberto.

### BLD-02 — preparação e recuperação durável NFS-e (27/10/2026)

Base `9d33e531b1885b42c817720d1786616cebd1b722`, com PR #249 integrada e
CI pós-merge #1179/Gov #602 SUCCESS. Incremento em construção na branch
`feat/nfv1-bld02-nfse-preparation-20261027`: pedido canônico NFS-e passa a ser
reservado, validado, arquivado e levado a READY_TO_TRANSMIT na mesma UOW, antes
de qualquer I/O externo. O artefato usa codec JSON estrito, conteúdo endereçado,
recalcula idempotência/fingerprint ao recuperar e não inclui segredo, resposta
de provedor nem falsa autorização.

`FiscalApplicationService` recupera exatamente um pedido preparado após reinício,
preserva namespace/tenant/unidade/ambiente e rejeita escopo divergente. A factory
canônica aceita gateway NFS-e explicitamente configurado e seleciona o transporte
pelo tipo validado do pedido; configuração parcial permanece fail-closed. Retry
de autorização pendente não reenvia o pedido. Nenhum município/provider foi
selecionado e nenhuma emissão externa, credencial, migration ou deploy ocorreu.

O mesmo incremento adiciona contrato `NfseQueryClient` estritamente read-only.
Após timeout/pending, a reconciliação consulta o pedido arquivado, valida escopo,
documento, idempotência e fingerprint e grava a evidência normalizada junto da
transição terminal. AUTHORIZED e REJECTED finalizam lifecycle e tentativa na
mesma UOW; PENDING permanece TRANSMITTING e nunca provoca reenvio. Resposta
incompatível ou resultado terminal concorrente falham fechado.

Testes dirigidos de NFS-e, emissão durável e wiring passaram com um SKIP PostgreSQL
local esperado; Ruff PASS, Mypy PASS em 224 fontes e validadores plano/BUILD PASS.
CI/Governança do HEAD remoto ainda obrigatórias. BLD-02 permanece IN_PROGRESS:
um adapter municipal/nacional concreto continua dependendo de decisão humana e
homologação futura; cancelamento/inutilização/consulta genéricos continuam
disponíveis somente quando `FiscalOperationsClient` real é explicitamente composto.

### BLD-02 — fechamento Web das operações fiscais internas (27/10/2026)

O diálogo governado do Portal deixou de exigir edição de payload JSON para as
operações fiscais do launch scope. Consulta e cancelamento agora coletam chave de
acesso em formato fiscal; cancelamento também exige protocolo de autorização e
justificativa. Inutilização recebe modelo, série, faixa e justificativa tipados,
além do formulário dedicado já existente. Emissão e reconciliação continuam
aceitando somente a referência de um documento preparado pelo backend.

O navegador segue sem autoridade de tenant, papel ou resultado fiscal: unidade e
ambiente vêm do escopo autorizado, mutações preservam CSRF, intent durável e chave
de idempotência, e o backend continua validando todos os contratos. A interface
não habilita operação sem permissão e executor compostos, nem interpreta recibo
HTTP/fila como protocolo oficial. Não houve provider, credencial, deploy ou
ativação de produção.

Provas locais deste delta: contrato frontend 18 PASS; handlers de consulta,
cancelamento, inutilização, wiring e NFS-e 20 PASS; Node syntax, Ruff global,
Mypy em 226 fontes e diff check PASS. Lint/typecheck/build/E2E frontend completos
dependem da instalação Node feita pela CI; nenhuma ausência local será tratada
como aprovação. O HEAD remoto atualizado ainda precisa de CI e Governança verdes.

### BLD-02 — continuidade integrada e retorno fiscal visível (27/10/2026)

PR #253 integrada: HEAD `d4aa0bb88c9545d8303942bb799b11a39a9516b9`, CI #1183
(`40518036563`) e Gov #606 (`40518036451`) SUCCESS. Merge
`e338ef40345d84a535d9e8bc8b31037f5ff59412`, CI #1184 (`40520535686`) e Gov #607
(`40520535562`) SUCCESS. NFS-e preparada/recuperável e formulários fiscais
tipados estão integrados; 32 E2E passaram na CI. Homologação externa não inferida.

PR #254 integrada: HEAD `e7156bd8df81072cacfd5188e07d56917ff3f1e0`, CI #1185
(`40521826969`) e Gov #608 (`40521826836`) SUCCESS. Merge
`4b258afe19af8b532c3a8afc8543bfb1568d11dd`. O preflight agora rejeita NFS-e
sem gateway/cliente de consulta antes de persistir o intent; regressões provam
que não há dispatch nem mudança do lifecycle. Governança pós-merge
`40524003091` SUCCESS; CI `40524003195` em andamento nesta escrita.

Delta seguinte identificado no Portal: consulta recebia resposta canônica, mas
a descartava ao fechar o diálogo. O resultado passa a exibir status, chave e
protocolo opcional como texto, sem interpretar HTML ou inferir autorização a
partir de um recibo. Mutações exibem confirmação de registro interno, distinta
de confirmação fiscal. Resposta atrasada não altera a navegação mais recente.

Lint/typecheck/build e 18 testes frontend PASS; validadores plano/BUILD PASS.
Três regressões browser cobrem consulta autorizada, pendente e não encontrada,
ausência de protocolo e texto não interpretado como markup. Execução browser
local bloqueada por download inválido do Chromium; exige E2E remoto SUCCESS.
BLD-02 permanece IN_PROGRESS. Não houve deploy solicitado, migration, provider
selecionado ou operação fiscal real. Próximo passo: CI deste delta e revisão
final da matriz BLD-02, antes de promover estado ou iniciar BLD-03.

### BLD-02 — aceite interno confirmado (27/10/2026)

Este registro prevalece sobre os checkpoints anteriores em andamento: PR #258 consolidou #256/#257, merge aa04c8b2b63384880e3d6a98f41771b2f0415c8f, CI/Governança pré e pós-merge SUCCESS. Matriz completa em docs/checkpoints/NFV1_BLD02_INTERNAL_CLOSEOUT_2026-10-27.md. Ambas as revisões intermediárias foram encerradas como substituídas, com histórico preservado. BLD-02 DONE interno; primeiro bloco aberto BLD-03. As 59 tarefas globais não foram alteradas. Nenhum deploy, credencial ou operação fiscal oficial foi solicitado.

- **Bloqueio de integração do fechamento:** a Railway confirmou auto-deploy do Portal após #258. Novos merges aguardam resolução autorizada do vínculo main→deploy, conforme AGENTS.md. Detalhes e proposta no checkpoint de fechamento; nenhuma infraestrutura alterada.


### BLD-03 — correção do gate PostgreSQL da PR #260 (28/10/2026)

Main `e751ffb368828ea3387b0f49eeab5e467e2ce4ba`: CI #1198/Gov #621 SUCCESS.
PR #249 já integrada com a correção de preflight; não republicar ou reauditar.
Na PR #260, CI #1202 (`40609828877`) teve 2570 PASS/3 SKIP e uma falha:
o teste isolado de concorrência convertia a URI em conninfo textual, rejeitado
pelo contrato de PostgresFiscalDatabase antes de testar qualquer admissão.
A correção preserva a URI e codifica search_path na query como os testes
duráveis existentes; mantém host local, schema único, concorrência 3/12,
hash do IP e negação por tabela ausente. Cleanup agora cobre falha no
construtor. Contrato de produção e assertivas não foram relaxados.

Nova CI completa no HEAD corrigido é obrigatória; sem aprovação por SKIP local.
BLD-03 permanece IN_PROGRESS. Merge retido pelo vínculo main→auto-deploy
do Portal documentado no fechamento BLD-02; não houve alteração Railway,
deploy solicitado, credencial, preço, trial_days ou migration persistente.

A mesma montagem de DSN foi corrigida no harness PostgreSQL do E2E de trial,
que só executa após Pytest na CI; preserva a mesma prova browser e schema único.

> **2026-11-19 — REC-04 — incremento de evidência documental (base `d38c872dba2c`).** Nesta entrega: bytes originais previamente revisados, em diretório de política por escopo `<sale_policy_key>.evidence/<sha256>.bin`, máximo 2 MiB por arquivo/16 MiB por decisão, verificação do SHA-256 na resolução/instalação, retenção no arquivo fiscal canônico na mesma UoW da reserva e revalidação na recuperação. Sem segunda persistência ou aceitação de upload do navegador como autoridade. Requer provisionamento autorizado dos documentos e revisão fiscal; não equivale à comprovação de autenticidade/aceitação externa. Testes escritos, não executados; sem CI, merge ou deploy; REC-04 segue aberto até certificação normativa e operacional.


## HISTÓRICO — snapshot reconciliado em 19/11/2026 — 59 IDs + SP-22/MG-20 + Cajamar

[Reconciliação individual do código CURRENT](audit/NFCORE_CURRENT_RECONCILIATION_59_TASKS_42_MUNICIPALITIES_2026-11-19.md), auditoria commit `f97ba0aacc5d11b6af7cf786f99b3184e80a7d39`, SHA de engenharia auditado `79bee7c64e3b2e984fb9517d190d2ca6b128a573`. Preservados IDs/ordem e provas históricas. As dimensões de engenharia, certificação, operação e dependências externas são independentes. Não reimplementar por checklist antigo. Cajamar é célula adicional; corrigidas jurisdição do candidato de substituição e montagem Contabo, permanecem GAP-CAJ-01/02/03. Inventário inicial individualizado, não auditoria exaustiva das operações. Nenhuma CI, merge ou deploy nesta rodada.


## HISTÓRICO — snapshot 19/11/2026 — delta de Cajamar após reconciliação 59/43

**SHA de engenharia:** `0cdd034a293696e376aafd70923a42bfe7dced0f`, ver `docs/operations/CAJAMAR_GEISWEB_RUNTIME_PROVISIONING.md`. Preservadas emissão/consulta de lote/cancelamento/XML e autoridade canônica. GAP-CAJ-01 avançou: intent durável, códigos incertos fail-closed e ConsultaNfse por nota original conectada a Portal/arquivo (`5430c180`, `c3c80feb`, `b129fe6e`, `b52ab1eb`). Sem status oficial inequívoco no manual público, confirmação final de cancelamento incerto depende de contrato/prova autenticada adicional; consulta não muda lifecycle. GAP-CAJ-02: revisão humana agora arquivada, sem simular substituição; integração da confirmação municipal exige formato/contrato comprovado. GAP-CAJ-03: indisponibilidade de impressão oficial em homologação documentada e refletida no Portal; PDF municipal não fabricado (`0cdd034a`). Testes novos escritos, ainda não executados. **IMPLEMENTED_NOT_CERTIFIED** no escopo entregue; não declarar Cajamar nem NFCore completo. Sem CI, merge ou deploy. Não reabrir construção existente sem evidência de regressão.
