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
- 7 originais restantes recuperados por referência autenticada do Drive; SHA-256 do ZIP e de cada arquivo coincide com a auditoria anterior. Os 11/11 originais estão materializados: 4 WSDLs estaduais PR (NF-e/NFC-e, produção/homologação), 2 NTs nacionais e comunicado oficial de Campo Grande (referência compartilhada com Lote 3), além dos quatro originais do incremento anterior. WSDLs XML bem formados, sem DTD; PDFs legíveis, não criptografados, 4/14/95 páginas. Triagem textual sem CPF formatado, chaves privadas ou atribuições óbvias de segredo; nenhum material de acesso foi incluído.
- HTML inválido de RTC excluído da ingestão, fonte Drive não apagada; 10 XSDs 1.02 já existentes preservados. Amostra XML excluída.

## Gates e continuidade
CI pós-merge #4179 PASS; PR #728 CI #4178, governança #3576 e T2 efetiva #2088 PASS. Merge #728 confirmado em dce68a904759ba8e0ea3a850970bb97f02054afd.
CI #4181 pós-merge #728 e CI #4182 da candidata inicial #730 PASS; governança #3580 e completude em Draft #2089 PASS para HEAD 32af7f6989a485bfb212be6114a60662ad039c97. A main avançou independentemente pela #729 para 905ad09d25f202728c472d84163d570b53b925e0; o catálogo de cobertura permanece compatível.
Teste de regressão reforçado: falha comprovada com 4/11 originais; duas funções de teste executadas diretamente em Python isolado contra o catálogo CURRENT e originais recuperados, ambas PASS. SHA-256 e tamanho dos 11 conferidos; hashes Git coincidem com blobs publicados. Pytest integral local não executado (dependências indisponíveis).
Candidata documental completa quanto às 11 evidências residuais, sem promoção de município. Certificação final (22/12/2026): PR #730 integrada em `5ca114115771cc7a3abf89eb86e1faf4fffc41cf`, HEAD `88a7d6eed12f4484da6dfce91fdba8900be91f7c`, árvore idêntica; CI #4187, governança #3585, T2 efetiva #2097, pós-merge #4189 e governança #3587 PASS. Lote 2 certificado exclusivamente no escopo documental. [Cronograma nacional](../coverage/NFCORE_NATIONAL_DOCUMENTARY_EXECUTION_SCHEDULE_2026-12-22.md). Nenhum deploy, homologação real, ativação, mudança runtime ou monitoramento automático.
