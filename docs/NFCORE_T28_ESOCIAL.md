## 16/12/2026 — Candidata à revisão interna da T28

Escopo da Master, linha 33. Os dez eventos abaixo usam o pacote de 14/12/2026 com SHA-256 5629b7086ba2f59f482fda1aa5a7c4400e09d4456725f7f3ff5a429729f8fd8d. A versão é fixada pelo código. Os registros anteriores deste documento são históricos.

- S-1000, S-1010 e S-1020 usam o perfil do empregador, rubricas e lotação revisados.
- S-2200, S-2206, S-2230 e S-2299 usam cadastro, revisões e comprovantes. A admissão inicial aceita T23 antes do primeiro comprovante T25.
- S-1200 mensal cobre componentes variáveis e matrículas CLT 101 na mesma lotação com descontos consolidados na matrícula principal declarada. Cada matrícula exige admissão na fila. As prévias de 13º usam o recibo T25 selecionado, com primeira parcela mensal e segunda anual. Retroativos de salário usam instrumento T26 fechado e períodos anteriores discriminados após conciliação T27.
- S-1210 usa liquidação salarial T24 comprovada. S-1299 usa competência, remuneração e liquidações. Nenhuma prévia cria pagamento. Não projetar reflexos mistos de CCT em eventos T25 nem valores de liquidação de 13º sem fonte específica. Demonstrativos especiais restringem-se a vínculo único. O sandbox não reproduz todas as regras do ambiente nacional.

Prova local em Python 3.12 e PostgreSQL 16.2 isolado com PYTHONPATH=src. Executar python scripts/check_t28_esocial_official.py com o ZIP oficial (10/10), definir NFCORE_TEST_POSTGRES_DSN e NFCORE_ESOCIAL_SCHEMA_ARCHIVE e rodar python -m pytest tests/test_t2[3-8]* (231 PASS), depois tests/test_t28* sem ZIP (42 PASS, sobreposição). Ruff, Mypy 576 fontes, lint, typecheck, 32 testes frontend, build e 136 Playwright em Chromium local PASS. A jornada HTTPS S-1000 inclui cofre sintético, histórico e recibo. A cadeia HTTP dos dez eventos usa manifesto sintético do servidor e transporte simulado. Ver tests/test_t28_reviewed_events.py e tests/e2e/t28_esocial.spec.js.

Aguardar os resultados remotos da candidata e a T2 efetiva na #699. Revalidar o HEAD antes de pedir merge. Sem alteração de produção, homologação fiscal, envio real ou certificação pós-merge.

# T28 — Motor eSocial (XSD + Sandbox)

15/12/2026 — IN_PROGRESS, primeira fatia de código. Base #698 integrada e CI pós-merge #4065 aprovada. Master 45/51, ERP 18/18.

Escopo literal: S-1000, S-1010, S-1020, S-2200, S-2206, S-2230, S-2299, S-1200, S-1210 e S-1299 (dez eventos). Reutilizar DP/folha T23–T27, autoridade existente de empresa/unidade/ambiente, XML, cofre A1 e filas. Nenhuma transmissão real.

## Primeira fatia

- Catálogo dos dez eventos e carregamento offline de arquivo ZIP XSD com SHA-256 aprovado pela composição.
- Reutilização de SchemaResource, SchemaSet e XmlSchemaValidator; limite de tamanho e rejeição de dependências não contidas no pacote.
- Validação do evento, ambiente restrito e identificação do empregador comparada com a referência resolvida pelo servidor. Não equivale a RBAC ou autorização de envio.
- Testes com XSDs estritamente sintéticos escritos; CI própria obrigatória. Nenhum PASS de teste novo declarado.

Fonte: https://www.gov.br/esocial/pt-br/documentacao-tecnica/ (S-1.3 NT 08/2026, pacote de 14/12/2026). O ZIP oficial não pôde ser baixado no ambiente de execução; digest real não conhecido. Não usar o fixture sintético como schema oficial. Fixar e revisar o ZIP oficial antes da composição operacional; versão de 18/01/2027 não antecipada.

## Gates ainda abertos

1. Importar e conferir o ZIP oficial, dependências e manifesto, compilar os dez schemas.
2. Projeções determinísticas do DP/folha, dados faltantes e regras de precedência/retificação; sem inventar CPF ou fatos fiscais.
3. XMLDSig conforme protocolo oficial, identidade A1 governada pelo cofre existente, verificação e XSD após assinatura.
4. Fila persistente com isolamento, idempotência, auditoria, reenvio e resposta simulada; integrar Portal/HTTP/RBAC.
5. Testes dos dez eventos contra XSD oficial, jornadas positivas e negativas, PostgreSQL, E2E, CI integral, governança, T2 efetiva e revisão. Atualizar Master XLSX.
6. Merge somente com autorização específica e pós-merge aprovado; T29/H01 bloqueadas.

Sem deploy, certificado real, envio, efeito fiscal ou homologação externa. Auditoria independente integral no fechamento V1.


## Segunda fatia — assinatura interna

Manual de Orientação do Desenvolvedor v1.16, seções 6.7 e 8.4 (https://www.gov.br/esocial/pt-br/documentacao-tecnica/manuais/996775-manualorientacaodesenvolvedoresocialv1-16.pdf): assinatura enveloped de todo o documento, URI vazia, RSA-SHA256 e C14N. Reutilizado append_nfse_signature no perfil whole_document, sem duplicar a infraestrutura criptográfica. Verificação do digest, identidade do certificado previamente resolvido, assinatura e XSD após assinar; rejeição de produção, empregador divergente, material inválido e assinatura anterior. Testes dos dez eventos com certificado sintético escritos. Ainda sem composição de identidade do Vault, pin do pacote XSD oficial ou CI aprovada. Nenhum envio ou efeito fiscal.


## Terceira fatia — fila simulada

O adapter de simulação usa FiscalOutboxService, DurableFiscalOutboxWorker e a seleção canônica de escopo/operação. Enfileira somente código e digests após verificação XMLDSig/XSD. Recibo explicitamente simulado, sem XML/CPF/CNPJ em payload da fila, sem transporte externo, sem registro no Worker live. Testes escritos para replay, conflito, segregação, reinício SQLite e conclusão única. Ainda faltam composição operacional, persistência canônica do XML, revisão dos dados DP, jornadas Portal e PostgreSQL no recorte específico T28. Não declarar envio, homologação ou certificação.


## Aquisição governada do XSD oficial

A URL exata publicada pelo eSocial foi confirmada na página de documentação técnica. O ambiente de edição não resolve DNS e a ferramenta de leitura Web não entrega ZIP binário. Workflow independente, somente leitura, condicionado à PR T28 do próprio repositório, coleta o ZIP público e o SHA-256 como artefato de revisão. Não modifica a CI integral, não lê segredos, não faz deploy, não transmite eventos e não promove automaticamente um hash baixado a pin confiável. Conferir conteúdo, proveniência e resultado antes de incorporar o pacote oficial. Este gate não substitui a compilação e testes de eventos reais contra os XSD.


## CI #4066 — diagnóstico e correção

No HEAD 560ba91e4660adf04dd36395a4f969fee746fbe7, Ruff, governança #3467, completude #1946 e aquisição oficial #1 PASS; Mypy falhou em esocial_schema.py:55, pois lxml-stubs 0.5.1 omite DocInfo.doctype. O atributo existe no runtime: leitura com Protocol estrutural explícito e cast, sem ignore de Mypy ou remoção da proteção. Regressão UTF-16 escrita para garantir rejeição de DOCTYPE que não aparece na busca ASCII. Nova CI integral obrigatória.

O artefato oficial #16952790499 foi baixado e inspecionado independentemente: ZIP interno com 231.855 bytes, 52 membros, SHA-256 5629b7086ba2f59f482fda1aa5a7c4400e09d4456725f7f3ff5a429729f8fd8d. Os dez schemas selecionados compilaram com lxml e resolução offline no ambiente de inspeção, sem dependência ausente. Esta evidência não equivale a validar XMLs de folha nem ao PASS da implementação T28. Pin e composição operacional ainda pendentes.


## Pacote oficial e gate dos dez eventos

O SHA-256 oficial efetivamente recuperado pelo workflow foi fixado em `OFFICIAL_ARCHIVE_SHA256`: 5629b7086ba2f59f482fda1aa5a7c4400e09d4456725f7f3ff5a429729f8fd8d. Os dez exemplos sintéticos foram conferidos localmente contra os XSD oficiais com estrutura XMLDSig de teste; 10/10 aceitos estruturalmente. O workflow passa a exigir o digest e a executar o código real de assinatura, verificação, XSD e rejeições para todos os dez eventos, sem promover um teste de layout a homologação de regras de negócio. CI #4067 do HEAD 3c640cea aprovada (9.316 Python PASS, 1 skip, 133 Playwright); novo HEAD exige nova CI. Dados e jornadas de produção permanecem bloqueados.


## Integração incremental com DP, cofre e Portal

A consulta em Configuração → Unidades → Folha de pagamento → eSocial reutiliza payroll_context (sessão, escopo, RBAC e MFA), a projeção oficial do empregador, o histórico mensal e as provisões. A prévia S-1010 deriva código, descrição, natureza e vigência da revisão atual de T23 e exige revisão explícita das incidências ainda ausentes no cadastro. O mesmo cofre EncryptedA1Vault resolve o A1 do CNPJ e escopo autenticados; o XML assinado é validado no ZIP oficial fixado. Configuração opt-in: NFCORE_ESOCIAL_SCHEMA_ARCHIVE aponta para a cópia local do ZIP revisado; nenhuma instalação/configuração foi aplicada. Resposta no-store e download marcado como prévia sem transmissão. A prévia não é reserva de ID, evento persistido ou recibo. Não conecta a fila ao Worker live. Os outros nove eventos, a persistência/encadeamento e a jornada de fila/recibo com fontes reais ainda não estão concluídos. A CI nova e os gates de integração devem ser conferidos.


## Correção de incompatibilidade do ZIP oficial

O gate #3 falhou antes da assinatura, no parser: xmldsig-core-schema.xsd contém uma declaração histórica DOCTYPE desativada dentro de comentário XML. Reprodução local com o ZIP fixado confirmou DocInfo.doctype vazio. A correção distingue apenas a inspeção de XSD da entrada de eventos: mantém resolve_entities=False, load_dtd=False, no_network=True e rejeição por DocInfo de DTD efetiva em ambos; mantém a barreira de bytes para XML de eventos. Regressão escrita para comentário permitido e DTD real recusada. Nova CI obrigatória.


## Testes da primeira jornada Portal/DP/A1

Testes escritos para sessão/RBAC, CSRF, unidade, tenant, revisão obsoleta, fonte de rubrica canônica, A1 cifrado de teste e download sem transmissão. O workflow dedicado passa a executar a jornada contra PostgreSQL descartável, cofre real com identidade sintética e ZIP oficial, sem fallback de schema. A CI geral conserva os casos fail-closed sem pacote. Resultados do HEAD ainda precisam ser confirmados.


## Evidência oficial e correção de tipagem

Gate XSD oficial #5 SUCCESS no HEAD dd610bde1fb4060e3e87cf73fd37a5c79e370f73: 10/10 eventos sintéticos assinados com verificação e casos negativos PASS (https://github.com/faabio3131/nf-core-v001/actions/runs/49700381294). CI geral #4070 falhou exclusivamente no Mypy: lxml-stubs tipa nsmap como dict[str,str], enquanto o builder usava chave None para namespace default. Ajustado para prefixo explícito sem alterar URI, conteúdo fiscal ou validação. A fixture A1 usa o mesmo formato DER do teste de cofre existente. A evidência oficial #5 não cobre a nova jornada Portal, ainda submetida aos gates próprios.


## 16/12/2026 — continuidade após CI #4075

Base candidata ffd4357a9102f126a8a0bdc1207799fb1ff53c51: CI #4075, governança #3476, completude #1955 e gate XSD oficial #10 PASS; 9.320 Python e 133 Playwright, 1 skip prévio, 573 fontes Mypy. Incremento de prévias S-1000, S-1020 e S-2230: perfil do empregador resolvido pela autoridade existente, hash de referência no mesmo escopo, dados complementares explicitamente revisados para empresa privada comum, recibos T25 emitidos com identidade e integridade verificadas para afastamento, sem persistência de CPF adicional. O recorte S-2230 não inventa retorno e usa referência de revisão se o último dia for confirmado. Reaproveitados o envelope, cofre A1, XSD fixado, sessão/RBAC/CSRF/MFA. Testes PostgreSQL e workflow oficial ampliados. Fonte: https://www.gov.br/esocial/pt-br/documentacao-tecnica/leiautes-esocial-versao-s-1-3-nt-08-2026/index.html. Pendências: validar nova CI, interfaces Web adicionais, projeções S-2200/2206/2299/1200/1210/1299, persistência e encadeamento outbox. Recortes especiais, retificações e regras externas não certificados. Master 45/51, T28 IN_PROGRESS. Sem merge/deploy/envio.

## 16/12/2026 — T28 IN_PROGRESS — projeções e jornada isolada

Branch feat/nfcore-t28, PR #699, main 84e456249384228e4fc66d9c5f6a9d4c1d933fa8. Predecessor d4721b31005a0e7eebbd26ec3f8e58e6b2124ba1 com [CI #4076](https://github.com/faabio3131/nf-core-v001/actions/runs/49713900560), [XSD #11](https://github.com/faabio3131/nf-core-v001/actions/runs/49713900646) e governança #3477 PASS. Completude #1956 sem T2 efetiva em Draft. Não transferir o resultado ao novo HEAD.

- S-2200/2206 vinculam trabalhador e contrato T23, comprovante T25 e complementos revisados. Recorte CLT comum, brasileiro, categoria 101. Alteração de cargo exige revisão anterior e confirmação do nome. S-2299 usa rescisão T25, data, motivo revisado e projeção de aviso quando aplicável.
- S-1200 usa folha T24 recalculada e conferida com o fechamento, vínculo único, remuneração fixa e rubricas de descontos revisadas. S-1210 exige dia, competência de liquidação e evidência compatíveis, com líquido da folha. S-1299 separa competência de trabalho e de pagamento e verifica provisão T27 quando presente. Não representa fechamento irrestrito.
- Portal com revisão, download assinado e consulta de fontes. Simulação desligada por padrão. Somente o ambiente descartável de testes injeta SyntheticPlan com chaves efêmeras, fontes sintéticas explicitamente admitidas, impressão do certificado e dependências exatas. Nenhuma opção HTTP para cadastrar fontes ou chaves. Nenhum dado real autorizado.
- Migração DP explícita no PostgreSQL isolado. Histórico de inserção com RLS, AES-GCM e escopo autenticado. Arquivar antes de enfileirar. Revalidar fontes, recuperar XML original em reexecução, usar FiscalOutboxService e DurableFiscalOutboxWorker limitados à operação simulada. Recibo simulated-esocial, sem protocolo oficial. Não conectar ao worker produtivo.
- Testes locais deste incremento em Python 3.12 e PostgreSQL 16.2. SHA-256 do ZIP oficial conferido, scripts/check_t28_esocial_official.py 10/10. Com NFCORE_ESOCIAL_SCHEMA_ARCHIVE e NFCORE_TEST_POSTGRES_DSN, pytest tests/test_t2[3-8]* 227 PASS. Em separado, sem arquivo XSD, pytest tests/test_t28* 38 PASS. Não somar suítes. Jornada HTTP dos dez eventos com cofre sintético e 20 registros no histórico. Playwright t28_esocial.spec.js 2 PASS em Chromium local com HTTP simulado, 390 e 1280 px. Ruff, Mypy 576 fontes, lint, typecheck, 32 testes JS e build PASS.
- T28-R1 — expandir fontes sem dependência de recibo T25 prévio para admissão, folha variável, múltiplos vínculos, 13º e diferenças T26. T28-R2 — reforçar a validação de precedência por competência e de recuperação após interrupções. T28-R3 — validar a jornada completa no navegador com backend, gates integrais no HEAD, T2 fora de Draft e reconciliação final. Sem homologação fiscal externa. Auditoria independente reservada ao fim da V1. Sem autorização de merge. T29 bloqueada.

## 16/12/2026 — segunda revisão local, sem promoção

A árvore publicada em fd2572085ba47b04a57c891c079ad0ce48d35c18 recebeu XSD #12 e governança #3478 PASS. A execução #1957 não aplicou T2 em Draft. A revisão a seguir exige CI própria.

- T28-R1 parcial. T23 permite admissão antes do primeiro recibo, amarrada às revisões de trabalhador e vínculo. Quando há T25, exigir comprovante e vínculo de identidade. Componentes variáveis devem fechar exatamente com o bruto T24 e ter rubricas próprias. Reutilizar reconciliação T27 para eventos T25 e diferenças T26. Faltam a expansão para múltiplos vínculos e a discriminação completa de 13º e retroativos em demonstrativos específicos.
- T28-R2. Falha reproduzida após enfileirar e antes de consumir, quando a próxima sessão HTTP gerava outra correlação para a mesma entrega. Recuperar a correlação original do registro cifrado, sem alterar a autoridade de deduplicação da fila. Reexecução, revisão obsoleta, dependências transitivas, matrícula, CPF, lotação, demonstrativo e competência verificados no recorte sintético.
- T28-R3 parcial. Jornada HTTPS S-1000 via navegador, autoridade sintética de empresa em ambiente de teste, cofre descartável, XSD oficial, PostgreSQL, download e recibo. Rodar Playwright com NFCORE_ESOCIAL_SCHEMA_ARCHIVE e NFCORE_TEST_POSTGRES_DSN de teste. Sem o ZIP, a jornada HTTPS específica não é coletada. Provas locais desta revisão com PostgreSQL isolado e XSD oficial, 228 testes T23–T28 e 136 Playwright aprovados. Sem ZIP, 39 testes T28 aprovados separadamente. Mypy 576, Ruff, lint, typecheck, 32 testes JS e build aprovados. T2 efetiva, revalidação integral do mesmo SHA e autorização de merge pendentes.
