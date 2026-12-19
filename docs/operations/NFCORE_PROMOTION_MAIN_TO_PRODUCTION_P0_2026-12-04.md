# NFCore — Promoção `main` → `production` (P0: levantamento e roteiro)

**Status: PROPOSTO. Não autoriza nada.** Documento de preparação (P0). Nenhuma ação em servidor, banco, branch `production` ou workflow é feita por este documento. Promoção é nível **N3** e exige aprovação explícita do proprietário (Fábio), por SHA, em cada etapa marcada.

Autoria: supervisor Claude, 04/12/2026, por leitura do GitHub. Revisão independente: pendente (agente executor ou outro revisor).

## CURRENT operacional de 04/12/2026 — promoção em preparação

Consulte a [PR #651](https://github.com/faabio3131/nf-core-v001/pull/651) e a [issue #447](https://github.com/faabio3131/nf-core-v001/issues/447) para transições posteriores à coleta. O roteiro das seções seguintes registra o planejamento original. A #636 já está integrada. O registro da manutenção e da recuperação do Worker em #424 prevalece sobre o estado histórico das imagens abaixo.

| Referência verificada por árvore completa | Commit | Árvore |
|---|---|---|
| main | `a1bfb2db6f6a20ce4c2bbe0d49abfdccce7cf58a` | `0b307722ea80cff6eaddbc1f40acab228e00652e` |
| production, checkout limpo da VPS e marcador | `886dc293dcfcc4d136a8f90185e437ef9ee1ce95` | `5b8b28ea883a978d77211fe71bf1a98b5cbd3288` |
| Candidata original #651, igual à main histórica e5139f07 | `dc49983ae9c8f219f113e71dad97597db879600c` | `a02237c6412941c259676c0731854af83fac68d3` |
| Candidata reconciliada #651 | `605f0c8cb3bfbfb59b5eefba423c6304e345f4cc` | `48d6e153bf83f7fdcb55371a783dede490c733b3` |

A main e a production divergiam em 1.517 e quatro commits. Os exclusivos eram os backports 7fa47d04 e 224561db e seus merges. O diff direto da candidata original contra a main atual continha apenas o ADR da #649. A nova candidata descende da production, da candidata anterior e da main com a correção da #652. O diff direto com a production tem 887 arquivos. Com a main, só há alterações no executor de deploy e seu teste. A comparação dos 27 caminhos tocados pelos backports mostrou 17 blobs idênticos e dez evoluídos; o roteador Iron, testes de CORS e delegação, cofre e schema DPS foram preservados. O middleware conserva a rota e a política de origem da #635 sob nome neutro.

| Evidência observada na Contabo | Resultado |
|---|---|
| Docker, serviços e dados | Contexto default, projeto nfcore. Base docker-compose.yml. PostgreSQL é o serviço db, contêiner nfcore-db, volume nfcore_dbdata. Os hashes do Compose coincidiram para API, Portal e DB. |
| Imagens da coleta inicial (IDs de imagem locais, SHA-256) | API 26ed19c170b7e3d313ae34d74d732f9fd811b9a8754497b77d0dea77f5f5a227; Portal 75ba6c8cb4e3f4a04ca552b0b0c955e443a7f3f31405a1fd8bd7e11d3597a120; Worker 4f0c2541a1953c5c6fa93a3e2ff0d5f044dd834861541c1f3c9442be47c7d148; DB f4610795587492cd4fb887c2dc3de301b813278bb6f616992061141b5f15ac36. As três imagens de aplicação não tinham rótulo de revisão. |
| Worker e Compose | Perfil worker-authorized, overlays compose.worker.opt-in.yml e compose.worker.host-db.override.yml, identidade GSM somente leitura. O processo GSM não requer chave do cofre local. Hash antigo d82a65ab… reproduzido com restart=no; a política viva e a atual versionada eram unless-stopped (hash 082ca0a2…). Não retirar a verificação de hash. |
| Banco e recuperação | fm_schema_migrations = 1–23; ledger comercial Cakto = 1–3. MFA e economia desligados. Guard da imagem implantada passou em produção, somente leitura. Dump de 04/12 03:45 no host: checksum verificado, restore descartável 56/56 tabelas. Segunda restauração completa com pg_restore --exit-on-error, 23 FKs, zero constraints não validadas e zero índices inválidos no schema public. Guard candidato PASS, API/Portal HTTP 200 e Worker ONESHOT no banco restaurado, rede interna sem portas publicadas. Não houve DDL produtivo. |
| A1 SISTEM | Um registro no mount persistente. ZIP canônico somente de ciphertext, 13.216 bytes, restauração por manifesto e cópia externa no PC com SHA-256 ad80ad6a4377486d4fd8406c9a79dc81d57da51b7a480736c8b447cd7227c655. Validação do arquivo restaurado em diretório temporário de memória, escopo do Portal e unidade autorizada no banco: duas leituras, AES-GCM, emissor, PKCS#12 e fingerprint coincidentes; vence 12/11/2027. Sem escrita no registro vivo. Recifragem de ensaio com chave efêmera em memória também preservou o fingerprint e a leitura com a chave original. |
| Custódia e possível exposição | Escrow GPG localizado no PC; recuperação PC/USB e snapshots constam da evidência histórica #462, comentário 6860111872. USB não montado nesta sessão. Relato de exibição local de variável em terminal, sem prova de audiência externa. Auditoria read-only 47373611836 aprovada. Rotação produtiva exige decisão própria, custódia separada da nova chave e preservação do par antigo até restaurar o novo. |
| Executor e manutenção | Cron de 5 minutos com flock externo. Original ba87ab2e…; executor da candidata inicial e45721a9… instalado sob a trava em manutenção específica autorizada. Anterior preservado. Freeze testado diretamente com retorno FROZEN. A manutenção recriou o Worker com a mesma imagem; seu arranque a frio falhou em require_current_schema. A imagem de 12/11 antecede a mudança do banco e não serve para rollback v23. Após autorização expressa, o Worker foi recuperado com a imagem de 886dc293, sha256:5990876b832d453599234e0ff9030cc18fa276abe06657c27c5c599a14b4decd. Teste no backup restaurado aprovado, health real aprovado, zero reinícios e hash de configuração correspondente. Identidades e digests de API/Portal/DB preservados; fila vazia na intervenção. |
| Regressão no ensaio e correção | O checkout real 886dc293 → dc49983a com umask 077 gerou o guard de migration com modo 0600, ilegível pelo UID 10001 na imagem. A #652 limita umask 022 ao checkout de fontes no avanço e no rollback. 31 verificações no simulador do executor aprovadas. O executor corrigido tem SHA-256 daf177dc2fd256c2074ebd0e0a88f1bdd786361f8c367f7edc5b534bd657a910. |
| CI | HEAD histórico dc49983a: quatro workflows SUCCESS, CI 47250353313, governança 47250353306, completude 47250353223, deploy 47250353203. HEAD 605f0c8c: CI 47448290010, governança 47448289954, completude 47448290008 e deploy 47448289959. Confirmar conclusões e aprovações na #651 antes da promoção. |
| Portal publicado | Em acesso real pelo navegador, o usuário proprietário abriu Visão geral. Unidades autorizadas ainda apareciam em JSON bruto e a autoridade de capacidades indicava Não. Observação da versão anterior à promoção; revalidar após o deploy. |

**Próxima ação operacional.** O ensaio de 605f0c8c em rede interna passou no guard, readiness da API, HTTP do Portal e Worker ONESHOT. O retorno em ensaio aos digests originais da API/Portal e ao Worker recuperado de 886dc293 passou, com schema v23 e verificações relacionais preservadas. Na #651 conferir ensaio e CI do SHA exato, instalação da versão corrigida do executor e autorização N3. Manter o freeze durante a promoção e registrar o SHA real de integração antes da publicação coordenada. Conferir as telas autenticadas após o deploy e só então liberar o cron. A trilha de construção e os percentuais do cronograma mantêm sua autoridade própria.

## 1. HISTÓRICO do levantamento P0 anterior à reconciliação

| Item | Valor | Evidência |
|---|---|---|
| `production` (roda em app.nfcore.com.br; o host puxa a branch, `deploy/contabo/deploy.sh`) | `886dc293` (28/11/2026) | `git log origin/production` |
| `main` certificada | `d65f2f66` (03/12/2026), CI push 47198892353 SUCCESS | PR #648 |
| Base comum | `a5989e52` (19/11/2026, #565) | `git merge-base` |
| Distância | `main` 1.505 commits à frente; 886 arquivos, ~194 mil linhas | `compare production...main` |
| Commits só na `production` | `7fa47d04` (#634 backport A1 do IRON, DPS v22 + A1 v23), `224561db` (#635 CORS do upload delegado do IRON) e os dois merges | `git log origin/main..origin/production` |
| Correção #635 na `main` | **AUSENTE.** PR #636 (traz a #635 para a `main`, 2 arquivos: `runtime/security.py`, `tests/runtime/test_iron_a1_upload_cors_scope.py`) está aberta; a CI de 28/11 falhou só no build da calculadora RFB (falha de infraestrutura resolvida depois pela #644) | PR #636 |

Sintomas no portal de produção (print do Fábio, 03/12): menu lateral rola com a página, cores antigas, "Autoridade de capacidades configurada: Não". Causa: as correções (#578 menu fixo, #580 pacote de UX, #648 capacidades etc.) estão na `main` e nunca foram promovidas. Não houve perda de código.

## 2. Banco de dados: o que muda

Migrações conhecidas pelo guard (`scripts/ci/migration_guard.py`):

- Até v23: base (1–19), Bling opcional (20–21), DPS v22, delegação A1 v23. O backport #634 levou v22/v23 ao código de produção; **se essas migrações já foram aplicadas no banco de produção precisa ser conferido no host** (`--assert-current-production`, somente leitura).
- **v24** MFA humano (`persistence/human_mfa_schema.py`): opcional, só com `NFCORE_HUMAN_MFA=enabled`.
- **v25** Central de Economia Fiscal (`persistence/economy_schema.py`): opcional, só com `NFCORE_ECONOMY_ENABLED=true`. "No DDL is executed on application startup in staging or production."
- **v26** autoridade de recuperação T19 (`persistence/recovery_authority_schema.py`): acompanha a economia.
- O guard só aplica com `NFCORE_SCHEMA_MIGRATION_APPROVED=true` e, em produção, `NFCORE_PRODUCTION_APPROVAL=PRODUCTION_APPROVED`, fora do startup, depois de backup.

**Consequência:** com MFA e economia desligados, a release alvo continua no schema **v23**. É possível promover o código **sem DDL**, se o banco de produção já estiver em v23.

## 3. Estratégia recomendada: duas etapas

- **Etapa A — promoção de código, sem DDL** (resolve as correções paradas): levar a `main` certificada para a `production` com MFA e economia DESLIGADOS. Pré-condição: banco de produção em v23 comprovado. Rollback é por código (o schema não muda).
- **Etapa B — ativar MFA/economia (v24–v26)**: janela própria, com backup e restore provados, guard `--apply`, depois de a Etapa A estabilizar. Fora do escopo deste P0, exceto inventário.

## 4. Pré-requisitos antes de qualquer janela

1. **Levar a #635 para a `main`**: atualizar a PR #636 com a `main` atual, CI verde no SHA, merge aprovado (N2). Sem isso a promoção remove a correção de CORS do upload A1 do IRON. O SHA alvo da promoção deve conter a #636.
2. **Confirmar o schema do banco de produção** (host, somente leitura): `migration_guard.py --assert-current-production` com o código candidato, ou consulta ao ledger de migrações. Resultado esperado para a Etapa A: v23 (com ou sem Bling 20–21). Se for v21, a Etapa A passa a exigir o procedimento de `docs/operations/NFCORE_CONTABO_V21_V23_CUTOVER.md` (DDL v22/v23).
3. **Inventário do host** (somente leitura): `docker ps -a` (existe `nfcore-worker`? em execução?), `.deploy-state`/SHA implantado, compose efetivo e overrides em uso (`compose.a1-vault.opt-in.yml`, `compose.nfse-trust.api.yml`, `compose.nfse-policy.api.yml`, `compose.cajamar-geisweb.api.yml` etc.), variáveis presentes (somente nomes, sem valores), cron do deploy, montagem do cofre `/var/lib/nfcore/vault`.
4. **Diferença de configuração**: o `compose.prod.yml` da `main` passa a montar o cofre A1 em bind (`/var/lib/nfcore/vault`, `create_host_path: false`); conferir que o diretório existe no host e que o compose efetivo não diverge. O `deploy.sh` da `main` é mais restritivo (freeze, flock, SHA de 40 caracteres, checkout limpo, Worker existente exige `--coordinated` com `NFCORE_COORDINATED_DEPLOY_APPROVED_SHA`). Atenção: o host executa o `deploy.sh` da versão já implantada; a nova versão só vale depois do pull.
5. **Mecânica do avanço da branch**: `deploy.sh` só aceita avanço (recusa histórico reescrito). Logo a `production` deve avançar por **merge** cujo resultado tenha árvore idêntica à do SHA certificado da `main` (com a #636 incluída). Conferir com `git diff <sha-main> <merge-production>` vazio. Se houver conflito com os commits do backport, a resolução é a versão da `main`, já que ela contém a mesma funcionalidade (a delegação A1 original e, após a #636, a correção de CORS). CI completa no SHA do merge antes de qualquer pull pelo host.

## 5. P1 — Ensaio (ambiente isolado `/opt/fm/nfcore-ensaio`)

1. Backup do ensaio (`pg_dump`) e cópias `.bak` do compose/env.
2. Atualizar o ensaio para o SHA alvo (com a #636); build; subir; `/health/ready`; logs sem erro; MFA e economia desligados.
3. Confirmar que a aplicação sobe no schema do ensaio equivalente ao de produção (v23), sem pedir v24–v26.
4. Checklist de telas (seção 7) e fluxos: login, unidades, perfil fiscal, certificados, emissões, capacidades ("not_declared" sem regra), upload A1 delegado do IRON (CORS).
5. Medir tempo de build/subida para estimar a janela.
6. Registrar resultado; nada em produção.

## 6. P2 — Janela da Etapa A (N3, aprovação do Fábio com SHA)

1. Aviso e horário combinados. `touch /opt/fm/nfcore/.deploy-freeze` (o cron passa a registrar FROZEN).
2. Backup do banco de produção, checksum e restore isolado provado; backup do cofre A1 (`nfcore-a1-backup`), sem copiar segredos para fora do host.
3. Confirmar schema (pré-requisito 2) e ausência de operações em andamento.
4. Avançar a `production` pelo merge certificado (seção 4.5); CI verde no SHA do merge.
5. Executar o deploy (modo `--coordinated` se houver Worker, com o SHA aprovado), remover o freeze só depois.
6. Verificar: `/health/ready`, logs, checklist de telas, upload A1 delegado do IRON, login de usuários existentes.
7. **Rollback** (Etapa A, sem DDL): novo commit de avanço na `production` com a árvore anterior (`886dc293`) e deploy coordenado; o schema não mudou, então o código anterior continua compatível. Nunca restaurar banco nesta etapa.
8. Registrar SHA promovido, horários e resultados na #447.

## 7. Checklist de telas (produção, após a Etapa A)

- Menu lateral fixo ao rolar (#578).
- Identidade visual atual (cores/tema).
- "Unidades autorizadas" sem JSON cru; tipos de credencial em português; data/hora local (#580).
- Formulários de NFS-e apenas do município da unidade (#580).
- "Autoridade de capacidades configurada: Sim"; células sem regra como "não declarada" (#648).
- Upload do certificado A1 delegado do IRON funcionando (CORS, #635/#636).
- Faixa "Aguardando aprovação humana" continua (produção fiscal segue bloqueada).

## 8. Riscos e o que NÃO está provado

- Schema real do banco de produção (v21 ou v23) não verificado: só no host.
- Existência/estado do Worker e overrides efetivos do compose: só no host.
- Conflitos do merge `main` → `production`: só na execução.
- Diferença entre o backport #634 e a implementação da `main`: deve ser revista no merge.
- A promoção não habilita emissão fiscal real, não declara capacidades e não substitui o Gate B (teste real em homologação).
- Etapa B (v24–v26) não está coberta.

## 9. Próximos passos e responsáveis

| Passo | Quem | Aprovação |
|---|---|---|
| Revisar este P0 | agente executor/revisor independente | — |
| Atualizar e certificar a #636 | agente executor | N2 do Fábio |
| Inventário do host e schema (somente leitura) | Claude com Desktop Commander | — |
| P1 ensaio | Claude com Desktop Commander | Fábio confere telas |
| P2 janela Etapa A | Claude/executor com o Fábio | **N3 do Fábio, com SHA** |
