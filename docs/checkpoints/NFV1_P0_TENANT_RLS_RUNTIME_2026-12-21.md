# NFV1 P0 — RLS por tenant ligado no runtime (21/12/2026)

Continuação da PR #717 (migração v27 `p0_tenant_rls_force`). Esta entrega liga o
runtime ao RLS, renomeia a tabela de delegação A1 e prova que a aplicação sobe e
opera com `NFCORE_TENANT_RLS_ENABLED=true`. Ela vem em PR draft, sem merge, deploy,
migração produtiva ou monitoramento automático. Nenhum ID do Master v4.2 é
promovido. O escopo travado da #717 continua valendo: nada em
`national_expansion_*.json`, nos documentos de cobertura municipal (PR #715), em
`persistence/payroll.py`, `tax/` ou `xml/`.

## 1. Toda conexão age por um tenant ou por um propósito nomeado

Módulo `src/kordena_fiscal/tenant_access.py`. Com `NFCORE_TENANT_RLS_ENABLED=true`, o
`PostgresFiscalDatabase` só empresta uma conexão que tenha uma destas duas formas:

- **tenant**: `SET ROLE` para o papel restrito `NFCORE_TENANT_RLS_RUNTIME_ROLE` com
  `app.tenant_id` = tenant do principal autenticado;
- **propósito de sistema**: `SET ROLE` para o papel dedicado
  `NFCORE_TENANT_RLS_SYSTEM_ROLE` com `app.system_purpose` = um nome de um conjunto
  fechado: `auth`, `binding_resolution`, `platform_admin`, `public_commercial`,
  `webhook`, `worker`, `readiness`, `bootstrap`, `control_plane`.

Uma conexão pedida sem nenhum dos dois levanta `TenantAccessError`. Não há fallback
para o dono do schema. O pool reseta papel, tenant e propósito em toda devolução,
então nenhuma conexão leva o tenant anterior para a próxima.

O papel de sistema tem, em cada tabela de tenant, a política `system_access
FOR ALL TO <papel de sistema> USING (true) WITH CHECK (true)`, criada pelo
`initialize`. O catálogo de prontidão (`_require_tenant_rls_catalog`) exige
exatamente `tenant_isolation` (público, `app.tenant_id`) mais `system_access` (só o
papel de sistema) e mais nenhuma política, e recusa papéis com SUPERUSER, BYPASSRLS,
CREATEROLE, CREATEDB ou que sejam donos das tabelas.

### Onde cada caminho se liga

| Caminho | Como age |
|---|---|
| Login por e-mail, sessão, reset de senha, MFA | repositórios usam o propósito `auth`; depois de autenticar, `bind_principal` liga o tenant da conta à requisição |
| Rotas do portal e da API com sessão | o tenant da sessão; administradores da plataforma, `platform_admin` |
| Bridge fiscal (S2S) | resolve o binding como `binding_resolution` e depois age como o tenant fiscal resolvido |
| Worker do outbox | `system_access("worker")` em `worker_main.run` |
| Webhooks (Bling, Cakto, eventos do Command, ERP sync) | `webhook`, pelo mapa de rotas |
| Trial, checkout, claim, aquisição, oferta e preços públicos | `public_commercial`, pelo mapa de rotas |
| Snapshots do FM Command | `control_plane`, pelo mapa de rotas |
| Rotas internas de produção e staging | `platform_admin`, pelo mapa de rotas |
| Health, readiness, profile, métricas | `readiness` |
| Composição do processo na subida | `bootstrap` |
| `migration_guard` e DDL do Cakto | dono do schema por `schema_maintenance()`, nunca em serviço |

O mapa de rotas (`SYSTEM_ROUTES`) aceita só caminho exato ou prefixo delimitado por
`/`. Uma rota nova sem sessão só alcança o banco se for incluída ali.

## 2. Migração aditiva v28 `a1_delegations_host_neutral_name`

- `ALTER TABLE fm_iron_a1_delegations RENAME TO fm_a1_delegations` e o mesmo para o
  índice `..._expires_idx`. Linhas, colunas e índice são preservados; RENAME não é
  destrutivo para o `migration_guard`.
- A v28 é obrigatória onde a v23 existe: todas as fronteiras A1 do runtime e do
  `migration_guard` passam a terminar em 28. Só o planejador/apply governado aceita
  uma origem v23 sem a v28 (`allow_pending_a1_rename`); serviços nunca aceitam.
- FORCE RLS em `fm_a1_delegations` por `fiscal_tenant_id`: a v28 aplica a política
  quando a v27 já existe, e a v27 aplica quando a v28 já existe.
- **Sem exceção na baseline do ADR-UIR-001.** O SQL de runtime usa só o nome novo;
  as constantes ganharam nomes neutros (`A1_DELEGATION_*`). A dívida caiu de 16 para
  1 em `persistence/postgres.py` e de 17 para 14 em `persistence/iron_a1_delegation.py`;
  a baseline foi reduzida (direção permitida). O nome antigo fica só no DDL
  histórico da v23 e na própria v28.
- Ordem de deploy: aplicar a v28 antes da imagem nova. Uma imagem antiga sobre a v28
  não acha a tabela de delegação A1 (sem view de compatibilidade, para não manter o
  nome antigo no banco).

## 3. `fm_idempotency_attempts`: avaliada, sem coluna de tenant nesta PR

- Toda chave é SHA-256 sobre tenant, unidade, ambiente e host
  (`lifecycle/idempotency.build_issuance_key`, `issuance/nfe_nfse.build_nfse_issuance_key`).
  Um tenant não consegue endereçar a tentativa de outro.
- Toda reserva é conferida contra `fm_fiscal_lifecycle`, que tem FORCE RLS por tenant.
- A tentativa é gravada antes da linha de lifecycle, então uma política filha por
  `document_id` recusaria o próprio insert.
- Uma coluna `tenant_id` exige migração própria com backfill a partir de
  `fm_fiscal_lifecycle` e mudança no caminho de emissão. Fica como item separado,
  não necessário para o isolamento atual.

## 4. Provas

- `tests/runtime/test_p0_tenant_rls_runtime_postgres.py` (PostgreSQL real, papéis
  NOSUPERUSER NOBYPASSRLS criados no teste): conexão sem tenant falha fechada; cada
  tenant vê só o próprio dado; reset do pool; app de runtime sobe com v27+v28, login
  de A e de B e `/v1/portal/bootstrap` de cada um sem o outro; portal sem sessão
  fechado; worker enxerga os dois tenants só como `worker`.
- `tests/persistence/test_p0_tenant_rls_postgres.py`: isolamento A×B agora também em
  `fm_a1_delegations`, e upgrade de uma origem v23 com linha viva para v27+v28 numa
  só execução governada.
- Passada completa das suítes PostgreSQL com RLS ligado (`NFCORE_TEST_TENANT_RLS=true`
  em `tests/conftest.py`): fixtures semeiam como `bootstrap`, requisições abrem o
  próprio escopo. Os testes que reconstroem à mão um schema anterior à v27 são
  pulados só nessa passada (marcador `skip_when_rebuilding_pre_rls_schema`) e
  continuam rodando na passada normal.
- CI: novo job `tenant-rls` com papéis restritos, essa passada completa, `--apply`
  governado com RLS num banco novo (idempotente) e containers de API e worker com
  `NFCORE_TENANT_RLS_ENABLED=true`. O ensaio v21→v23 passa a exigir 1..23,28.

## 5. Pendências conhecidas (não declaradas como concluídas)

- Webhooks e fluxos comerciais públicos agem pelo papel de sistema (todos os
  tenants) durante a requisição inteira; estreitar para o tenant depois que ele é
  resolvido é o próximo passo.
- `PostgresHumanAdministrationStore` usa o acesso de quem chama (tenant ou
  `platform_admin`); não ganhou propósito próprio.
- Provisionamento em produção: criar os dois papéis `NOLOGIN NOSUPERUSER
  NOBYPASSRLS`, conceder ao usuário de login do app a participação neles
  (`GRANT <papel> TO <login>`), e rodar o `--apply` com RLS ligado, que exige
  aprovação específica (AGENTS.md). Nada disso foi feito.
- As checagens de catálogo do schema continuam qualificando `public.` (comportamento
  anterior, inalterado).
