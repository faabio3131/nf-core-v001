# NFCore V1 — Plano de atualização integral da produção antes das vendas (17/12/2026)

> **Plano, não execução.** Nada aqui foi feito em produção. Cada janela exige autorização N3 do
> Diretor com o SHA exato. Base: aprovação do proprietário de 17/12/2026 ("Preparar o plano de
> atualização integral da produção antes do início das vendas"). O NFCore ainda não tem clientes,
> então a janela pode ser escolhida livremente; configurações, certificados, integrações, dados,
> backup e rollback continuam preservados.

## 1. Onde estamos (verificado em 17/12/2026, somente leitura no Git)
| Referência | Commit | Observação |
|---|---|---|
| `production` | `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` | "promote certified Web closure (#663)", 06/12 |
| `main` | `10330c57b6c79394facbc438c8f7e11c73cfd436` | base da auditoria e do R0 |
| Distância | 355 commits só na `main`; 10 só na `production` (merges de release e backports #634/#635) | |
| Diferença de árvore | 337 arquivos (+63.622/−846); 164 em `src` | |
| Merge `production` + `main` | sem conflito; árvore resultante **idêntica** à da `main` (`ecb699c4…`) | `git merge-tree --write-tree` |

Os backports que só existem na `production` já estão evoluídos na `main`: o merge não perde nada
e não reintroduz código antigo.

## 2. O que muda e o que não muda
- **Imagens:** API e Worker passam a instalar o extra `erp` (`jsonschema>=4.18,<5`) e novos dados de
  pacote (`erp_contracts/*.json`, `runtime/official/*`). O build precisa de acesso ao PyPI.
- **Schema:** continua **v23**. O `migration_guard.py` é igual nas duas branches; o `deploy.sh` só lê
  o schema e bloqueia se algo estiver pendente.
- **Funções opt-in que continuam desligadas:** MFA (v24, `NFCORE_HUMAN_MFA`), economia (v25/v26,
  `NFCORE_ECONOMY_ENABLED`), folha (`fm_dp_*`, só por `initialize_payroll`, nunca na subida da API,
  e só em homologação), Bling, trial público, `tpAmb=1`. Ligar qualquer uma é decisão separada.
- **Compose e executor:** `compose.prod.yml`, `deploy.sh` e `deploy-lib.sh` não mudam entre as duas
  branches; o Worker segue o perfil `worker-authorized` já aprovado.
- **O que a atualização não faz:** não emite nota real, não declara capacidades, não substitui as
  homologações H01–H06 nem a certificação comercial.

## 3. Ordem recomendada
1. **Antes:** merge do R0 (#705) e do R1 na `main`, se o Diretor aprovar, para que a produção já
   receba os documentos e as ferramentas de backup. Então o SHA alvo passa a ser o novo HEAD da `main`.
2. **Ativar o R1** (lista da seção 7 de `NFCORE_V1_R1_MONITORING_BACKUP_2026-12-17.md`), se autorizado,
   para que a janela já tenha WAL, cópia fora do servidor e monitores. Sem isso, vale o backup atual
   (`backup.sh` + restauração isolada provada), como em 04/12.
3. **Ensaio** no ambiente isolado `/opt/fm/nfcore-ensaio` com o SHA alvo (seção 5 do P0 de 04/12):
   build, `/health/ready`, Portal 200, Worker ONESHOT, schema v23, tempo de build medido.
4. **Janela N3** (seção 4 abaixo).
5. **Conferência** das telas e fluxos (seção 7 do P0 de 04/12) e liberação do cron.

## 4. Janela de produção (somente com autorização N3 e SHA)
1. `touch /opt/fm/nfcore/.deploy-freeze` (cron passa a registrar FROZEN).
2. Backup novo do banco com sha256 e restauração isolada provada (R1 ou `restore-test.sh`);
   backup do cofre A1 (`nfcore-a1-backup`), sem copiar segredos para fora do host.
3. Ler o Compose efetivo, os Workers ativos e o schema (v23, ledger Cakto 1–3), só leitura.
4. Criar a PR de release `main` → `production` como **merge** (sem reescrever histórico), CI verde no SHA do merge.
5. Merge da PR = autorização do deploy. Executar sob o lock canônico:
   `NFCORE_COORDINATED_DEPLOY_APPROVED_SHA=<SHA> flock -n /tmp/nfcore-deploy.lock /opt/fm/nfcore/deploy.sh --coordinated`.
6. Verificar `/health/ready`, Portal, Worker saudável sem reinícios, login do proprietário,
   unidades, certificado A1 (fingerprint e validade inalterados) e faixa de aprovação humana.
7. Remover o freeze só depois da conferência. Registrar SHA, horários e resultados.

## 5. Rollback
- Schema não muda, então o rollback é **só de código**: nova PR de avanço na `production` com a
  árvore `a489cfb0` e deploy coordenado; o `deploy.sh` também volta as imagens `:prev` sozinho se a
  saúde falhar.
- Nunca restaurar o banco nesta janela. Restauração do banco só por decisão própria e pelo runbook
  `NFCORE_CONTABO_V21_V23_CUTOVER.md`.
- Critério de rollback: `/health/ready` falhando por mais de 2 min, Worker reiniciando, login ou
  leitura do A1 quebrados, ou qualquer pedido de DDL.

## 6. Critérios de GO
- CI verde no SHA do merge; ensaio aprovado; backup e restauração isolada provados no dia;
  freeze ativo; Compose efetivo conferido; autorização N3 com o SHA.

## 7. Riscos e o que ainda não está provado
- Build das imagens novas no host (dependência `jsonschema`) só se prova no ensaio.
- Estado vivo do host (Workers, overlays, espaço em disco) só se confirma no host.
- 355 commits é uma atualização grande: por isso o ensaio completo é obrigatório antes da janela.
