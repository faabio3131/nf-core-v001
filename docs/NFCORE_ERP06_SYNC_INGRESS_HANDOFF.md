# ERP-06 — Ingressos e sincronização bidirecional

**Estado:** CANDIDATE_UNCERTIFIED — implementação genérica em sandbox, testes escritos; certificação integral pendente. Base main `88332a233073fb1066c8419b4dfa7acd0268a97e`, #678 MERGED, [CI pós-merge #3940](https://github.com/faabio3131/nf-core-v001/actions/runs/48701316002) e gov #3344 SUCCESS (8.552 PASS). Master 27/51 (52,94%), ERP 5/18. ERP-06 autorizada e única frente ativa; ERP-07 bloqueada. Sem deploy.

## Matriz de implementação e prova

| Critério | Implementação | Prova escrita / limite |
| --- | --- | --- |
| Identidade e auth | erp_ingress.py + runtime/erp_sandbox_ingress.py: ERP-03, scope resolvido no servidor, HMAC WebhookSecurity existente, assinatura do corpo bruto e janela, rejeição de escopo, quota por instalação, 1 MiB | HTTP FastAPI opt-in, replay, assinatura, tamanho, revogação, modo, 401/413/422/429; nenhum mount padrão |
| ERP-05 | receive_mapped autentica pacote de origem e metadados, pin de mapping, inversão e ERP-02, proveniência na entrega; falha gera registro redigido, sem fato válido | mapping sintético e origem alterada; não persistir valores em erro |
| Dedupe | Inbox existente: entrega, fato semântico, marcador de evidência histórica. Outbox de revisão único, tudo no UoW existente | evento/API/lote, reinício, conflito, rollback |
| Pull/push e cursor | receive_page e erp_pull.py: página assinada, 100 registros e 1 MiB, checkpoint atômico, sequência contígua, cursor opaco, prevenção de fork/ciclo, retomada por predecessor persistido e resposta vinculada à requisição | pull sintético, página alterada, lacuna, rollback, terminal, replay; modo real depende de contrato |
| Versões e conflitos | versões externas opacas e imutáveis, mesma versão divergente gera conflito, não inferir ordem nem substituir snapshot ou emitir | versão nova distinta, replay e conflito; revisão governada obrigatória |
| Arquivos históricos | evidência canônica existente, grant da autoridade de histórico vinculado a emissor/competência/tipo/referência, tamanho, MIME e SHA-256 conferidos na transação; mesmo arquivo com novo ID bloqueado para reconciliação | EFD sintético arquivado, lote/evento e prova inválida; ERP-02 valida manifesto/cobertura declarada e não infere completude |
| Worker | erp_review_worker.py: DurableFiscalOutboxWorker, seleção por escopo/operação, lease/attempt fence, CAS do inbox, referência REVIEW_REQUIRED, retry e DLQ existentes | falha entre commit e ack, restart, revogação, limite, DLQ; não aprova documento |
| Espelho fiscal | erp_mirror.py: capability fiscal_result.mirror distinta de facts.validation; seleção e grant exatos; projeção Core arquivada, evidência real por referência e hash, allowlist de cBenef, vICMSDeson, IBS/CBS, referência de revisão quando aceita; outbox existente, leitura antes de publish-once, confirmação por digest | perda de ack, conflito de destino, campo não aceito, prova inválida, revogação; nenhum cálculo/efeito fiscal novo |
| Persistência | SQLite e PostgreSQL UoW, inbox/outbox/archive/lease existentes, sem migration | jornadas de página/review e mirror com PostgreSQL real no ambiente CI; testes escritos |
| Provas e segurança | schema de manifesto estendido aditivamente e cópias idênticas, capability fechada, habilitação sandbox explícita | nenhum fato ingressa pela operação outbound; produção vedada; CI integral pendente |

## Limites explícitos (não antecipar ERP-07 e adaptadores)

O sandbox usa transportes in-process declarados e assinatura sintética. REST/SOAP/GraphQL/arquivos e formatos de cada provedor só são ativáveis após a etapa correspondente e verificação do contrato/egress/credenciais; não há URL, destino ou implementação de fornecedor inferidos. O limiter é referência por instalação em processo, não quota distribuída. A autoridade histórica deve provir do importador/revisor canônico (T15–T20); o grant não substitui a validação dos arquivos e cobertura. A projeção e referência T13 exigem origem canônica autorizada; a prova escrita aqui usa arquivo e referência sintéticos, não comprova wiring de T13 com provedor real. A composição das portas e rotas está isolada, não montada na API de produção. Nenhum transporte real, operação fiscal externa, integração comercial, autoridade de credencial nova, ou homologação demonstrados. As lacunas por provedor permanecem fail-closed.

## Evidência e gates

- Fundação: [CI #3941](https://github.com/faabio3131/nf-core-v001/actions/runs/48707369357) SUCCESS, gov #3345, 8.404 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK (8.567 PASS).
- Ampliação: CI #3952 reprovou no Ruff exclusivamente por dois imports e uma linha longa; corrigidos sem flexibilizar checks. Testes adicionais escritos; não atribuir os PASS da fundação a novo SHA.
- E2E completo no novo SHA: **NÃO COMPROVADO** até a nova CI e revisão dos logs. Não liberar merge por PASS parcial.
- Antes de encerrar: confirmar todos os critérios internos (incluindo composição efetiva das autoridades e provas E2E); corrigir lacunas, CI integral no HEAD exato, governança, T2 efetiva, autorização específica, CI pós-merge e Master 28/51 somente após certificação.

Preservar OLIST-G01–G15, 18 etapas ERP, 51 internas, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 N2 SALES. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Sem deploy, antecipação ERP-07 ou promoção do XLSX.
