# NFCore — deploy automático no Contabo

> **CURRENT operacional — promoção Contabo de 04/12/2026.** O host usa db e o perfil worker-authorized. A execução coordenada precisa dos dois overlays de Worker e de um baseline compatível com v23. O executor antigo foi preservado e o freeze comprovado. [Matriz de evidências e SHAs](../../docs/operations/NFCORE_PROMOTION_MAIN_TO_PRODUCTION_P0_2026-12-04.md) · [estado vivo da promoção](https://github.com/faabio3131/nf-core-v001/pull/651).

Configuração versionada do deploy de produção do NFCore (servidor Contabo `vmi3692211`, pasta `/opt/fm/nfcore`).
Modelo **pull**: o servidor puxa a branch `production` a cada 5 minutos. **O merge/push em `production` é a
autorização do deploy** (decisão do Diretor, 26/10/2026). Nenhum agente entra no servidor para publicar.

> Estes arquivos são a **versão de referência** do repositório. O servidor roda a cópia instalada em
> `/opt/fm/nfcore`. Antes de instalar, compare (`diff /opt/fm/nfcore/deploy.sh deploy/contabo/deploy.sh`).
> Instalar no servidor exige ordem explícita do Diretor.

## Arquivos
| Arquivo | Função |
|---|---|
| `deploy.sh` | Detecta commit novo em `production`, faz backup, build, exige schema atual sem DDL, sobe e confere a saúde; falhou, volta somente código |
| `deploy-lib.sh` | Verificação (sha256) e restauração de dump do banco |
| `backup.sh` | `pg_dump` custom + sha256, retenção de 7 dias (`OK <arquivo> itens <N>`) |
| `compose.prod.yml` | Composição de produção (`nfcore-db`, `nfcore-api`, `nfcore-portal`; redes `internal` e `proxy-net`); worker fora até a composição GSM ser aprovada |
| `.env.example` | Nomes das variáveis do `/opt/fm/nfcore/.env` (sem valores; o `.env` real nunca é versionado) |
| `install.sh` | Copia os scripts para `/opt/fm/nfcore` (com cópia `.pre-install-*`); com `--cron` liga o cron do deploy (*/5, flock) e o backup diário 03:45 |
| `test-deploy.sh` | Testa o `deploy.sh` com `docker` simulado (code-only, schema pendente, rollback, integridade); roda no CI |

## Fluxo do deploy
1. Compara `origin/production` com o SHA em `.deployed`; sem mudança, não faz nada.
2. Recusa histórico reescrito (só aceita avanço).
3. Backup do banco verificado por sha256; sem backup verificado, **aborta**.
4. Guarda as imagens atuais como `:prev` e faz o build da versão nova.
5. `migration_guard --check-policy` e `--assert-current-production` **somente leitura**: exigem versões fiscais e Cakto atuais. Se houver schema pendente, divergente ou inacessível, **bloqueia**.
6. **Nunca executa `--apply`**, DDL ou restauração do banco no fluxo automático. Migration precisa de autorização específica, backup/rollback governados e execução separada.
7. Sobe API e Portal; exige `/health/ready` (API) e Portal respondendo por até 2 min.
8. Falha depois do gate de schema: rollback **somente de imagens/commit**. Não restaura o banco produtivo. O commit que falhou vai para `.failed-sha`.

**Atenção:** o cron não pode declarar release parcial quando existir Worker produtivo. Nesse caso bloqueia antes de build/backup e exige execução coordenada explicitamente aprovada no SHA de production, com todos os Workers já autorizados e saudáveis presentes no Compose efetivo. Nenhum Worker ausente/parado será ativado. O Worker Bling mantém seu fluxo opt-in separado; se estiver ativo, este runner bloqueia para coordenação explícita por sua autoridade existente, sem recriá-lo. O código-only valida compatibilidade do schema para o código anterior e novo, IDs das imagens, label OCI do SHA, readiness e recuperação de todas as imagens por digest. Falha de recuperação permanece NO_GO, sem alegar restauração. A transição v21→v23 segue o runbook separado; este script NÃO aplica DDL nem restaura banco.

Para manutenção code-only futura, após aprovação e verificação do Compose efetivo (incluindo perfis/overlays já ativos), executar com o lock canônico: `NFCORE_COORDINATED_DEPLOY_APPROVED_SHA=<SHA autorizado> flock -n /tmp/nfcore-deploy.lock /opt/fm/nfcore/deploy.sh --coordinated`. Não usar para o cutover v21→v23; não habilitar Bling por conveniência.

## Trial público opt-in (`/v1/public/trial-plans`)

Desligado por padrão. Para habilitar, defina `NFCORE_PUBLIC_TRIAL_ALLOWED_ORIGINS` no `.env` (modelo em `.env.example`) com as origens separadas por vírgula; cada uma precisa também constar em `NFCORE_ALLOWED_ORIGINS`, e o e-mail de ativação precisa estar configurado — o runtime recusa subir (`RuntimeConfigurationError`) se qualquer pré-requisito faltar em ambiente de produção. Isso é decisão do Diretor, não automática por estar documentada aqui.

## Checklist de homologação (`tpAmb=2`) antes de produção (`tpAmb=1`)

Antes de qualquer decisão de ativar `tpAmb=1` (produção fiscal real), rodar a partir do servidor ou de um host com a mesma saída de rede:

```
PYTHONPATH=src python3 scripts/healthcheck_homologation.py --require-all-pinned-reachable
```

Confere conectividade TLS (sem assinar ou submeter nada) com os webservices de homologação já integrados e pinados no código: SEFAZ NF-e SP e SEFIN Nacional (NFS-e). **Nota Paulistana aparece como `NOT_PINNED`** — ainda não existe cliente de transporte real integrado para ela (`gateway/nfse_paulistana_envelope.py` só monta o envelope XML); o script nunca inventa ou tenta adivinhar esse endpoint. Um resultado verde aqui é pré-condição de rede, não prova de homologação fiscal, autorização de provedor ou prontidão operacional — não substitui a certificação por tenant.

## Como publicar (agentes)
1. PR para `main`, CI verde.
2. **Somente com ordem do Diretor no chat:** promover `main` → `production` (PR ou push, conforme a regra da branch).
3. Em até 5 min o servidor implanta. Conferir `tail -n 30 /opt/fm/nfcore/deploy.log` (esperado `DEPLOY OK <sha>`).

## Comandos no servidor (`fmadmin`)
- `/opt/fm/nfcore/deploy.sh status` — SHA implantado · `--check` — o que mudaria, sem fazer.
- Deploy imediato: `flock -n /tmp/nfcore-deploy.lock /opt/fm/nfcore/deploy.sh`
- Pausar: comentar a linha do deploy no `crontab -e` (prefixo `#PAUSADO`).
- Instalar/atualizar scripts: `bash /opt/fm/nfcore/src/deploy/contabo/install.sh [--cron]`

## Fora do deploy automático
Segredos e `.env`, bootstrap do primeiro administrador (uma única vez, nunca reexecutar), Worker/GSM, hosts e certificados do Nginx Proxy Manager, DNS.

## Worker canônico — composição opt-in (NFC-EXEC-17)

`compose.worker.opt-in.yml` é uma **candidata desativada**: não é incluída em `deploy.sh`, `compose.prod.yml`, `install.sh` ou cron. Nenhum fluxo automático habilita Worker. Teste estático e seguro: `bash deploy/contabo/test-worker-opt-in.sh` (não inicia containers).

O serviço reutiliza `Dockerfile.worker` e `kordena_fiscal.runtime.worker_main`. Só usa rede `internal` (sem porta pública), processo UID 10001, filesystem read-only, `/tmp` temporário, capabilities removidas e healthcheck canônico. A identity GSM exige bind mount **read-only** de arquivo preexistente (não cria caminho host), UID 10001 e permissão 0600; `production_gsm.py` valida projeto, identidade, vigência, tenant/unidade e bindings duráveis. Configuração do Worker fica em `/opt/fm/nfcore/.env.worker` (modelo de nomes em `worker-env.example`), nunca no repositório. O operador define `NFCORE_WORKER_IDENTITY_HOST_PATH` no ambiente Compose somente após configurar a identidade.

**Não executar o Worker até:** autorização humana específica, acesso operacional ao servidor, auditoria do `production`/DB/segredos GSM, observabilidade, E2E de escopo/outbox/retry, recovery e Go/No-Go. Em especial, `NFCORE_WORKER_GSM_MODE` e material de assinatura não podem ser simulados em produção. O overlay por si só não constitui integração produtiva nem homologação.


### Identidades fiscais S2S do Bridge

Monte no serviço da API, em modo somente leitura, um arquivo de credenciais
gerenciado fora do Git e aponte `NFCORE_BRIDGE_CREDENTIALS_FILE` para o caminho
interno do container. Restrinja o acesso ao arquivo à operação autorizada e ao
processo da API. O arquivo deve conter um array JSON de registros com
`credential_id`, `caller_id`, `host_namespace`, `capabilities`, `scope_grants`
(lista de objetos com `tenant_id` e `unit_id`), `environments`
(`homologation` ou `production`), `secret_sha256`, `valid_from` e `expires_at`
(ISO 8601 com fuso) e `revoked` (booleano). Gere o Bearer com alta entropia e
entregue-o ao integrador por canal seguro. O arquivo contém apenas seu verificador
SHA-256. Cada grant deve corresponder ao binding fiscal já autorizado no NFCore.

A API lê o arquivo no arranque. Rotação e revogação exigem atualização atômica
do arquivo e reinício de todos os workers. Verifique
`bridge_workload_identity_configured` em `/runtime/profile` e valide uma consulta
autenticada de capacidades. Arquivo configurado inválido bloqueia o arranque.
Sem o caminho configurado, a API inicia com o Bridge sem credenciais.


## Cofre A1 — persistência N3 (somente com evidência de host)

**Auditoria de host 13/11/2026 (Contabo vmi3692211):** a API corrente já usa
bind RW `/var/lib/nfcore/vault` → `/var/lib/nfcore/vault`.
O auditor root-owned retornou `A1_VAULT_INFRA_GATE=PRECHECK_LOCAL_PARCIAL`:
diretório, formato da chave e permissões OK; **zero ciphertexts presentes**;
backup externo, custódia da chave e restore isolado **NÃO VERIFICADOS**.
O `compose.prod.yml` do Git foi reconciliado nesta PR e agora também
preserva explicitamente o **mesmo bind RW** no destino `/var/lib/nfcore/vault`,
com `create_host_path: false`. O `install.sh` **não** instala Compose;
o arquivo efetivo do host continua sendo a autoridade operacional e não
pode ser substituído sem diff, backup e preflight. O overlay candidato
é opcional e **não deve ser ativado no host já configurado**.
Não provisionar
`/var/lib/nfcore/a1-vault`, nem aplicar um segundo mount ao destino.
Antes de qualquer deploy, confirmar que o Compose **efetivo no host** preserva
o bind, independentemente da ausência desse mount na versão Git de
`compose.prod.yml`. Não executar `docker compose up` para validar a hipótese.

A PR #462 prepara `compose.a1-vault.opt-in.yml` e `a1-vault-ops.py` para
reutilizar o **mesmo** EncryptedA1Vault da API, com arquivos cifrados fora da
camada efêmera. Nenhum overlay é aplicado por `deploy.sh` ou `install.sh`.
Até o host ser auditado, **não habilite o overlay nem substitua containers**:
um mount novo pode ocultar certificados já armazenados na camada antiga.

Após o preflight read-only `audit-a1-vault-readonly.py` e a migração auditada
de eventuais ciphertexts existentes, provisionar diretório do host com
UID/GID 10001 e permissões 0700 (arquivos 0600), fora do checkout Git.
O operador define `NFCORE_A1_VAULT_HOST_DIR` em configuração privada e
ativa o overlay na composição **canônica**, não em uma segunda API.

Para backup externo cifrado, configurar repositório restic remoto
(`RESTIC_REPOSITORY`) e arquivo de senha próprio (`RESTIC_PASSWORD_FILE`,
0600, diferente da chave do Vault). Sob identidade host autorizada:

```sh
python3 deploy/contabo/a1-vault-ops.py backup
python3 deploy/contabo/a1-vault-ops.py restore-test
```

A rotina de restore usa somente diretório temporário isolado, confere SHA-256
dos arquivos cifrados e **nunca escreve no cofre ativo**. A chave mestra
`NFCORE_A1_VAULT_KEY_BASE64` exige custódia recuperável **separada do
repositório restic e fora da VPS**. Backup de ciphertext sem essa chave não
significa A1 recuperável. Exigir teste de recuperação de A1 com material
sintético/autorizado, sem expor PKCS#12 ou segredo.

Exemplos `nfcore-a1-backup.service.example` e
`nfcore-a1-backup.timer.example` preparam agendamento diário com
`EnvironmentFile=/etc/nfcore/a1-backup.env` privado. São opt-in:
não foram instalados, habilitados nem testados no servidor; configurar
alertas, retenção e prova de destino efetivamente offsite antes de GO.

Checklist completo e N3 aprovado:
`docs/checkpoints/NFCORE_A1_N3_OPERATIONAL_READINESS_2026-11-13.md`.


## Confiança SEFIN Nacional — XML autorizado e eventos

`compose.nfse-trust.api.yml` completa a configuração da mesma API para o
validador de recibos e eventos nacionais. É opt-in e compatível com o overlay
`compose.nfse-policy.api.yml`. Não habilita emissão, não altera o ambiente
fiscal da unidade e não substitui o A1 Vault.

Antes da ativação, obter os arquivos **públicos oficiais** da cadeia ICP e
as CRLs assinadas e vigentes, e validar independentemente a procedência
dos certificados folha usados pela SEFIN para NFSe e para eventos.
Registrar origem, data de coleta, fingerprints e aprovação. Não obter pins
a partir de um retorno fiscal não confiável e não usar o A1 do contribuinte
como certificado assinante do órgão. Os dados oficiais não estão embutidos
neste overlay.

No host existente e após aprovação, definir os seguintes nomes no ambiente
privado de composição:

- `NFCORE_NFSE_TRUST_HOST_DIR`: diretório preexistente fora do Git contendo
  `ca-bundle.pem`, `crl-bundle.pem`, `invoice-signers.pem` e
  `event-signers.pem` legíveis pela API UID 10001, sem symlinks.
  O mount é somente leitura, sem criação automática; manter escrita restrita
  ao operador autorizado. Não colocar chaves privadas neste diretório.
- `NFCORE_NFSE_RECEIPT_ROOT_SHA256`: hash SHA-256 DER da raiz ICP aprovada.
- `NFCORE_NFSE_RECEIPT_SIGNER_SHA256`: fingerprints DER das folhas de NFSe,
  1 a 8 hashes hex, separados por vírgula.
- `NFCORE_NFSE_EVENT_SIGNER_SHA256`: lista própria de fingerprints dos
  assinantes de eventos oficiais, com a mesma sintaxe.

Reconciliar o overlay com o Compose efetivo, preservando integralmente
o bind do A1 Vault, policies por tenant, configurações sale/Bling e outros
mounts. Não substituir o override efetivo pelo arquivo novo.

Preflight **somente leitura**, executado no container candidato que contém
os três validadores, sem rede fiscal e sem consultar certificados de clientes:

```sh
docker compose exec -T nfcore-api python -c '
from kordena_fiscal.gateway.nfse_national_receipt import require_national_receipt_signer_pins
from kordena_fiscal.gateway.nfse_nacional_event_homologation import require_national_event_signer_pins
from kordena_fiscal.gateway.nfse_receipt_pki import (
    INVOICE_SIGNER_BUNDLE, EVENT_SIGNER_BUNDLE, require_national_signer_pki_ready,
)
require_national_signer_pki_ready(
    require_national_receipt_signer_pins(), bundle_env=INVOICE_SIGNER_BUNDLE,
)
require_national_signer_pki_ready(
    require_national_event_signer_pins(), bundle_env=EVENT_SIGNER_BUNDLE,
)
print("SEFIN_TRUST_CONFIG_PASS_ONLY")
'
```

O comando verifica também todos os certificados folha previamente obtidos
e aprovados, exigindo conjunto exato de hashes, validade e não revogação.
Não prova por si só a procedência oficial, finalidade do signatário nem
autorização fiscal. Obter os certificados de forma independente é obrigatório.
Qualquer erro mantém envio e confirmação de evento nacional bloqueados.
Planejar atualização governada de CRLs antes do vencimento e rotação de
pins, com verificação de rollback; não desativar validação em falha.
A emissão continua dependente de política revisada, vínculo do provedor,
A1 autorizado, schema e consulta/cancelamento oficiais.

Teste reproduzível sem ativar containers: `bash deploy/contabo/test-nfse-trust-opt-in.sh`.

## Trilha de auditoria do A1 (E5)

A aplicação grava `a1-audit.jsonl` dentro do diretório do cofre (`/var/lib/nfcore/vault`, bind mount do host). Cada envio, leitura, uso e retirada do certificado vira uma linha JSON, com sucesso ou falha, encadeada por SHA-256 à linha anterior. A linha guarda quando, o escopo, o CNPJ, o fingerprint e o ator. Nunca guarda senha, conteúdo do PKCS#12 ou chave. Se a trilha não puder ser gravada, o envio e a retirada falham antes de alterar o cofre.

`a1-vault-ops.py` aceita esse único arquivo extra, que precisa ser regular e com permissão 0600. Ele vai junto no backup remoto, que copia o diretório inteiro, mas fica fora da paridade de registros cifrados e do export offline. Qualquer outro arquivo ou link no diretório continua bloqueando o backup.

Para verificar a integridade da trilha no container:

    python -c "from kordena_fiscal.vault.a1_audit import verify_a1_audit_chain as v; print(v('/var/lib/nfcore/vault/a1-audit.jsonl'))"

## R1 — monitoramento e backup cifrado (opt-in, não ativado)

Construído em 17/12/2026 e **desligado por padrão**. Nenhum destes arquivos é chamado por `deploy.sh`,
`install.sh` ou `backup.sh`, e nada é instalado sem ordem do Diretor.

| Arquivo | Função |
|---|---|
| `db-r1-backup.sh` + `r1-lib.sh` | Backup base, envio de WAL a cada 5 min, envio do dump diário e retenção, em repositório restic remoto e cifrado |
| `compose.db-wal-archive.opt-in.yml` | Liga o arquivamento de WAL no `nfcore-db` (RPO ≤15 min); exige recriar o banco uma vez |
| `db-restore-rehearsal.sh` | Restaura base + WAL num PostgreSQL isolado sem rede e compara contagens com produção (só leitura) |
| `ops-probe.py` | Sonda do host: banco, API, alertas internos, contêineres, backups, TLS e disco; avisa por heartbeat |
| `*.service.example` / `*.timer.example` (R1) | Agendamentos opt-in: wal-ship 5 min, daily 04:30, ensaio dom 05:00, sonda 5 min |
| `test-db-pitr-r1.sh` | Teste ponta a ponta local (roda no CI) |

Política, procedimentos e a lista de ativação: [NFCORE_V1_R1_MONITORING_BACKUP_2026-12-17.md](../../docs/operations/NFCORE_V1_R1_MONITORING_BACKUP_2026-12-17.md).
