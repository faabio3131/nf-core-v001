# Liberação fiscal de produção governada por tenant (Bloco Comercial 1)

Substitui o arquivo manual `NFCORE_NFSE_PRODUCTION_GRANTS_FILE` por registros
governados no banco e cria o mesmo caminho para NF-e e NFC-e.

## Como funciona

- Migration aditiva v29 (`fm_fiscal_production_grants`), opcional como MFA e
  economia: instalada só pelo caminho governado com
  `initialize(enable_fiscal_production_grants=True)` e exigida no boot só com
  `NFCORE_FISCAL_PRODUCTION_GRANTS_DB=enabled`.
- Cada linha é um `ProductionActivationRecord` imutável de uma célula exata
  (tenant, unidade, provedor, tipo de documento, UF, município, operação). O
  último registro da célula vale; revogado bloqueia na hora.
- Liberar uma célula exige: administrador da plataforma, sessão com CSRF, MFA
  recente, referência da decisão humana (`PRODUCTION_APPROVED`) e evidência
  oficial de homologação completa da mesma célula
  (`fm_commercial_homologation_evidence`). Sem isso a célula continua em
  "Aguardando aprovação humana".
- Com a flag ligada, o arquivo de liberações é recusado no boot (duas
  autoridades de produção não convivem). A autoridade lê o banco a cada decisão:
  liberar ou revogar vale na próxima requisição, sem editar arquivo nem reiniciar.
  Falha de leitura fecha a produção.

## Rotas (administrador da plataforma)

- `GET /v1/admin/fiscal-production/grants?tenant_id=`
- `POST /v1/admin/fiscal-production/grants/approve` — `{"cell": {...}, "approval_reference": "..."}`
- `POST /v1/admin/fiscal-production/grants/revoke` — `{"cell": {...}}`

`cell`: `tenant_id`, `unit_id`, `provider_id`, `document_kind` (`nfse`, `nfe`,
`nfce`), `uf`, `municipality_ibge_code` (obrigatório para NFS-e, `null` para
NF-e/NFC-e) e `operation` (`authorize`, `cancel`, ...).

## Migração do arquivo atual

1. Aplicar a v29 pelo caminho governado de migration (janela com backup).
2. Registrar a evidência oficial de cada célula hoje liberada no arquivo.
3. Aprovar cada célula pela rota, com a mesma referência humana.
4. Remover `NFCORE_NFSE_PRODUCTION_GRANTS_FILE` e ligar
   `NFCORE_FISCAL_PRODUCTION_GRANTS_DB=enabled` no mesmo deploy.

Os transportes de produção de NF-e/NFC-e passam a ter de onde ler a liberação;
a emissão real de NF-e/NFC-e em produção continua dependendo dos seus
adaptadores e da homologação externa.

## Acesso no PostgreSQL (correção do P1 do Codex na #761)

`fm_fiscal_production_grants` é só da role de sistema. A role de tenant não tem
nenhum privilégio na tabela: `_grant_tenant_rls_access()` revoga tudo dela, e a
migração v29 revoga, logo depois de criar a tabela, o que os default privileges
tinham dado a qualquer role que não seja a dona nem a role de sistema. Assim uma
conexão de tenant não consegue gravar uma liberação ACTIVE nem apagar uma revogação.
