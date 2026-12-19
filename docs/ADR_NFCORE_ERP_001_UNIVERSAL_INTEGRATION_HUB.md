# ADR-ERP-001 — Hub universal sobre a arquitetura fiscal única

Estado: DECISÃO ARQUITETURAL INTEGRADA E CERTIFICADA INTERNAMENTE (#673, CI pós-merge #3928 e gov #3332 SUCCESS; complemento #674, CI #3930 e gov #3334 SUCCESS). Data 09/12/2026. Base auditada `80156b3e7186ed0b2cc8ba6d426902ce0115272c`, árvore `fce4b904e187db5b2e1d029b975af689989bcd18`. Decisão de construção integral do proprietário registrada na issue #620 e no Master v4.1; as escolhas técnicas específicas abaixo são propostas desta entrega, não autorização de operação externa.

## Contexto e decisão

A necessidade é conectar ERPs de portes distintos sem duplicar a autoridade fiscal. Preservar ADR-UIR-001/002, packs FM, control plane, segurança, domínio, persistência, API/Portal/Worker e execução fiscal. `contracts/v1/manifest.json` 1.1.0 está superseded; a interface vigente é `contracts/v2/manifest.json` 2.0.0 em URLs /v1/. Não importar o payload legado nem criar um endpoint de emissão alternativo. `integrations/contract.py` ainda usa a nomenclatura v1 das URLs: resolver declaração não equivale a autorizar operação nem readiness.

Escolha: extensão modular na composição existente, ports tipados e adaptadores explícitos. ERP-02 define envelope e fatos de negócio versionados, sem duplicar schemas fiscais vigentes; ERP-03 resolve manifesto e instalação, ERP-04 generaliza autenticação e bindings, ERP-05 normaliza, ERP-06 utiliza inbox/outbox e UoW existentes. ERP-07 prova extensão com provedor sintético e Bling como referência. ERP-08 adapta o Bling por compatibilidade, sem reescrever antes de seus gates. Não implementar neste ADR novos endpoints, runtime, tabelas, conectores ou flags.

Alternativas rejeitadas: (A) motor fiscal por ERP, por duplicação e inconsistência tributária; (B) microsserviço/banco/fila universal paralelos, por duplicação de autoridade, atomicidade e operação; (C) plataforma de scripts/mapeamentos arbitrários, por insegurança e irreprodutibilidade; (D) tratar payload de fornecedor ou modelo IA como autorização fiscal, por violar UIR e RBAC; (E) obrigar todos os provedores a ter as mesmas capacidades, por inventar contrato.

## Fronteiras e fluxo TARGET (não implementado)

```mermaid
flowchart LR
  ERP[ERP: fatos comerciais] --> P[Adaptador explícito / versão]
  P --> I[Ingress e identidade canônicos]
  I --> Q[Inbox existente / outbox / UoW]
  Q --> M[Mapeamento determinístico versionado]
  M --> F[Fatos canônicos e evidência]
  F --> G[Bridge: capacidade + preparação]
  G --> H[Revisão / autorização humana quando exigida]
  H --> C[Core / executor fiscal único]
  C --> A[Autoridade fiscal oficial]
  C --> R[Resultado / arquivo canônico]
  R --> O[Outbox existente]
  O --> P
  F --> E[Central fiscal T01-T22]
  E --> X[Exportação contábil governada]
```

Identidade: host_namespace, tenant_id, unit_id, environment são resolvidos pela identidade autenticada e pelo binding canônico, jamais pelo corpo/header livre do ERP. Instalação é uma identidade complementar vinculada ao provider, empresa externa, versão e ambiente, nunca um segundo tenant. Segregar por instalação também no estado de sincronização, idempotência, credenciais e roteamento; não ampliar permissões da partição fiscal. Bling hoje impede mais de uma companhia ativa na mesma partição de outbox; manter essa invariante durante ERP-02–07 e ERP-08 até prova explícita de uma evolução segura, sem colisão de chaves, claims ou retorno. Não supor múltiplas instalações ativas na mesma partição.

Fatos: IDs externos são nomes dentro da instalação; identidade canônica de documento, CNPJ emitente, competência, jurisdição, regime, elegibilidade, alíquotas e CST/CFOP são determinados pelos serviços fiscais e perfil efetivo. Adaptador fornece fatos com origem, versão, hash, unidade, precisão, data de competência e identificadores de correlação. Valores monetários em centavos inteiros quando aplicável; quantidades/decimais por unidade com precisão explícita. Rejeitar perda, truncamento, valor ambíguo, bool como inteiro, campo fiscal calculado por mapeamento, código executável, URL arbitrária e documento inválido. Mapeamento só transformação estrutural/tipagem; nenhuma inferência tributária. Divergência vai para revisão, nunca vira zero. A IA pode recomendar e explicar, não aprovar, executar ou decidir invariantes.

Mutações: evento recebido não autoriza emissão. Preparação gera document_id; emissão em outra ação e somente com grants, idempotência, capacidade, perfil e controles canônicos. Separar importação de documento histórico de nova emissão; documentos históricos e comprovantes são evidência, não autorização. Retorno de status/espelho fiscal é versão/provedor/capacidade explícita, usa resultado arquivado, não recalcula tributo nem emite automaticamente no ERP. Se fornecedor não aceita XML ou campos cBenef, vICMSDeson, IBS/CBS, revisão T13, preservar referência no NFCore e marcar lacuna específica; não inventar campo.

## Identidade, dados e transações

Reaproveitar PostgresFiscalDatabase, UoW, schema migrations governadas, RLS/escopo, FiscalInboxService, outbox fiscal, arquivo e idempotência. Novos metadados universais apenas quando lacuna demonstrada e na mesma autoridade/dados. Envelope ERP-02: provider/product/version, installation_id, source_entity/id/version, source_event_id, correlation/causation, occurred_at, received_at, competência explícita, payload schema/digest e referência de evidência. O envelope externo não transporta autoridade fiscal. Deduplicação de eventos por produtor/instalação/escopo/id; identidade semântica de documento/lote e hash de conteúdo; duplicata igual replay, divergente conflito e revisão. Não prometer exactly-once em rede: at-least-once + efeito lógico idempotente, reconciliação antes de retry de efeito incerto. Persistir cursor/checkpoint com a transação pertinente; preservar ordenação por entidade/versão, não assumir ordem global. Backfill e eventos compartilham dedupe sem reemitir documentos. Lotes de até 60 meses quando disponíveis: ingestão incremental XML NF-e/NFC-e/CT-e/NFS-e, EFD ICMS/IPI, EFD Contribuições e comprovantes; validar formato, origem, hash, limites e completude, registrar ausências. Reusar T15–T20 para revisão e dossiê. Marketplace: intermediador, devoluções, split e IDs como fatos, sem inferência fiscal.

## Segurança e operação TARGET

Credenciais por instalação, somente backend, referência ao vault/secret bindings e criptografia de envelopes quando necessária (Bling já tem AES-GCM com AAD por instalação/finalidade e CAS de refresh). Não migrar segredos em ERP-01; preservar revogação, rotação, consentimento, MFA/CSRF e S2S. Egress por provider/versão/instalação com allowlist, HTTPS/TLS válido, DNS/IP verificado/pinado, revalidação e redirecionamentos proibidos salvo política explícita. ERPs privados/on-premise não recebem exceção global a SSRF: canal autorizado e isolado, destino pré-aprovado e autenticação mTLS/credencial conforme contrato; avaliar em ERP-04, não abrir rede. Webhooks validam assinatura do corpo bruto quando prevista, janela/replay segundo contrato e identidade externa antes de persistir; para provedor sem assinatura, exigir alternativa documentada e reconsulta autenticada, sem ativar capacidade sem prova. Separar política de ingestão de autorização fiscal. Sem dados de cliente/segredo/XML integral em logs; métricas com cardinalidade controlada, trace por correlation_id, trilha de auditoria e retenção LGPD por classe. Filas limitadas, backpressure e fairness por instalação, quotas por provider e tenant, retry com jitter e limites, DLQ/revisão governada, pausa/revogação corta novas operações.

## Critérios internos de escala e aceite (TARGET proposto, a aferir em ERP-14)

Baseline inicial reproduzível: execução isolada, PostgreSQL real, fixture sintético determinístico, 4 vCPU/8 GiB ou registrar configuração efetiva, 10 tenants, 2 unidades por tenant e 2 perfis de provedor sintético; 20 partições ativas, uma instalação ativa por partição conforme restrição atual. 10 eventos/s agregados por 30 min (18 mil eventos), pico 50/s por 60 s; atraso de processamento reportado p50/p95/p99, CPU/RAM/locks/DB e fila. Meta: p95 aceitação durável interna <= 500 ms, p99 <= 2 s sob carga sustentada, sem contar espera de ERP/autoridade; p95 conclusão de processamento local <= 60 s com transportes simulados; drenar pico em <= 5 min; zero perda de evento confirmado, zero efeito duplicado, zero vazamento de escopo, zero mutação não autorizada. Injetar replay 10%, ordem invertida, 429/5xx/timeouts, crash após commit antes do ack e reinício concorrente; conferir checksum/contagem e reconciliação. Backfill separado: 60 competências sintéticas, paginação e lotes limitados, processar incrementalmente sem materializar todo histórico e com progresso retomável; medir memória e tempo, definir volume contratual no ERP-14 com dados do benchmark (não prometer SLA de cliente agora). Quotas/latência do provedor são restrições externas separadas. Backup/restore: recuperar evidências e checkpoints sem nova emissão; RPO/RTO medidos no ambiente de homologação, proposta operacional RPO <= 24h e RTO <= 4h a validar com o runbook e backups reais. SLO de disponibilidade proposto 99,9% mensal somente após observabilidade/produção e aprovação, não certificado. Todas as metas são critérios de engenharia sujeitos a revisão explícita, não medições ou disponibilidade comercial.

## Sequência, aceite e proteção

ERP-01 inventário/ADR/threat model e critérios; ERP-02 contrato/modelo; 03 registry; 04 auth; 05 mapping; 06 sync; 07 SDK/sandbox; 08 Bling; 09 Olist/Tiny; 10 Omie; 11 Conta Azul; 12A Odoo; 12B Protheus + WinThor; 12C B1 + S/4HANA; 16 exportador Domínio/Alterdata/Questor/Fortes; 13 Portal; 14 segurança/escala; 15 certificação. Cada predecessor certificado e merge autorizado. ERP-15 precede T23 e H01 conforme Master. T22 já certificada; nenhuma reabertura dos blocos fiscais. Sem mudanças de código funcional nesta etapa de design; a verificação executável é a regressão da suíte integral e a inspeção dos contratos/ativos no SHA da candidata. Não marcar ERP-01 entregue até revisão da matriz/ADR, CI, T2, autorização, merge e pós-merge. Não iniciar ERP-02 antes disso. Auditoria independente consolidada ao final V1 conforme decisão anterior. Não tratar disponibilidade de fontes ou credenciais externas como bloqueio do design e construção genérica; lacunas de contratos delimitam operação específica.


**Complemento normativo Olist v3 — 09/12/2026:** aplicar os critérios e lacunas OLIST-G01–G15 do [cronograma universal ERP](NFCORE_V1_UNIVERSAL_ERP_INTEGRATION_EXECUTION_SCHEDULE.md#complemento-normativo--olist-erp-api-v3-tiny-09122026). Preservar ordem, IDs, estados e gates; sem antecipar ERP-09, sem homologação presumida ou deploy. O normalizador legado não comprova compatibilidade v3; Core único e capacidades fail-closed.

**Continuidade 10/12/2026:** ERP-02 implementa a fronteira de fatos e projeção de resultado versionada, sem alterar as autoridades do ADR; [handoff ERP-02](NFCORE_ERP02_UNIVERSAL_CONTRACT_HANDOFF.md). Metas operacionais e contratos externos permanecem a validar, não são resultados medidos.
