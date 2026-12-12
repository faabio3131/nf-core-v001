# ERP-07 — SDK e sandbox de certificação

**CURRENT — IN_PROGRESS.** Base certificada ERP-06: PR #679 MERGED em `5e830f0e1f8d26defd2782eee2982fa143fd5523`, CI #3972 e gov #3376 SUCCESS (8.603 PASS; 1 skip preexistente). Master 28/51 (54,90%), ERP 6/18. Proprietário autorizou iniciar ERP-07. ERP-08 bloqueada.

## Escopo e mapa de impacto

- Reutilizar o contrato ERP-02, registry ERP-03, autoridade de configuração/credenciais ERP-04, mapping ERP-05 e ingressos/UoW/worker ERP-06.
- SDK offline para produzir candidato declarativo e seu digest; o registry existente continua autoridade de resolução exata e validação dos pins. Candidato não equivale a autorização.
- Compatibilidade estrutural explícita: identidade provider/product, nova versão, pin da fonte, profile/schema, operações, protocolo, capacidade, modo de entrega e conjunto de fatos. Alteração incompatível exige revisão; relatório não é certificação.
- Fixture versionada em contracts/erp/v1/examples/sdk-certification-fixtures.json; referência Bling v3 existente e pin oficial preservados, sem execução do conector.
- Testes de referência escritos: novo ERP sintético, duas versões, pull assinado, HTTP/webhook, replay semântico cruzando versões, rejeição da versão antiga, conflitos, isolamento, revogação, review worker, SQLite e PostgreSQL real.
- Áreas protegidas: TaxRuleEngine, regras fiscais, produção, schemas/migrations, autenticação/RBAC, autoridade de tenant/unidade, Bling runtime e integrações reais. Sem novos endpoints, banco, instalação produtiva, credencial ou efeito fiscal.

## Critérios de aceite e pendências

| Critério | Estado |
|---|---|
| SDK de manifesto e registro declarativo | Implementação inicial |
| Compatibilidade estrutural versionada | Implementação inicial |
| Fixture versionada e referência Bling | Escritas |
| Jornada pull/webhook/upgrade, SQLite/PostgreSQL | Testes escritos; não comprovados |
| Templates de integração completos e instruções reproduzíveis | Pendente |
| Integração de mapping/credenciais e transporte simulado reutilizável, cobertura negativa e evidências de referência | Pendente |
| Certificação da nova versão sem alterações no TaxRuleEngine | Pendente de diff e testes |
| CI integral, governança, T2 efetiva, autorização específica e pós-merge | Pendente |

A certificação interna de ERP-07 não prova compatibilidade comercial de fornecedor. Bling permanece reference_only até ERP-08. Sem transporte de rede real, credencial, homologação ou deploy. Preservar OLIST-G01–G15, 51 entregas internas, 18 ERP, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, N2 SALES e production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`. Não antecipar ERP-08.
