# ERP-05 — Motor universal de mapeamento e transformação

**Estado atual:** DONE_CERTIFIED_INTERNAL. #678 MERGED em main `88332a233073fb1066c8419b4dfa7acd0268a97e`; [CI pós-merge #3940](https://github.com/faabio3131/nf-core-v001/actions/runs/48701316002), gov #3344, CI pré-merge #3939, gov #3343 e T2 #1785 SUCCESS. 8.552 testes PASS/1 skip Python preexistente. Master 27/51 (52,94%), ERP 5/18. ERP-06 liberada e em execução. Sem deploy.

**Histórico da candidata:** Base main ERP-04 `0c2ef837e0a650344ba3a993e54ef52785a92d79`, #677 MERGED; [CI pós-merge #3938](https://github.com/faabio3131/nf-core-v001/actions/runs/48676367837) e [gov #3342](https://github.com/faabio3131/nf-core-v001/actions/runs/48676367862) SUCCESS. Master 26/51 (50,98%), ERP 4/18; ERP-05 autorizada, ERP-06 bloqueada. Production permanece `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`. Sem deploy.

## Contrato e fronteira

- [Motor](../src/kordena_fiscal/integrations/erp_mapping.py), perfil fechado `nfcore.erp-mapping/v1`, pin SHA-256 dos bytes aprovados por composição confiável, manifesto e contrato fonte, provider/product/version, operação, referência e revisão da configuração existente; sem novo cadastro ou autoridade.
- Reutilizar resolução do ERP-03, quatro eixos/instalação e validador ERP-02; não promover referência Bling a executor. Apenas homologation, sem despacho externo, credenciais, persistência ou efeito fiscal. Flag do sandbox existente obrigatória para validação. Metadados de entrega e observação vêm da composição confiável; não de campos arbitrários da fonte.
- Regras estruturais explícitas para objetos/listas, cópia escalar e listas escalares, identificador inteiro/texto, decimal vírgula/ponto, unidade monetária menor exata, competência MM/AAAA e instante com offset explícito, BRL. Sem float, defaults, arredondamento, conversão cambial ou fórmula. ERP-02 verifica os fatos comerciais, sem recomputar valores para suprir ausência.
- Campos de classificação e evidência apenas copiados, nunca inferidos; CST/CSOSN, alíquotas, fórmulas, arredondamento fiscal e espelho fiscal de saída não são admitidos no mapping. Core fiscal permanece autoridade única.
- Round-trip canônico obrigatório: reconstrução inversa do JSON original, preservando valores, tipos, ordem das listas, representação decimal e campos presentes. Chaves adicionais, campos perdidos ou incompatibilidades produzem revisão redigida sem envelope validado; hash dos bytes originais separado do hash canônico (não promete reconstituir whitespace).
- Proveniência: ID/revisão/digest do mapping, manifesto, contrato, configuração, identidade completa e digests fonte/fatos. Revalidar resolução antes/depois da validação; inversão de auditoria revalida envelope, escopo e proveniência. Não constitui assinatura, armazenamento ou autorização persistente.

## Provas e limites

[Fixtures](../contracts/erp/v1/examples/mapping-fixtures.json) de dois ERPs sintéticos heterogêneos: compra em estruturas aninhadas distintas, preservando os mesmos fatos e segregando identidade. [Testes](../tests/contracts/test_erp_mapping.py) escritos para precisão, data/moeda, ausência/drift, round-trip, evidências fiscais, adulteração de perfil/proveniência, escopo, instalação revogada, sandbox desativado, JSON duplicado/inválido e limites.

O perfil é fornecido por composição confiável; seleção persistente de mapping, aprovação de revisão pelo Portal, armazenamento de evidências, retry e ingestão real pertencem às etapas próprias. Não declarar compatibilidade com fornecedores reais. Nenhum teste local certificado: a chamada do Desktop Commander não retornou evidência recuperável. CI oficial integral no SHA da PR, revisão dos logs, T2 efetiva, autorização específica de merge e CI pós-merge concluídas. OLIST-G01–G15 preservadas, 18 etapas ERP/51 internas/59 IDs históricos, ERP-16 antes da ERP-13, ERP-15 antes de T23. Auditoria independente consolidada ao final da V1. Não antecipar ERP-06.
