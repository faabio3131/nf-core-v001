# NFCore — Promoção `main` → `production` (P0: levantamento e roteiro)

**Status: PROPOSTO. Não autoriza nada.** Documento de preparação (P0). Nenhuma ação em servidor, banco, branch `production` ou workflow é feita por este documento. Promoção é nível **N3** e exige aprovação explícita do proprietário (Fábio), por SHA, em cada etapa marcada.

Autoria: supervisor Claude, 04/12/2026, por leitura do GitHub. Revisão independente: pendente (agente executor ou outro revisor).

## 1. Situação verificada (CURRENT)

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
