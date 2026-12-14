# ERP-13 — Central de integrações

14/12/2026 · feat/nfcore-erp13-integration-center · base 2283efa8deaa3c422684f41bc5df1c3cc4349324 · IMPLEMENTED_NOT_CERTIFIED

## Escopo

Acessar Plataforma → Integrações com integration.manage e unidade autorizada. O catálogo GET /v1/portal/integrations/catalog consulta os oito registros de sandbox e os quatro perfis de arquivo da ERP-16. Lista somente produto, versão, tipo e capacidades. Não infere conexão, autorização de credenciais ou acesso à produção. Na falta de manifesto válido, manter o catálogo indisponível.

A superfície operacional existente do Bling cobre cadastro de vínculo, instalação, OAuth com cofre do servidor, estado, revisão e alteração dos IDs de retorno com revisão esperada, captura, recuperação para revisão, fila, alertas e reprocessamento autorizado. Status e revisão são lidos da mesma linha no escopo fiscal. A troca de instalação invalida leituras anteriores. Histórico paginado da outbox com limite de 25 por página. A seleção de produção não abre esta central operacional. Operações continuam condicionadas às autoridades de backend, inclusive document.issue e CSRF onde aplicáveis.

## Limites e continuidade

Conectores de sandbox permanecem consultivos no Portal. Sem instalação real, sincronização externa ou replay para esses contratos. Os modelos contábeis continuam dependentes dos exemplares aprovados. Não publicar segredos nem materializar payloads na UI. Homologação externa, ERP-14, certificação global, emissão e deploy fora da PR. Para reverter, retirar a mudança da aplicação pelo fluxo de PR, preservando os vínculos e filas existentes. Nenhuma migration.

## Verificação

Executar pytest tests/test_erp13_center.py tests/test_bling_b*.py, Ruff, Mypy, lint, typecheck, testes e build do Portal. Playwright em erp13_center, bling_activation e bling_review cobre 390 e 1280 px, troca de instalação, revisão, histórico e recuperação com respostas controladas. Testes de API usam sessão real e SQLite. Conferir CI, governança e T2 no HEAD e obter autorização de merge antes de certificar a main.
