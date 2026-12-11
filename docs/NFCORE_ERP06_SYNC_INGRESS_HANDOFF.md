# ERP-06 — Ingressos e sincronização bidirecional

**Estado:** IN_PROGRESS — fundação durável de ingressos implementada, testes escritos, ainda não certificados. Base main `88332a233073fb1066c8419b4dfa7acd0268a97e`, #678 MERGED, [CI pós-merge #3940](https://github.com/faabio3131/nf-core-v001/actions/runs/48701316002) e gov #3344 SUCCESS (8.552 PASS). Master 27/51 (52,94%), ERP 5/18. ERP-06 autorizada; ERP-07 bloqueada. Sem deploy.

## Implementação desta frente

- `integrations/erp_ingress.py`: resolução da instalação pelo ERP-03, sandbox homologation, limites de tamanho, porta de autoridade de assinatura vinculada à seleção, verificação HMAC/janela pelo WebhookSecurity existente, quota de referência por identidade de instalação, validação do contrato ERP-02.
- Duas identidades distintas no **mesmo** inbox existente: entrega e fato semântico. O registro de entrega mantém envelope validado e SHA-256 dos bytes recebidos; o semântico preserva fatos, versão externa, competência, instante e identidade. Correlação persistida estável por chave para dedupe; entrega mantém correlação original no envelope.
- Uma transação UoW: registro da entrega, registro semântico, outbox de revisão de fatos. Replay não cria outra revisão; conflito de identidade/conteúdo falha fechado e a transação reverte. O outbox ainda não possui dispatcher ERP-06 registrado. Não habilitar ingestão em produção nem emitir por evento.
- `tests/contracts/test_erp_ingress.py`: fixture sintética, SQLite existente, replay API/event/batch e restart, conflito/rollback, isolamento, assinatura, limites, versão e revogação. Execução CI ainda pendente; não declarar PASS.

## Escopo pendente do bloco (não antecipar ERP-07)

Composição segura das portas com autenticação governada real e rotas API/webhook de sandbox, integração do ERP-05 sobre bytes de origem autenticados, transportes permitidos por contrato/egress, paginação/cursor e checkpoint atômico, ordenação/versionamento/reconciliação, limites por provedor e partição, worker de revisão com retry/DLQ e fencing, retorno do espelho fiscal somente com projeção arquivada validada e capacidade explícita, histórico e lacunas, PostgreSQL e E2E de recuperação completos. O protocolo de assinatura sintético não prova protocolo de Bling/Olist ou outro provedor. O limiter atual é referência em processo; não declarar quota distribuída. Nenhum transporte real, operação fiscal externa ou integração comercial comprovada.

Gate comum: conclusão de todo DoD oficial, CI integral no HEAD exato, governança, T2 efetiva, autorização específica e CI pós-merge. Auditoria independente consolidada final. Preservar OLIST-G01–G15, 18 etapas ERP, 51 internas, 59 IDs históricos; ERP-16 antes ERP-13 e T23 após ERP-15. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada.
