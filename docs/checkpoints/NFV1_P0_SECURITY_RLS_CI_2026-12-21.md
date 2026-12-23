# NFV1 P0 — segurança multi-tenant, supply chain, CI e proxy (21/12/2026)

Branch `fix/p0-security-rls-ci` a partir de `main@61f954b86c`. PR atômica, sem merge,
deploy, migração produtiva ou monitoramento automático. Nenhum ID do Master v4.2 é
promovido por esta entrega.

## 1. RLS multi-tenant — migração v27 `p0_tenant_rls_force`

- Módulo: `src/kordena_fiscal/persistence/tenant_rls_schema.py`, registrado em
  `fm_schema_migrations` como versão **27**, nome **`p0_tenant_rls_force`**, contígua
  após a v26 (`migration_guard.py --check-policy` = 1..27).
- Cada tabela coberta recebe `ENABLE ROW LEVEL SECURITY`, `FORCE ROW LEVEL SECURITY`
  e uma política `tenant_isolation FOR ALL ... USING (...) WITH CHECK (...)`.
- Tenant vem só de `app.tenant_id` local à transação (`SET LOCAL` /
  `set_config(..., true)`); com o valor ausente ou vazio (`NULLIF`) o predicado é
  NULL e leitura e escrita são negadas.
- Cobertura: 29 tabelas com coluna de tenant direta (inclui `fm_fiscal_bindings`
  por `fiscal_account_id` e `fm_nfse_dps_counters` por `owner_tenant_id`), 5 filhas
  ligadas ao pai
  (`fm_commercial_claims`, `fm_commercial_contracts`, `fm_fiscal_outbox_ordering`,
  `fm_password_resets`, `fm_web_sessions`), `fm_secret_bindings` pelo `tenant_id`
  do JSON de metadados, e os módulos opcionais Bling (3) e MFA (6), cobertos quando
  instalados antes ou depois da v27.
  Total: 44 tabelas.
- Economy (v25) e folha (`payroll.py`) já tinham FORCE RLS e não foram tocados.
- **Atualização:** resolvido pela migração aditiva v28 (`fm_a1_delegations`, com FORCE
  RLS); ver `NFV1_P0_TENANT_RLS_RUNTIME_2026-12-21.md`.
- **Não coberta, decisão pendente:** `fm_iron_a1_delegations` (v23, coluna
  `fiscal_tenant_id`). Citar essa tabela em `src/` aumenta a contagem de nome de
  SaaS no motor e o teste `tests/hardening/test_uir_001_host_neutral_engine.py`
  (ADR-UIR-001, "o teste é a autoridade") reprova. Não alterei a baseline do teste.
  Opções: autorizar a exceção na baseline, ou renomear a tabela para um nome
  neutro numa migração própria e então cobri-la.
- Sem chave de tenant (fora do escopo, registradas em `NON_TENANT_TABLES`):
  `fm_schema_migrations`, catálogo/release comerciais, `fm_commercial_event_receipts`,
  `fm_commercial_acquisitions` (funil pré-tenant), `fm_command_*`,
  `fm_commercial_workload_credentials` (nível host), `fm_public_trial_rate_windows`
  e `fm_idempotency_attempts` (escopo só embutido na chave; exige mudança de schema).

### Ativação (opt-in, como economy)

`FORCE` também vale para o dono das tabelas. Como o runtime atual usa um único DSN
dono das tabelas e consultas sem tenant (login por e-mail, worker do outbox,
webhooks, administração de plataforma), aplicar a v27 por padrão quebraria a
aplicação; a CI não perceberia porque o papel `nfcore` da CI é superusuário e
ignora RLS. Por isso:

- a v27 só é aplicada com `initialize(enable_tenant_rls=True)` /
  `NFCORE_TENANT_RLS_ENABLED=true` no `migration_guard --apply` (que já exige
  `NFCORE_SCHEMA_MIGRATION_APPROVED=true`);
- `require_current_schema` trata v27 sem a flag como drift e a flag sem v27 como
  pendência, e confere no catálogo FORCE + política única por tabela;
- o acesso por tenant é `PostgresFiscalDatabase.tenant_scope(tenant_id)`: troca para
  o papel restrito `NFCORE_TENANT_RLS_RUNTIME_ROLE` (sem SUPERUSER/BYPASSRLS, não
  dono) com `SET LOCAL ROLE` e fixa `app.tenant_id` só na transação.

**Pendência interna (não encerrada):** ligar os repositórios e rotas do runtime ao
`tenant_scope` e separar os caminhos de sistema (worker, login, webhooks) com
papel próprio. Até isso, a v27 não deve ser ativada em staging/produção.

## 2. Lockfiles e Dockerfiles determinísticos

- `uv.lock` (87 pacotes) + exportações com hash `requirements/runtime.lock.txt`
  (imagens API/worker) e `requirements/ci.lock.txt` (CI). A CI confere
  `uv lock --check` e que as exportações batem com o lock.
- `package-lock.json` na raiz (o `package.json` do portal fica na raiz; não há
  `portal/package.json`). Imagem do portal e CI usam `npm ci`.
- `apt-get upgrade -y` removido de `Dockerfile.api` e `Dockerfile.worker`;
  `Dockerfile.portal` não tinha. Imagens base fixadas por digest; `pip install
  --upgrade pip` removido; dependências instaladas com `--require-hashes`.

## 3. Trivy HIGH,CRITICAL

`aquasec/trivy:0.74.0 image --exit-code 1 --ignore-unfixed --severity HIGH,CRITICAL`.
CVEs HIGH corrigíveis encontradas com o scanner local e tratadas sem exceção:

| CVE | Pacote | Imagens | Correção |
|---|---|---|---|
| CVE-2026-23949 | jaraco.context 5.3.0 (vendorizado no setuptools 79.0.1 da base) | api, worker, portal | setuptools 84.2.1 com hash (`requirements/image-tooling.lock.txt`) |
| CVE-2026-24049 | wheel 0.45.1 (vendorizado no setuptools 79.0.1) | api, worker, portal | idem |
| CVE-2026-124747 | busybox, busybox-binsh, ssl_client 1.38.0-r9 | portal | `apk add --upgrade` mínimo 1.38.0-r12 |
| CVE-2026-119586 | sqlite-libs 3.54.1-r0 | portal | `apk add --upgrade` mínimo 3.54.1-r1 |

API e worker passaram no Trivy local depois da correção. A etapa `apk` do portal
não pôde ser executada no ambiente local (repositório Alpine bloqueado na rede
local); a prova fica com a CI desta PR.

## 4. Proxy do portal (`scripts/serve_portal.py`)

- `/internal/staging/commercial-trial-binding` só é encaminhada com
  `NFCORE_ENVIRONMENT=staging` **e** `NFCORE_PORTAL_STAGING_TRIAL_BINDING=enabled`;
  qualquer outro caso responde 404 sem tocar o upstream. O staging que usa o botão
  de binding do trial precisa dessas duas variáveis no serviço do portal.
- Novos headers: `Strict-Transport-Security: max-age=31536000; includeSubDomains`
  (sem preload) e `Cross-Origin-Opener-Policy: same-origin`;
  `Cross-Origin-Resource-Policy: same-origin` mantido e agora testado.
