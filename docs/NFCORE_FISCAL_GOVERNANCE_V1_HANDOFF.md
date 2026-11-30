# Handoff técnico — NFCore Fiscal Governance v1 (candidata PR #640)

Ordem do Diretor: [execução](https://github.com/faabio3131/nf-core-v001/pull/640#issuecomment-7284045704) e [arquitetura universal](https://github.com/faabio3131/nf-core-v001/pull/640#issuecomment-7284959873). Candidata em construção; não certificar sem CI integral do SHA e revisão técnica. Nenhum merge, deploy, transmissão, grant real ou alteração do consumidor.

## Contrato versionado

- Identificador `nfcore.sales-governance/v1`. [JSON Schema](../contracts/v1/extensions/sales-governance.schema.json) e [OpenAPI 3.1](../contracts/v1/extensions/sales-governance.openapi.json), aditivos à Bridge 1.1.0. Não alterar o contrato histórico sales-preparation/v1.
- Registro fiscal host-neutro: perfil canônico, destinatário, vínculo de produto, perfil de serviço, revisão de operação. Portal fiscal nativo em Configuração > Cadastros fiscais, visível somente com unidade habilitada e papel permitido; formulário administrativo de consulta e comandos estruturados, não CRM. Native fm-nfcore por conta/unidade autenticada, sem integração comercial obrigatória. Outros hosts precisam de binding explícito; não foram concedidas capacidades novas.
- Runtime da extensão inicial: staging, escopo fiscal homologation, módulo de unidade `fiscal-governance` habilitado e `NFCORE_SALES_GOVERNANCE_ENABLED=true`, chave AES-256/HMAC de 32 bytes em arquivo privado `NFCORE_SALES_GOVERNANCE_KEY_FILE`. A opção nativa `NFCORE_FISCAL_REGISTRY_ENABLED=true` independe do consumidor. Chave indisponível, módulo desabilitado, binding ausente e política inválida falham fechados. Sem nova migration; reutiliza as tabelas transacionais de configuração em SQLite/PostgreSQL. Preservar a chave para histórico; rotação operacional ainda exige projeto/validação próprios.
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

Executar na raiz do repositório, ambiente de teste isolado, não em staging ou produção:
```bash
python -m pip install -e '.[dev]'
PYTHONPATH=src:tests:tests/runtime python -m pytest tests/runtime/test_governed_fiscal_registry.py tests/runtime/test_governed_sales_http.py tests/runtime/test_sales_source_preparation.py -q
PYTHONPATH=src python tests/runtime/run_governed_fixture.py --output /tmp/nfcore-governed-fixture.json --port 8765
```
O runner cria base SQLite descartável, perfil e política sintéticos do runtime, A1 sintético de teste com assinatura/XSD reais, binding, módulo, credencial aleatória de workload, sessões de identidades humanas sintéticas e aprovações através das APIs administrativas. O arquivo privado contém headers, URL loopback, refs e payload aprovado produzidos pela própria autoridade (não pins inventados); o consumidor lê esse arquivo local para o E2E real. Não versionar nem transportar o arquivo. O runner não monta handlers ISSUE/RECONCILE nem gateways de transmissão; não usa dados reais. Em outra sessão local, executar o consumidor contra 127.0.0.1; verificar recibo, replay e negação de fingerprint/pin alterado. O teste parametriza SQLite/PostgreSQL (CI fornece NFCORE_TEST_POSTGRES_DSN isolado). E2E cruzado efetivo ainda pertence à etapa coordenada, não se confunde com estes testes.

## Evidências e pendências

CI #3798 certificou a fundação histórica, não a extensão completa. Candidatas intermediárias #3799/#3801 e #3802 tiveram problemas de lint; validar o HEAD publicado novamente. Registrar os SHA e runs após conclusão, sem reutilizar evidência antiga. Handoff é candidato até CI e revisão técnica. Governança independente Claude Code somente ao final da V1.0. Externos exclusivamente para go-live: dados/credenciais reais, habilitação contratual do módulo e contador real, homologação e autorização fiscal de produção. Não bloquear construção interna por esses itens.
