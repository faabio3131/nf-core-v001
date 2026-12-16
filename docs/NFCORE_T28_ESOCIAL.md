# T28 — Motor eSocial (XSD + Sandbox)

15/12/2026 — IN_PROGRESS, primeira fatia de código. Base #698 integrada e CI pós-merge #4065 aprovada. Master 45/51, ERP 18/18.

Escopo literal: S-1000, S-1010, S-1020, S-2200, S-2206, S-2230, S-2299, S-1200, S-1210 e S-1299 (dez eventos). Reutilizar DP/folha T23–T27, autoridade existente de empresa/unidade/ambiente, XML, cofre A1 e filas. Nenhuma transmissão real.

## Primeira fatia

- Catálogo dos dez eventos e carregamento offline de arquivo ZIP XSD com SHA-256 aprovado pela composição.
- Reutilização de SchemaResource, SchemaSet e XmlSchemaValidator; limite de tamanho e rejeição de dependências não contidas no pacote.
- Validação do evento, ambiente restrito e identificação do empregador comparada com a referência resolvida pelo servidor. Não equivale a RBAC ou autorização de envio.
- Testes com XSDs estritamente sintéticos escritos; CI própria obrigatória. Nenhum PASS de teste novo declarado.

Fonte: https://www.gov.br/esocial/pt-br/documentacao-tecnica/ (S-1.3 NT 08/2026, pacote de 14/12/2026). O ZIP oficial não pôde ser baixado no ambiente de execução; digest real não conhecido. Não usar o fixture sintético como schema oficial. Fixar e revisar o ZIP oficial antes da composição operacional; versão de 18/01/2027 não antecipada.

## Gates ainda abertos

1. Importar e conferir o ZIP oficial, dependências e manifesto, compilar os dez schemas.
2. Projeções determinísticas do DP/folha, dados faltantes e regras de precedência/retificação; sem inventar CPF ou fatos fiscais.
3. XMLDSig conforme protocolo oficial, identidade A1 governada pelo cofre existente, verificação e XSD após assinatura.
4. Fila persistente com isolamento, idempotência, auditoria, reenvio e resposta simulada; integrar Portal/HTTP/RBAC.
5. Testes dos dez eventos contra XSD oficial, jornadas positivas e negativas, PostgreSQL, E2E, CI integral, governança, T2 efetiva e revisão. Atualizar Master XLSX.
6. Merge somente com autorização específica e pós-merge aprovado; T29/H01 bloqueadas.

Sem deploy, certificado real, envio, efeito fiscal ou homologação externa. Auditoria independente integral no fechamento V1.
