# ERP-14 — Resiliência e escala do ingresso ERP

> **CURRENT — 15/12/2026 — T26 DONE_CERTIFIED_INTERNAL • T27 IMPLEMENTED_NOT_CERTIFIED.** #697 26033b0015736f9449a91b95b9abced4b927dbac → 6f0a916004d1c9dcf2528758dc55e2cc4f444654 sem diferença de arquivos. CI #4062, governança #3463, T2 #1944 PASS. [Pós #4063](https://github.com/faabio3131/nf-core-v001/actions/runs/49630230903) e governança #3464 PASS. 9.430 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 44/51 (86,27%). T27 em feat/nfcore-t27-provisions, ver docs/NFCORE_T27_PAYROLL_PROVISIONS.md. T28 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T25 DONE_CERTIFIED_INTERNAL • T26 IMPLEMENTED_NOT_CERTIFIED.** #696 5a018b72cf0309fa3f7863da3a21afe4eb66092c → 79cf27dd7eab0ccdcbc465ec262a11219bd8581c sem diferença de arquivos. CI #4060, governança #3461, T2 #1943 PASS. [Pós #4061](https://github.com/faabio3131/nf-core-v001/actions/runs/49619802672) e governança #3462 PASS. 9.407 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 43/51 (84,31%). T26 em feat/nfcore-t26-cct-retro, ver docs/NFCORE_T26_COLLECTIVE_PAYROLL.md. T27 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T24 DONE_CERTIFIED_INTERNAL • T25 IMPLEMENTED_NOT_CERTIFIED.** #695 114600afc1e875fb97dda4f156d330561770ea71 → 8b58d452f7cec253b519d51f3c3c8d232bdb9856 sem diferença de arquivos. CI #4056, governança #3457, T2 #1937 PASS. [Pós #4057](https://github.com/faabio3131/nf-core-v001/actions/runs/49584498398) e governança #3458 PASS. 9.351 aprovados e 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 42/51 (82,35%). P2 de quitação de dezembro em janeiro corrigido na candidata T25, ainda fora da main. Seguir docs/NFCORE_T25_PAYROLL_EVENTS.md em feat/nfcore-t25-payroll-events. T26 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T23 DONE_CERTIFIED_INTERNAL • T24 IMPLEMENTED_NOT_CERTIFIED.** #694 3d738e5259ba0fc3b60425806803fde89077698d → 2bbc8bdb329686136a0eecda4371f1d873e8ec44 sem diferença de arquivos. CI #4054, governança #3455, T2 #1934 PASS. [Pós #4055](https://github.com/faabio3131/nf-core-v001/actions/runs/49571329540) e governança #3456 PASS. 9.295 aprovados e 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 41/51 (80,39%), ERP 18/18. Seguir docs/NFCORE_T24_MONTHLY_PAYROLL.md em feat/nfcore-t24-monthly-payroll. T25 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — ERP-15 DONE_CERTIFIED_INTERNAL • T23 IMPLEMENTED_NOT_CERTIFIED.** [#694](https://github.com/faabio3131/nf-core-v001/pull/694) com cadastro DP, RLS e Tabela 03 em revisão. Evidência de CI vinculada ao HEAD na PR. Sem merge da T23. #693 ac32d852ac5548cc5acc87a7c87512bdbc172778 → c4819ff5c8282e66de0eeffabc01b25f0461fa29, sem diferença de arquivos. CI #4051, governança #3452 e T2 #1929 PASS. [Pós #4052](https://github.com/faabio3131/nf-core-v001/actions/runs/49453683593) e governança #3453 PASS. 9.263 aprovados, 1 skip prévio em test_p02_t02_fiscal_surfaces.py:397. ERP 18/18, Master 40/51 (78,43%). T22 #672 e ERP-15 liberam T23. Seguir docs/NFCORE_T23_PAYROLL_HANDOFF.md em feat/nfcore-t23-payroll-foundation. T24 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 14/12/2026 — ERP-14 DONE_CERTIFIED_INTERNAL • ERP-15 IN_PROGRESS.** #692 7d40bb61abc74f49a96b21fd047e87a823685a5a → d010d0d0ae9e96c1d9926348684b00c7de89892c, árvore 649a08c88d16b3e4d2e3bce8bc4fc64aaa40bd0e. CI #4049, governança #3450, T2 #1926 PASS. [Pós #4050](https://github.com/faabio3131/nf-core-v001/actions/runs/49446778564) e governança #3451 PASS. 9.257 testes aprovados e um skip prévio em test_p02_t02_fiscal_surfaces.py:397. Quotas por processo. Master 39/51 (76,47%), ERP 17/18. Seguir docs/NFCORE_ERP15_HANDOFF.md na branch feat/nfcore-erp15-integrated-certification. Sem liberação de T23, homologação ou deploy.

Histórico pré-merge de 14/12/2026 · feat/nfcore-erp14-resilience · base 0181b2a22a785b715eff164cacff47284ebf5f0b · IMPLEMENTED_NOT_CERTIFIED

## Aceite interno

O ingresso durável usa o limitador existente por instalação e por conta do provedor no escopo da organização, ambiente e host. A reserva sob uma trava impede consumo parcial. Uma conta em duas unidades compartilha a cota. Uma janela vencida é descartada na rotação, com tolerância de uma janela anterior. Não compartilhar relógio fornecido por cliente. As cotas são locais ao processo e exigem instância compartilhada. Não há promessa de limite distribuído entre réplicas.

Em leitura paginada, pull_next preserva o contrato original. pull_resilient permite até cinco tentativas com FiscalRetryPolicy, respeita o intervalo declarado e revalida a seleção. Timeout de leitura, 429, 500, 502, 503 e 504 são transitórios. Atraso superior ao orçamento encerra o ciclo. Não repetir emissão, escrita ou confirmação incerta. Retomar pela sequência durável e tratar divergência por revisão humana.

## Execução reproduzível

Usar PostgreSQL descartável, vazio e exclusivo com dependências de desenvolvimento, ERP e postgres. Definir NFCORE_TEST_POSTGRES_DSN somente no executor. O ensaio cria tabelas e retém evidências sintéticas. Descartar a base de teste ao final.

```sh
PYTHONPATH=src ERP14_ISOLATED=yes python tests/contracts/erp14_load.py --full
PYTHONPATH=src python -m pytest -s tests/contracts/test_erp*.py tests/security
```

Sem --full, apenas ensaio curto. Resultado local em PostgreSQL 16.2 isolado, 9 CPUs lógicas disponíveis, 10.206.448 KiB de RAM reportada, 12 threads no gerador. Dez organizações, duas unidades cada, dois perfis sintéticos, vinte partições. O gerador alterna versões fora de ordem e intercala 10% de reentregas. Cada evento atravessa assinatura, validação, inbox, outbox, revisão local e leitura de confirmação. O cronômetro inclui espera desde o agendamento. A concorrência é entre partições. Testes de disputa na mesma instalação e falhas são executados separadamente.

| Fase | Eventos | Aceitação p50 / p95 / p99 (ms) | Conclusão p50 / p95 / p99 (ms) |
|---|---:|---|---|
| 10/s por 1.800 s | 18.000 | 4,975 / 6,543 / 10,034 | 9,815 / 14,020 / 17,682 |
| 50/s por 60 s | 3.000 | 4,124 / 4,877 / 6,562 | 8,540 / 11,691 / 14,111 |

Limites internos do ADR atendidos nesta execução. Drenagem dentro do período de pico, zero deadlocks reportados. Máximo de duas tarefas pendentes no gerador. As amostras de locks a cada 30 s não cobrem todos os instantes. CPU e RSS são do processo Python. Resumo bruto do ensaio, em segundos, KiB e bytes conforme o campo. O resumo de recibos depende dos IDs isolados por execução.

```jsonl
{"seconds": 1800, "rate": 10, "ack_ms": {"50": 4.975, "95": 6.543, "99": 10.034}, "review_ms": {"50": 9.815, "95": 14.02, "99": 17.682}, "drain_s": 0, "max_inflight": 2, "waiting_locks_sample_max": 0, "wall_s": 1799.914132842, "cpu_s": 112.24918281400001, "rss_kib": 82956}
{"seconds": 60, "rate": 50, "ack_ms": {"50": 4.124, "95": 4.877, "99": 6.562}, "review_ms": {"50": 8.54, "95": 11.691, "99": 14.111}, "drain_s": 0, "max_inflight": 2, "waiting_locks_sample_max": 0, "wall_s": 1859.904082817, "cpu_s": 128.01239937399998, "rss_kib": 83048}
{"processed": 21000, "replays": 2100, "quota": {"accepted": 23100, "denied": 0, "active_buckets": 80}, "commits_deadlocks_bytes": [107193, 0, 178139619], "receipt_digest": "15ff13ea15b765d500d98cf49eb26e414e55ef327a2da41f179be36248c750b0"}
```

21.000 efeitos únicos, 2.100 reentregas vinculadas aos mesmos recibos. Escopo, versão processada e referência de confirmação conferidos por evento. Backfill de 60 competências de 2022 a 2026, uma compra por página, retomada na página 31, comparação de checksums. PostgreSQL 1,313 s e 171.148 bytes de pico rastreado em Python. SQLite 0,991 s e 145.981 bytes. Este é o volume demonstrado por fluxo histórico. Não extrapolar para 60 meses de produção. A carga exercita o ingresso de eventos, sem dependência do adaptador de leitura paginada. A suíte dirigida final cobriu a correção de compatibilidade do timeout do SDK e as falhas simuladas separadamente, com 591 PASS.

## Operação e privacidade

Registrar register_erp_admission uma vez por limitador no MetricsRegistry do processo de homologação. Acompanhar nfcore_erp_admission_total por accepted/denied e nfcore_erp_quota_buckets. São contadores locais desde a inicialização, sem empresa, instalação, URL ou conteúdo. Não confundir admissão com confirmação durável. Verificar também dead-letter, idade e progresso do outbox. Se houver saturação, suspender novas páginas da conta afetada, conferir janela, revisão e último checkpoint e só depois retomar. Manter o histórico de evidência no armazenamento canônico, sob as permissões originais. Não copiar payloads para tickets ou telemetria. Em reversão, retirar o uso da leitura resiliente e reverter a PR pelo fluxo autorizado, preservando recibos.

A trilha de revisão continua no inbox/outbox com referência ao evento, escopo, versão e resultado. A inspeção interna não substitui avaliação jurídica LGPD, política de retenção por cliente, auditoria independente, RPO/RTO em homologação ou SLO de disponibilidade mensal. Sem tráfego externo, deploy ou alteração produtiva. ERP-15 exige merge autorizado e pós-merge verde.
