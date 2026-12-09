> **CURRENT — 09/12/2026:** #671 MERGED em `aa852ea75df5a409f47fb5bb4f4b0c3dcaca29a1`, árvore idêntica à candidata `d0f7979a2f76adceba455d231ddcb6995a6fdcc8`; CI pré-merge #3916, T2 efetiva #1739, [CI pós-merge #3917](https://github.com/faabio3131/nf-core-v001/actions/runs/48235278836) e governança #3321 SUCCESS. 8.124 Python PASS, 1 skip, 127 Playwright, 31 frontend, 3 SDK TS. A remediação P2-01 está integrada e aprovada nos testes; parecer Gemini R2 não executado por decisão do proprietário, auditoria independente diferida para o final da V1. Manter P3-01/P3-02 para revisão final. Fatia de vendas aprovada no escopo interno, sem certificação de toda a 1E: ainda reconciliar #641, gateway, SDK, packs e provas remanescentes. Production ainda na #663; promoção autorizada sob gates operacionais, não executada. Este CURRENT prevalece sobre o estado Draft e os gates históricos abaixo. [Fila única](audit/NFCORE_PR_RECONCILIATION_LEDGER_CURRENT.md).

# UIR-001 / 1E — Origem histórica de vendas NF-e/NFC-e
Checkpoint 07/12/2026 BRT. Candidata Draft, construção parcial da segunda fatia.
BASE 4e202dd3d955a1b58328f56bd68ab5854ae77c4e; #670 DONE_CERTIFIED_INTERNAL, CI 47965818729, governança 47965818805.
#641 histórica HEAD 30273674480cde9b6af6a04b08ca5a63f03fdad8 somente leitura.
Production a489cfb090f52ac40ecaa0a8da47ed697c6db8ff e #639/#641/#642/#653/#664 protegidas.

## CURRENT -> TARGET e escopo deste incremento
A preparação v1 possui o mesmo ledger de origem e command, e o arquivo
preparation-input já pinado ao fingerprint do request XML e à reserva fiscal.
Os recibos anteriores de venda contêm apenas document_id e não provam que uma
revisão específica foi usada. O prefixo native-sale- cobre Portal e Bridge;
não pode ser utilizado sozinho para classificar origem governada. Não inferir
origem antiga de uma revisão hoje aprovada ou do nome do consumidor.

Esta candidata captura o pin da revisão histórica autenticada, binding, source,
pack/use case, fingerprint do ledger e do arquivo e hash do XML no próprio
recibo da fonte existente, com HMAC e chave do registro já configurada.
Sem segundo ledger, segunda regra fiscal, segredo, migration ou alteração de API.
O callback existente da preparação assina e completa a prova na mesma UoW.
Replay verifica igualdade e não sobrescreve a prova. A validação explícita no
replay interno impede criar a prova retroativamente quando o recibo original
está ausente. Um replay cru não pode sobrescrever recibo governado.
Leitura histórica é somente leitura e não requer aprovação corrente.

## Critérios e testes
NF-e/NFC-e reais em ambiente de teste sintético, persistência e replay com nova
chave, revisão revogada depois da preparação, origem inexistente/corrompida,
nenhuma reparação silenciosa. Preservar testes da primeira fatia e catracas;
executar SQLite/PG, Ruff, Mypy e CI integral, depois revisão independente.
Não afirmar que os novos testes passaram antes dos logs.

## Pendências obrigatórias (não certificadas neste incremento)
- Integrar esta prova à mesma fronteira S2S, aplicação e handlers ISSUE e
  RECONCILE para XML; exigir grant/binding exato, ação de use case e readiness;
  diferenciar documento legado sem prova de documento comprovadamente não
  governado, sem bloquear indiscriminadamente Portal ou outros consumidores.
- Resolver política de tratamento dos documentos Bridge anteriores sem prova.
  Não conceder autoridade retroativa, nem inventar migração ou revisão histórica.
- Primeiro ISSUE: revalidar revisão, catálogo, política, perfil e provider sob
  as autoridades/locks canônicos antes do claim, sem revalidar aprovação atual
  para recuperação legítima de submissão incerta. Verificar seleção do provider,
  inclusive recuperação após rotação, com testes de concorrência e no-I/O.
- Testes adversariais de isolamento, ações, payload, conflito e recuperação para
  ambas as famílias e todas as rotas; reconciliação de provas restantes #641.
- Não ampliar pack SALES para NFS-e, não alterar matriz fiscal real, credenciais,
  production ou consumidores. Não iniciar publicação ou operação fiscal real.
- Parecer independente, T2 efetiva, autorização específica de merge e CI
  pós-merge continuam obrigatórios. Certificação integral final Claude Code.

## Limitação
O Commander não concluiu o preflight de criação do worktree por timeout na
checagem do PowerShell. Esta candidata será publicada diretamente por objetos
Git em branch exclusiva; não declarar execução local. CI remota é gate real.

## Incremento seguinte — classificação e revisão antes de novo claim

CI #3909 SUCCESS no HEAD 7889ab811f989ecfe2f707ef5b116190245bf753:
8020 Python PASS (12 casos novos SQLite/PG), 1 skip preexistente,
127 Playwright, 31 frontend, 3 SDK, Mypy 512. Governança e completude Draft
verdes. Não repetir essa CI para o mesmo código.

A decisão de arquitetura candidata é um discriminador interno de origem no
input já arquivado e vinculado ao fingerprint da preparação:
`nfcore-governed-sale` para preparação com revisão governada. Não altera a
fórmula do document_id, a chave de origem/comando, contratos HTTP ou packs.
O tipo `nfcore-bridge-sale` histórico é ambíguo; sem prova autenticada, sua
classificação é LEGACY_BRIDGE_UNVERIFIED, nunca "dispensado de governança".
Portal é distinguido por seu source_type arquivado. Marcador não concede
capability; a prova HMAC e as autoridades existentes continuam obrigatórias.
Ausência ou corrupção do recibo de nova venda governada não a reclassifica.
O tipo derivado também é rejeitado como alias de nova preparação de serviço.

O helper de revalidação para um futuro primeiro claim reutiliza os locks
canônicos de organização/unidade/binding/perfil/módulo e o registro pinado,
aprovação vigente, review_material, política, perfil e produtos arquivados.
Reavalia o instante após aquisição de locks de revisão. É read-only, não
seleciona provedor, não executa I/O e não substitui readiness ou autorização
S2S. Recuperação histórica deve usar exclusivamente a prova original e
a autorização de consulta aplicável, sem exigir revisão corrente.

**Ainda obrigatório antes da certificação:** conectar o discriminador e a
prova aos endpoints e à aplicação ISSUE/RECONCILE, incluindo grant exato,
independência de ações, seleção e locks do provider para XML, concorrência
de alterações de produto/política e compatibilidade das rotas. Definir a
política operacional para documentos Bridge anteriores sem prova, sem
conceder aprovação retroativa ou interromper recuperação legítima de
transmissão anterior. Não foi alterada a permissão desses documentos neste
incremento. Nenhuma alteração de produção. Testes adicionados ao pacote
local não são aprovação antes da CI; o próximo HEAD deve ser validado.

## Incremento — conexão do guard ao ciclo de vida XML

CI #3910 SUCCESS no HEAD 1e6582cbb47e2b72bfaf9de4f809cfac7570e83f,
8030 Python PASS/1 skip, 127 Playwright, 31 frontend, 3 SDK TS,
Mypy 512, governança e completude Draft PASS. Não repetir essa execução.

O mesmo serviço de aplicação agora exige contexto S2S confiável para
venda Bridge: preflight antes da seleção do gateway, verificação na UoW
do claim e antes/depois de query de recuperação. A decisão de autoridade
usa o input arquivado e não apenas o prefixo. Portal genuíno mantém sua
fronteira existente. Nenhum payload pode fornecer authority/pack.
Revisão original, binding, pack, ação e readiness são exigidos;
revalidação da revisão corrente somente no primeiro despacho. O guard
não cria novo ledger, API ou motor.

Decisão candidata conservadora, ainda sujeita a revisão do proprietário:
origem Bridge histórica ambígua sem prova não permite primeiro despacho.
Recuperação/replay de transmissão anterior exige recibo legado íntegro,
binding atual único da unidade, escopo exato e ação declarada; a unicidade
atual não comprova revisão ou binding original e não permite emissão nova.
O fluxo raw de preparação pode produzir origem ambígua; sua compatibilidade
operacional precisa ser resolvida e comprovada antes de merge.

Limitações: seleção/lock exato do provider XML e replay sem dependência
de configuração atual continuam pendentes; concorrência de alteração
de catálogo/política, tratamento de erros do Portal, atualização de
contratos e matriz HTTP positiva/negativa ainda obrigatórios.
Novos testes diretos verificam que o serviço de aplicação não aceita
emissão/recuperação sem autoridade. Sem certificação deste delta até CI.
Não declarar a segunda fatia concluída, não enviar ao Gemini ainda.

A complementação de contrato v2, conversão de negação de autoridade
para HTTP 403 no Portal e cenários HTTP sintéticos foram adicionados.
Testes propostos: recuperação após revogação, ISSUE e RECONCILE
independentes, grant wildcard, primeiro despacho negado com prova
ausente/revogação, legado sem prova e bypass direto da aplicação.
A recuperação/seleção de provider real e a compatibilidade de modo raw
continuam pendências; os fakes não são prova de configuração de provider.

## Seleção e recuperação do provedor XML — candidata

CI #3912 SUCCESS no HEAD 8d0623864887af4e567b1bd05b02126413a656ca:
8048 Python PASS/1 skip, 127 Playwright, 31 frontend, 3 SDK, Mypy 512,
governança e completude Draft PASS. Não repetir CI para esse código.

O primeiro ISSUE de venda Bridge usa o repositório de provider binding
existente sob lock de linha PostgreSQL (SQLite BEGIN IMMEDIATE). A seleção
do adapter na composição confiável é comparada à identidade do binding
na UoW do claim e à família fiscal da chave de acesso. Após adquirir o
lock, revalida a revisão. O arquivo fiscal existente recebe identidade do
provider, binding, tentativa, fingerprint e chave de acesso com HMAC da
chave do registro existente, atomicamente com o claim. Sem nova tabela,
segredo ou regra por consumidor. Resposta de outro provider é recusada.
Replay não consulta configuração corrente de autorização; RECONCILE usa
o adapter histórico, sem resolver novamente o binding AUTHORIZE após
rotação. A ação/readiness de consulta e prova antes/depois do I/O
continuam exigidas. Outras famílias preservam sua composição anterior.

Compatibilidade candidata: Bridge histórico sem prova não ganha emissão
nova. Consulta de claim histórico sem rota pinada exige recibo original,
escopo exato, binding atual único e QUERY independente. Não afirma que
unicidade atual comprova identidade histórica. A insuficiência dessa
evidência e o caminho raw prospectivo permanecem em análise; não declarar
compatibilidade integral nem certificar este delta antes das provas.

Novos cenários propostos: provider ausente/desabilitado/diferente sem I/O,
pin por modelo, recuperação/replay após rotação. Gate cumulativo,
concorrência e auditoria independente pendentes.

O contrato de alvo XML foi extraído da preparação e reutilizado no claim
e na seleção do adapter; não há regra de roteamento duplicada por produto.
O lock do provider usa exatamente o município arquivado, inclusive MG e
SP modelo 55, igual à preparação. Não aceita fallback estadual. Testes
usam os vínculos reais das fixtures, gateways sintéticos de identidade
equivalente e um writer concorrente que só prossegue após o claim.


### Complemento candidato — provedor e compatibilidade histórica (08/12/2026)

- O claim XML do Bridge usa o binding exato de tenant, unidade, ambiente, modelo,
  município e operação AUTHORIZE, com lock transacional do repositório canônico.
  A composição deve selecionar o adapter identificado pelo binding antes de
  persistir TRANSMITTING. A rota fica vinculada ao fingerprint e à geração
  da tentativa, no arquivo fiscal existente e na mesma transação do claim.
- RECONCILE não seleciona novamente o provedor de autorização: usa a rota
  histórica. Se a evidência estiver ausente num claim novo ou for inconsistente,
  bloqueia. A resposta também é conferida contra a identidade esperada do adapter.
- Novo raw Bridge: a origem fica comprometida por SHA-256 no input arquivado,
  preservando a identidade externa, document_id e chaves existentes. ISSUE
  exige a habilitação explícita do modo raw já existente, autoridade exata,
  política e perfis atuais. A rota raw usa digest de arquivo, não HMAC; não
  é uma prova criptográfica contra adulteração arbitrária do banco.
  A origem governada continua exigindo HMAC e revisão válida no primeiro claim.
- Legado sem prova: nunca infere origem pelo único binding atual. Replay exato
  da preparação original pode registrar evidência da identidade da fonte,
  sem alterar o recibo anterior ou criar aprovação retroativa. Documento antigo
  ainda READY_TO_TRANSMIT permanece bloqueado. Consulta de transmissão anterior
  exige essa evidência e binding QUERY exato do alvo fiscal. Quando a fonte
  original não puder ser comprovada, fica bloqueado para tratamento governado.
- Sem DDL, migration, ampliação de capabilities, segredo novo ou homologação real.

**Gate de certificação cumulativa:** CI integral do novo HEAD, Ruff/Mypy,
SQLite/PostgreSQL, regressões de Portal, raw, preparação de serviço, governança,
idempotência, contratos e concorrência. Nenhuma aprovação do HEAD anterior
é transferida ao novo. A prova de configuração de política em arquivo é
reavaliada antes do claim, não constitui lock transacional do filesystem.

**Escopo obrigatório de auditoria independente:** verificar diffs cumulativos
desde o SHA de base da #671, lock e isolamento de binding/provider, order of locks,
TOCTOU, concorrência e crash entre claim e I/O, rotação do binding, ausência de
rota, conflito de resposta, tentativa de downgrade da origem governada, replay
do raw, legado sem evidência e identidade cruzada entre hosts, tenant e unidade.
Confirmar que não há novo caminho de autorização implícita, nem mudança nos
contratos públicos ou na regra de não retransmissão. Validar evidências de CI
no SHA final. A auditoria independente não foi executada neste checkpoint.

### Remediação CI #3914 — 08/12/2026

A CI #3914, HEAD `42841c7ec1f085e28d998d7df79c0658582e1bd2`, aprovou Ruff,
Mypy, governança, completude e referência RFB V0073 (HIT), mas falhou no
Pytest: 8062 PASS, 10 FAIL, 1 SKIP preexistente. Duas causas distintas:

- 4 casos de colisão venda/serviço e 2 de concorrência usavam um pack
  sintético somente de serviços, com extensão SALE_PREPARE mas sem casos SALE
  para NF-e/NFC-e. A autoridade de origem raw exige um único caso declarado.
  O fixture de teste agora declara os dois casos sintéticos de preparação;
  o pack original de serviços e os packs reais permanecem inalterados.
  Preservadas as asserções 409, a corrida com um único vencedor e as contagens
  de persistência. Novos cenários negativos cobrem ausência e ambiguidade de
  caso SALE em SQLite/PostgreSQL, para ambos os modelos.
- 4 casos de replay após rotação esperavam HTTP 200, embora o contrato
  `POST /v1/issuances` (OpenAPI v2 e executor Bridge) preveja 202 também em
  replay. A asserção passa a exigir 202 e reforça o estado authorized,
  replay verdadeiro, recovery_required falso, referência de resultado
  idêntica, um único despacho e uma única consulta, além do pin imutável.

Este delta altera apenas testes e documentação; nenhuma autoridade, regra
de negócio, código de produção, contrato HTTP, migration, pack real ou
workflow é relaxado. A nova CI integral é obrigatória no novo HEAD. Não
declarar certificação cumulativa, auditoria independente ou fechamento da
etapa 1E até evidências reais. Manter a PR #671 em Draft; sem merge/deploy.

## Remediação reconstruída R1 — UIR-1E-R1-P2-01 (09/12/2026)

Base exata `d3ef0aef4c317b2a3443116feaad480c0f61485f`, CI #3915
histórica, R1 reprovada. O patch anterior não pôde ser recuperado;
esta candidata é reconstruída dos arquivos-base verificados, não uma
reprodução byte a byte nem uma entrega certificada.

- Preservar extensão e política prospectivas no primeiro ISSUE. RECONCILE
  de raw/legado não depende de SALE_PREPARE, mas continua a exigir grant
  exato, binding, caso de uso SALE e ação/readiness independentes.
- Campo opcional `legacy_preparation` exclusivo de RECONCILE permite
  confrontar a preparação v1 original com o fingerprint e recibo do ledger.
  Não prepara, numera, assina, reserva, aprova nem retransmite. Exige estado
  TRANSMITTING para a primeira evidência. V1 permanece imutável; V2 guarda
  apenas identidade histórica, sem inventar provider histórico. O lock de
  linha do ledger existente serializa a gravação de prova; SQLite usa
  BEGIN IMMEDIATE. Nenhum DDL/migration.
- Perfil fiscal efetivo deve corresponder ao CNPJ arquivado e chave de
  acesso, UF e município. Revalidar sob locks existentes antes e após I/O;
  consulta externa continua fora da transação. Binding QUERY exato quando
  não houver rota original. Raw atestado conserva seu compromisso SHA-256;
  HMAC governado preservado. Não atribuir segurança contra adulteração
  arbitrária do banco ao digest sem chave (P3-01).
- Regressões adicionais NF-e/NFC-e via fixture SQLite/PG: remoção raw e
  troca da versão pack e binding, prova anterior/posterior, CNPJ/município divergente,
  prova alterada/ausente/malformada, READY, grant inexato, readiness sem
  RECONCILE e recuperação raw atestada após revogação.
  P3-02 Node20 rastreado separadamente. Gates integrais ainda pendentes.
- Limite: sem homologação real, nova emissão, merge ou deploy. R2, CI
  integral no novo HEAD, T2 e autorização específica continuam obrigatórias.
