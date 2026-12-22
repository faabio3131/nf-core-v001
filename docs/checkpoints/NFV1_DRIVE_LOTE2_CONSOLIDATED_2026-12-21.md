# NFCore NAT — Lote 2 consolidado (ES/RJ/PR/SC/RS)
Data-base 2026-12-21. Base: dce68a904759ba8e0ea3a850970bb97f02054afd (merge #728).

## Current → target
Reconciliar 80 polos das duas ondas com os relatórios estaduais do Google Drive, mantendo os 298 IBGE, 27 UFs e 38 grupos. Escopo exclusivamente documental. Nenhuma autoridade de runtime.

## Resultado
- 80 municípios (16 por UF, 6 Onda 1 + 10 Onda 2) e 5 pastas estaduais comuns consultadas; 20 relatórios nativos lidos.
- 78 pastas municipais e 5 estaduais comuns sem arquivos diretos visíveis; sem erro/paginação na listagem. Não concluir que são vazias: podem existir atalhos, problemas de visibilidade ou somente relatórios centrais.
- 3 originais visíveis: Ponta Grossa (WSDL) e Santa Maria (2 manuais), correspondentes por nome e IBGE ao manifesto anterior, sem nova revalidação de bytes.
- 70 municípios mantêm docs_audited; 10 ES Onda 2 mantêm docs_ready_audit_pending. Nenhum município recém-encerrado. Solicitações e respostas externas não são presumidas concluídas por auditoria de relatórios.
- 11 evidências residuais discriminadas nominalmente, quatro originais materializados com SHA-256 recalculado (2 XML técnicos e 2 PDFs). WSDL de Belo Horizonte não pertence a Jundiaí. Manual Extrema: nome v5.0, capa conforme auditoria anterior v5.2.
- 7 originais do pacote de faltantes BR ainda não materializados: download inline do ZIP falhou por transporte em duas tentativas; hashes da auditoria anterior registrados, não revalidados. Incluem 4 WSDLs estaduais PR, 2 NTs nacionais e comunicado de Campo Grande (referência compartilhada com Lote 3).
- HTML inválido de RTC excluído da ingestão, fonte Drive não apagada; 10 XSDs 1.02 já existentes preservados. Amostra XML excluída.

## Gates e continuidade
CI pós-merge #4179 PASS; PR #728 CI #4178, governança #3576 e T2 efetiva #2088 PASS. Merge #728 confirmado em dce68a904759ba8e0ea3a850970bb97f02054afd.
Validação JavaScript dos dados contra catálogo CURRENT: PASS (80 únicos, 16/UF, ondas, 3 ocorrências, 20 relatórios, 11 residuais, SHA-256 local dos quatro originais). Executor de shell indisponível; Pytest local não executado. Teste de regressão documental incluído para CI. 
Lote 2 permanece Draft até incorporar sete originais e revisar os bloqueios externos; não há certificação de fechamento integral desta candidata. Nenhum deploy, homologação real, ativação, mudança runtime ou monitoramento automático.
