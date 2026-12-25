# NFCore — Onda 2 do portal (autoatendimento)

Registro da Onda 2 do portal do NFCore: o que entrou, como está em produção e o que
ainda depende de decisão humana. Fora do cronograma Master; pedida pelo proprietário
em 24/12/2026.

## O que entrou

| PR | Conteúdo | Merge na main |
|---|---|---|
| [#754](https://github.com/faabio3131/nf-core-v001/pull/754) | Envio delegado do A1 (Iron Fit) com o isolamento entre empresas (RLS) ligado | `2dc0d84c`, 24/12/2026 |
| [#755](https://github.com/faabio3131/nf-core-v001/pull/755) | Autoatendimento pelo portal: trava real de produção no aviso e na Visão geral, perfil fiscal completo e versionado (CNPJ imutável), vínculos de provedor versionados, padrões da NFS-e (ISS, cTribNac, código municipal, retenção) e CSC da NFC-e selado no cofre | `4f788ac0`, 24/12/2026 |
| PR desta correção | Os 2 achados P2 do Codex na #755 (abaixo) | rascunho, sem merge |

## Estado em produção (24/12/2026)

Registro do estado informado pelo proprietário em 25/12/2026; este repositório não
confere a VPS.

- API e portal rodando a main `4f788ac0` (com #754 e #755), deploy de 24/12/2026 às
  17h22 UTC com o ok do proprietário; worker preservado em `0f97f29`; sem migration;
  banco intocado. Produção saudável após o deploy.
- Backup diário do cofre (A1 + CSC + ISS) às 03h50 pelo cron do servidor
  (`/opt/fm/nfcore/nfcore-vault-backup.sh`, cópias locais em `/opt/fm/backups/nfcore-vault`),
  validado. A cópia para fora do servidor ainda depende de acesso root.
- Chave do cofre (`NFCORE_A1_VAULT_KEY_BASE64`) rotacionada, com SHA-256 parcial
  `5a85f0b9`, e cópia protegida por DPAPI guardada fora da VPS, conforme informado
  pelo proprietário em 25/12/2026. O valor da chave nunca vai para o repositório,
  para logs ou para documentos.
- **Trava fiscal de produção ativa**: o portal mostra "Aguardando aprovação humana"
  até existir liberação humana de produção para a unidade. Nenhuma unidade foi
  liberada. A liberação continua dependendo da homologação e do GO humano.

## Correção dos P2 da #755 (cofre versionado e referência CSC por provedor)

1. **Consistência entre o cofre e a transação.** Antes, o documento do cofre (ISS ou
   CSC) era sobrescrito dentro da transação; se a auditoria, o recibo do comando ou o
   `commit` falhassem, o banco voltava à versão anterior, mas o cofre já tinha o valor
   novo, e o valor antigo se perdia. Agora cada versão confirmada no banco tem o seu
   próprio arquivo selado e imutável (`<escopo>.v<versão>.settings.enc`, versão dentro
   da AAD do AES-GCM), e toda leitura escolhe a versão confirmada no banco
   (`fm_configuration_revisions`). Se a transação falha antes do `commit`, a versão não
   confirmada é descartada; se o próprio `commit` falha, o arquivo fica órfão e nunca é
   lido, porque o banco não confirmou essa versão. Arquivos salvos antes desta correção
   (sem versão no nome) continuam sendo lidos como a versão confirmada enquanto não
   houver arquivo versionado para ela. Sem migration e sem tabela nova.
2. **Referência CSC única por provedor.** `reference_id` é a chave primária de
   `fm_control_plane_secret_references`; com dois provedores NFC-e na mesma unidade e
   ambiente (por exemplo autorização e consulta), o mesmo identificador colidia. Agora
   o identificador inclui um resumo do provedor (`ref:nfcore-csc-<escopo>-<provedor>`)
   e todos apontam para o mesmo documento selado do CSC.

Testes: `tests/web/test_portal_onda2_fiscal_settings.py` (falha da auditoria depois da
escrita no cofre, falha do `commit`, dois provedores NFC-e, imutabilidade e vínculo de
versão no cofre, leitura de documento anterior ao versionamento).

Operação: a pasta do cofre (`NFCORE_A1_VAULT_DIR`, subpasta `fiscal-settings`) passa a
guardar uma versão por salvamento; o backup diário já copia a pasta inteira.

## Limites que continuam valendo

- Nada aqui libera produção fiscal nem altera a trava "Aguardando aprovação humana".
- Merge e deploy só com autorização explícita do proprietário.
- Referência CSC só é criada para vínculos NFC-e que existem no momento do salvamento;
  vínculo criado depois pede salvar o CSC de novo.
- Validação real em homologação com o e-CNPJ A1 próprio depende de deploy autorizado.
