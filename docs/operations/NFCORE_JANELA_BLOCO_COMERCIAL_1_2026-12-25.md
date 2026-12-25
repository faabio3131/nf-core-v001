# Janela controlada do NFCore: Bloco Comercial 1 (pré-voo, 25/12/2026)

Estado: **plano**. Nada aqui foi executado. A janela só abre depois do sinal
"Iron Fit concluído" e do OK do dono em cada fase. Sem segredos neste arquivo:
só nomes de variáveis.

## 0. Alvos e o que muda

| Sistema | Produção hoje | Alvo aprovado | Banco |
|---|---|---|---|
| NFCore API + portal | `4f788ac0` (deploy manual de 24/12), `.deployed` = `0f97f293` | `7e33127c5cda4b13295bdb60436dd4300aafaf35` | v28 → v29 (opt-in) |
| NFCore worker | `0f97f293` | igual ao da API | idem |
| Command | (SHA em `/opt/fm/command`) | `acd39b867b895cf652cc07cdbcdf03e39333a3cf` | 0031 + 0032 |

Entre a produção e a main do NFCore, a única migração fiscal nova é a **v29**
(`fm_fiscal_production_grants`). No Command são a **0031** e a **0032**.

### Bloqueios achados no pré-voo (precisam de decisão antes da janela)

1. **A guarda de migração do NFCore não aplica a v29.** `migration_guard.py --apply`
   não passava `enable_fiscal_production_grants`, e a fronteira de release parava
   na v28. Pior: depois de aplicada a v29, o `deploy.sh` (passo
   `--assert-current-production`) passaria a recusar todo deploy. Correção em PR
   rascunho (esta PR): a v29 entra como opt-in pela mesma flag
   `NFCORE_FISCAL_PRODUCTION_GRANTS_DB=enabled`, com testes. Isso muda o SHA alvo
   do NFCore para o merge desta PR.
2. **O portão de deploy do Command recusa a 0032.** O `deploy-app` recusa linha
   nova com `DROP CONSTRAINT`/`DROP INDEX`, e a 0032 tinha as duas. Correção em PR
   rascunho no Command (0032 só aditiva, mesmo efeito). Isso muda o SHA alvo do
   Command para o merge daquela PR.
3. **O receptor de eventos do NFCore em produção não usa variável de ambiente.**
   Ele lê o segredo no Google Secret Manager por um vínculo durável
   (`fm_command_bindings` + vínculo de segredo) e exige a identidade GSM da API
   (`NFCORE_API_GSM_MODE=scoped-production-sa-v1`). Não existe ferramenta para
   gravar o vínculo `fm_command_bindings` em produção (só o método
   `CommandCommercialStore.configure`, sem rota nem script). Sem esse vínculo o
   NFCore não recebe eventos do Command e **o checkout fica fechado** (a oferta só
   anuncia compra com o receptor ligado). Proposta: uma PR à parte com um script
   administrativo governado, depois do OK.
4. **O worker do Command não tem agendador.** As rotas
   `/api/internal/billing/nfcore/{inbox,outbox}/process-one` existem, mas nenhum
   workflow as chama. Desligado por padrão, como pedido; ligar exige uma PR à
   parte (workflow agendado com token próprio) e o OK do dono.

Consequência: esta janela sobe **código + v29 + migrações do Command**, com a
venda ainda fechada. A venda só abre com os itens 3 e 4 e a autorização do dono.

## 1. Pré-voo somente leitura (no dia, antes de tudo)

No PC do dono: `ssh-add C:\Users\faabi\.ssh\fm_contabo2`, depois
`ssh fmadmin@13.140.234.22`. Nenhum comando abaixo altera nada.

NFCore (`cd /opt/fm/nfcore`):
- `./deploy.sh status` → deve mostrar `0f97f29`.
- `git -C src rev-parse HEAD` igual ao `SHA=` de `.deployed`; `git -C src status --porcelain` vazio.
- `docker ps` → `nfcore-api`, `nfcore-portal`, `nfcore-worker` saudáveis.
- Para cada serviço: a imagem em execução é a da tag canônica
  (`nfcore-api:current`, `nfcore-portal:current`, `nfcore-worker:controlled`). Se o
  deploy manual de 24/12 deixou outra tag, corrigir a tag antes (o `deploy.sh`
  recusa sem isso).
- `docker compose config --hash` de cada serviço igual ao rótulo do contêiner
  (o `deploy.sh` recusa se o Compose mudou e o contêiner não foi recriado).
- Nomes, nunca valores:
  `grep -c '^ *- *NFCORE_NFSE_PRODUCTION_GRANTS_FILE\|NFCORE_NFSE_PRODUCTION_GRANTS_FILE=' docker-compose.yml .env.worker`
  e, se existir, quantas liberações o arquivo tem (`python3 -c` contando `grants`).
  Se houver liberação de produção ativa, a fase C para e volta ao dono.
- `grep -c NFCORE_API_GSM_MODE docker-compose.yml` (identidade GSM da API, item 3).
- `ls -l .deploy-freeze` (deve não existir antes da janela).

Command (`cd /opt/fm/command`):
- `docker ps` → app saudável; `ls /opt/fm/command/MIGRATION_RECOVERY_REQUIRED` não existe.
- `grep -c '^FMCC_NFCORE_' .env` (esperado 0 antes da janela).
- SHA atual implantado (no `/opt/fm/deploy.log`).

## 2. Ordem da janela

Cada fase tem seu próprio ponto de parada. Não seguir para a fase seguinte sem
o OK do dono.

### Fase A: congelar e guardar
1. `touch /opt/fm/nfcore/.deploy-freeze` (para o deploy automático do cron).
2. Backup do banco NFCore: `/opt/fm/nfcore/backup.sh`, depois `nf_verify_dump`
   (sha256 + `pg_restore --list`) e um teste de restauração isolada
   (`restore-test.sh`) num banco descartável. Guardar o caminho do dump.
3. Backup do cofre A1: `/opt/fm/nfcore/nfcore-vault-backup.sh` (A1, CSC, ISS).
4. Cópia de `docker-compose.yml`, `.env`, `.env.worker` para
   `/opt/fm/backups/nfcore-janela-bc1/` (modo 600).
5. Backup do Command: `/opt/fm/backups/backup-command.sh` (o `deploy-app` também
   faz o dele, verificado, na fase D).

### Fase B: código do NFCore, sem migração e sem flag
1. PR de release main → `production` com o SHA alvo (merge, sem squash).
2. `NFCORE_COORDINATED_DEPLOY_APPROVED_SHA=<SHA> flock -n /tmp/nfcore-deploy.lock /opt/fm/nfcore/deploy.sh --coordinated`.
   O script faz backup verificado, guarda as imagens atuais como `:prev`, constrói,
   confere `--check-policy` e `--assert-current-production` (v28 continua válida
   com a flag desligada), sobe API, portal e worker e confere saúde e digests.
   Qualquer falha volta sozinho para as imagens anteriores.
3. Smoke (seção 3). Ponto de parada.

### Fase C: v29 governada (liberação fiscal no banco)
1. Novo backup verificado do banco (o rollback desta fase parte dele).
2. Aplicar só a v29, com aprovação explícita no próprio comando:
   ```
   cd /opt/fm/nfcore && docker compose run --rm --no-deps --pull never -T \
     -e NFCORE_FISCAL_PRODUCTION_GRANTS_DB=enabled \
     -e NFCORE_SCHEMA_MIGRATION_APPROVED=true \
     -e NFCORE_PRODUCTION_APPROVAL=PRODUCTION_APPROVED \
     nfcore-api python scripts/ci/migration_guard.py --apply
   ```
   Esperado: `schema migration: PASS ... applied=(29,)`. A guarda confere a origem
   v28 exata antes de qualquer DDL e recusa esquema parcial.
3. No mesmo minuto, ligar a flag nos dois lugares (sem ela, API e worker recusam
   subir com a v29 instalada):
   - `docker-compose.yml`, serviço `nfcore-api`: `NFCORE_FISCAL_PRODUCTION_GRANTS_DB=enabled`;
   - `.env.worker`: `NFCORE_FISCAL_PRODUCTION_GRANTS_DB=enabled`;
   - remover `NFCORE_NFSE_PRODUCTION_GRANTS_FILE`, se existir e estiver vazio (com a
     flag, os dois juntos fazem a API recusar subir).
4. `docker compose up -d --no-deps --no-build --pull never --force-recreate nfcore-api nfcore-worker`.
5. Smoke (seção 3) e conferência da trava (seção 5). Ponto de parada.

### Fase D: Command (0031 + 0032), worker desligado
1. Actions → **Deploy Command to Contabo** → SHA alvo de 40 caracteres e
   `DEPLOY_COMMAND`. O `deploy-app` faz dump verificado, recusa migração
   destrutiva, aplica 0031 e 0032 na subida e confere saúde.
2. Smoke do Command (seção 3). Ponto de parada.

### Fase E: segredos e variáveis (venda continua fechada)
Gerar os segredos no PC do dono (seção 4), nunca no servidor, nunca no git.
- NFCore `docker-compose.yml`, serviço `nfcore-api`:
  `NFCORE_COMMERCIAL_CHECKOUT_PROVIDER=command`,
  `NFCORE_COMMAND_CHECKOUT_BASE_URL=https://<host público do Command>`,
  `NFCORE_COMMAND_CHECKOUT_KEY_ID=nfcore-command-checkout-v1`,
  `NFCORE_COMMAND_CHECKOUT_SECRET_BASE64=<segredo de checkout>`.
- Command `/opt/fm/command/.env`:
  `FMCC_NFCORE_BILLING_TENANT_ID`, `FMCC_NFCORE_PRODUCT_ID`,
  `FMCC_NFCORE_CAKTO_CHECKOUTS_JSON`,
  `FMCC_NFCORE_CHECKOUT_KEY_ID=nfcore-command-checkout-v1`,
  `FMCC_NFCORE_CHECKOUT_SECRET_BASE64=<mesmo segredo de checkout>`,
  `FMCC_NFCORE_ENVIRONMENT=production`,
  `FMCC_NFCORE_COMMERCE_WORKER_ENABLED=NO`.
- Ficam para depois dos itens 3 e 4: `FMCC_NFCORE_EVENTS_URL`,
  `FMCC_NFCORE_EVENTS_KEY_ID`, `FMCC_NFCORE_EVENTS_SECRET_BASE64`,
  `FMCC_NFCORE_CAKTO_WEBHOOK_SECRET` (vem do painel da Cakto),
  `FMCC_NFCORE_COMMERCE_WORKER_SECRET`, e no NFCore
  `NFCORE_PRODUCTION_COMMAND_MODE=scoped-production-command-gsm-v1` com
  `NFCORE_PRODUCTION_COMMAND_KEY_ID` (o valor do segredo de eventos vai para o
  Google Secret Manager, não para o `.env`).
- Recriar só a API do NFCore e o app do Command. Smoke. Remover
  `/opt/fm/nfcore/.deploy-freeze` só no fim, com o OK do dono.

## 3. Smoke checks

NFCore, depois de cada fase:
- `docker exec nfcore-api python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8080/health/ready', timeout=3).status)"` → 200.
- `curl -sI https://app.nfcore.com.br/` → 200; `curl -s https://api.nfcore.com.br/health/ready` → pronto.
- Rótulo de revisão das imagens = SHA alvo (`docker image inspect -f '{{index .Config.Labels "org.opencontainers.image.revision"}}'`).
- `migration_guard.py --assert-current-production` (via `docker compose run`) → `PASS READ_ONLY CURRENT`.
- Login no portal com 2FA (dono), Central abre, fingerprint do A1 igual ao de antes.
- Emissão de produção de todo cliente continua em "Aguardando aprovação humana".
- `curl -s https://api.nfcore.com.br/v1/commercial/offer` → responde e **não**
  anuncia compra enquanto o receptor de eventos não existir.
- Fase C: `SELECT count(*) FROM fm_fiscal_production_grants` → 0.

Command, depois da fase D/E:
- App saudável no `docker ps` e no healthcheck do `deploy-app`.
- `SELECT max(id) FROM drizzle.__drizzle_migrations` subiu duas posições; tabelas
  `fmcc_nfcore_*` existem e estão vazias.
- `POST /api/internal/billing/nfcore/outbox/process-one` responde desligado
  (worker em `NO`).

## 4. Segredos novos (nomes; valores só no cofre local)

| Segredo | NFCore | Command |
|---|---|---|
| Checkout (Command confere a assinatura do NFCore) | `NFCORE_COMMAND_CHECKOUT_SECRET_BASE64` + `NFCORE_COMMAND_CHECKOUT_KEY_ID` | `FMCC_NFCORE_CHECKOUT_SECRET_BASE64` + `FMCC_NFCORE_CHECKOUT_KEY_ID` |
| Eventos (NFCore confere a assinatura do Command) | Google Secret Manager, via `NFCORE_PRODUCTION_COMMAND_MODE` + `NFCORE_PRODUCTION_COMMAND_KEY_ID` e o vínculo `fm_command_bindings` | `FMCC_NFCORE_EVENTS_SECRET_BASE64` + `FMCC_NFCORE_EVENTS_KEY_ID` |

Os dois lados de cada segredo usam o **mesmo** valor: 32 bytes ou mais, em
base64. Gerar no PC e guardar com DPAPI, sem imprimir na tela:

```powershell
$dir = 'C:\Users\faabi\Cofre_Chaves_Locais'
foreach ($name in 'nfcore-command-checkout-v1','nfcore-command-events-v1') {
  $bytes = New-Object byte[] 48
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $b64 = [Convert]::ToBase64String($bytes)
  ConvertTo-SecureString $b64 -AsPlainText -Force |
    ConvertFrom-SecureString | Set-Content -Path "$dir\$name.dpapi" -NoNewline
  Remove-Variable b64, bytes
}
```

Para levar ao servidor sem eco, ler o `.dpapi` com
`[Net.NetworkCredential]::new('', (Get-Content $f | ConvertTo-SecureString)).Password`
direto num `ssh ... "umask 077; cat > arquivo"` e colar no Compose/`.env` lá.

## 5. Travas que continuam

- **"Aguardando aprovação humana":** a v29 cria a tabela vazia. Nenhuma linha
  ACTIVE nasce sozinha: cada liberação exige aprovação humana e evidência de
  homologação oficial; a role de tenant não escreve na tabela (só a de sistema).
  Com a flag, o arquivo de liberação do host deixa de valer, então nenhum caminho
  antigo libera produção por fora.
- **Worker do Command desligado:** `FMCC_NFCORE_COMMERCE_WORKER_ENABLED=NO` e
  nenhum agendador. Sem worker, um pagamento na Cakto fica só registrado; nada é
  entregue ao NFCore.
- PR #250 do Command, branch production do Command e cron de deploy: intocados.

## 6. Rollback

- **Fase B (código):** automático no `deploy.sh` (volta às imagens `:prev` e
  confere saúde). Manual, se preciso: `docker tag` das imagens `:prev` para as
  tags canônicas e `docker compose up -d --no-deps --no-build --force-recreate
  nfcore-api nfcore-portal nfcore-worker`. Banco intocado.
- **Fase C (v29):** o código anterior à v29 não sobe com a v29 instalada. Então:
  (1) preferido, manter o código novo e só investigar; (2) se for preciso voltar,
  com o OK do dono e a tabela ainda vazia, desfazer só a v29
  (`DROP TABLE fm_fiscal_production_grants` e apagar a linha 29 de
  `fm_schema_migrations`), tirar a flag dos dois lugares e recriar API e worker;
  (3) último recurso, restaurar o dump do início da fase C, só por decisão do dono.
- **Fase D (Command):** falha antes da migração volta sozinha para `fmcc:prev`.
  Falha depois da tentativa de migração cria `MIGRATION_RECOVERY_REQUIRED` e
  para: sem restore automático. As tabelas novas não são lidas pelo código
  antigo, então voltar a imagem `fmcc:prev` é seguro; restore só por decisão do dono.
- **Fase E:** voltar as cópias de `docker-compose.yml`/`.env` da fase A e recriar.
- Freeze só sai depois do OK final.

## 7. Vínculo do segredo de eventos (ferramenta governada, depois da janela)

Rota: `POST /internal/production/command-events-binding` (só produção, só
`platform_admin` logado com 2FA e CSRF, desligada por padrão). Ela grava só
referências: o vínculo fixo do segredo no GSM (`workload nfcore-api`,
`kind signature`, propósito `commercial.command.webhook`) e a linha de
`fm_command_bindings` com o `key_id`. Nenhum valor de segredo passa por ela.

Ordem, com o OK do dono:
1. No PC do dono, criar a versão no GSM com os **bytes** do segredo de eventos
   (o Command decodifica o base64 e assina com os bytes), sem eco:
   ```powershell
   $f = 'C:\Users\faabi\Cofre_Chaves_Locais\nfcore-command-events-v1.dpapi'
   $b64 = [Net.NetworkCredential]::new('', (Get-Content $f | ConvertTo-SecureString)).Password
   $tmp = New-TemporaryFile
   [IO.File]::WriteAllBytes($tmp, [Convert]::FromBase64String($b64)); Remove-Variable b64
   gcloud secrets create nfcore-command-events-v1 --project <projeto GSM> --replication-policy automatic
   gcloud secrets versions add nfcore-command-events-v1 --project <projeto GSM> --data-file $tmp
   Remove-Item $tmp
   ```
   e dar à conta de serviço da API só `secretAccessor` nesse segredo.
2. No compose da API, só `NFCORE_PRODUCTION_COMMAND_BINDING_ADMIN=platform-admin-v1`
   (a API precisa já estar com `NFCORE_API_GSM_MODE=scoped-production-sa-v1`).
   Recriar a API. Não ligar ainda o modo do receptor: com o modo ligado e sem
   vínculo, a API recusa subir.
3. Logado no portal como platform_admin, enviar:
   ```json
   {"key_id": "nfcore-command-events-v1", "binding_id": "command-nfcore-production",
    "reference_id": "sec_nfcore_command_events_v1",
    "resource": "projects/<projeto GSM>/secrets/nfcore-command-events-v1",
    "cloud_version": "1", "secret_version": 1,
    "not_after": "<data ISO com fuso, até 400 dias>", "enabled": true,
    "secret_expected_revision": 0, "command_expected_revision": null}
   ```
   A rota lê a versão no GSM pelo mesmo caminho que a API usa ao subir e
   responde `verified: true` ou `false`, sem detalhe. Só seguir com `true`.
4. Tirar `NFCORE_PRODUCTION_COMMAND_BINDING_ADMIN` e pôr
   `NFCORE_PRODUCTION_COMMAND_MODE=scoped-production-command-gsm-v1` e
   `NFCORE_PRODUCTION_COMMAND_KEY_ID=nfcore-command-events-v1` no compose da API.
   Recriar a API. O checkout só anuncia compra com o receptor ligado.
5. No Command: `FMCC_NFCORE_EVENTS_URL=https://api.nfcore.com.br/v1/commercial/command/events`,
   `FMCC_NFCORE_EVENTS_KEY_ID=nfcore-command-events-v1` e
   `FMCC_NFCORE_EVENTS_SECRET_BASE64` com o mesmo segredo.

Desligar ou trocar: a mesma rota com `enabled: false` (ou nova versão e
`secret_version` maior) e as revisões esperadas do registro atual.
