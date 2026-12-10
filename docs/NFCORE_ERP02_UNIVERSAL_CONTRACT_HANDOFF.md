# ERP-02 — Contrato Universal de fatos e modelo canônico v1

**Estado:** IMPLEMENTED_NOT_CERTIFIED — implementação e testes de contrato escritos; CI integral, T2 efetiva, autorização de merge e pós-merge pendentes. Base main `ad0f3e1795d82595769dabb47f27a5f33011d028`; #673 e #674 integradas/certificadas, CI #3928/#3930, gov #3332/#3334. ERP-03 bloqueada. Escopo autorizado pelo proprietário: construir sequencialmente, postergar homologações externas, sem deploy.

## Current → Target e mapa de impacto

Bridge `contracts/v2` v2.0.0 (URLs /v1/), FiscalAccountBinding/ExecutionScope, Cnpj/Cpf, BrazilianJurisdiction, Product Packs, motor, preparação, emissão, inbox/outbox, arquivos e Bling permanecem intactos. ERP-02 é uma fronteira adicional de **fatos comerciais**, não API de emissão, não nova persistência, autenticação ou regra tributária. Não substitui as autoridades já certificadas.

| Artefato | Finalidade |
|---|---|
| contracts/erp/v1/manifest.json | Versão, direções, modos API/evento/lote e receipt de validação; sem anunciar endpoints inexistentes |
| contracts/erp/v1/schemas/erp-facts.schema.json | Schema público JSON Schema 2020-12, objetos fechados, 14 variantes de registro |
| src/kordena_fiscal/integrations/erp_contracts/erp-facts.schema.json | Cópia empacotada byte a byte; teste impede divergência |
| src/kordena_fiscal/integrations/erp_contract.py | ErpInstallationBinding, validate_erp_ingress, validate_erp_fiscal_result, canonical_erp_json, erp_facts_digest e receipt imutável |
| contracts/erp/v1/examples/wire-fixtures.json | 14 envelopes sintéticos; fatos Bling compatíveis com campos do normalizador existente e fonte heterogênea sintética, hashes fixos |
| tests/contracts/test_erp_universal_contract.py | Round-trip, schema/manifest/Bridge, testes focais positivos e negativos |
| pyproject.toml | Promove jsonschema já existente no dev para dependência runtime e empacota schema; sem instalar outra pilha de validação |

## Contrato e limites

- Entrada UTF-8 JSON <= 1 MiB; sem chaves duplicadas, floats, NaN, infinito, valores inteiros fora da faixa portável, Unicode inválido, controles, profundidade > 32, campos desconhecidos ou versões desconhecidas. Valores monetários BRL em centavos inteiros, quantidade/valor unitário em strings decimais com precisão explícita. Reconciliação comercial de linha (ROUND_HALF_UP), totais, ajuste de devolução e split; divergência é erro/revisão, não correção silenciosa.
- Instalação, empresa, filial, parceiro, produto, venda, compra, documento fiscal histórico, ajuste, pagamento, apuração declarada, artefato histórico e manifesto de lote são fatos **inbound**. Resultado fiscal canônico é **outbound** e é rejeitado no ingresso. CNPJ numérico/alfanumérico e CPF reutilizam domínio. NCM/CFOP são hints com evidência, jamais classificação decidida pelo adapter. Ingress não aceita credencial, grants, alíquota calculada, comando, URL de destino ou autorização.
- Escopo e correlação conferidos contra ExecutionScope fornecido pela autoridade canônica. A instalação fornecida pelo servidor fixa provider, product, versão, instalação, conta, empresa e filial; nunca construir binding a partir do envelope externo. Registry, auth, autorização e verificação de estado real são ERP-03/04; validação estrutural não é autenticação.
- Identidade semântica: SHA-256 de prefixo versionado + partição do escopo + provider/product/instalação/conta/empresa/filial + tipo/id/versão do registro. Independe do transporte e versão do protocolo. Chave de entrega separada (modo e ID evento/request ou lote+sequência). Fatos têm SHA-256 de JSON canônico de kind+facts; digest original da fonte é referência a bytes externos e não prova autenticidade. Mesmo ID semântico + digest diferente é conflito a persistir/rejeitar em ERP-06; não declarar deduplicação durável pronta. API/evento/lote usam a mesma validação; receipt validated_not_persisted não significa aceite durável. Ingress não cria documento_id.
- Lote: intervalo inclusivo de 1 a 60 competências; cada combinação competência/tipo esperado tem linha única available/partial/missing e contagem coerente, razão explícita para lacuna. Sete famílias (XML NF-e/NFC-e/CT-e/NFS-e, EFD ICMS/IPI, EFD Contribuições, comprovantes financeiros). Manifesto não prova completude de conteúdo, assinatura, titularidade de XML ou validade EFD, que dependem de ingestão, arquivo e validação existentes T15–T20/ERP-06. Cursor é referência não confiável, não checkpoint durável. CT-e histórico não implica emissão CT-e.
- Saída: documento canônico (NFe/NFCe/NFSe), status, resultado, arquivo e digest conferidos com referências fornecidas pelo projetor confiável, linhas de espelho cBenef/vICMSDeson/IBS/CBS/CST/cClassTrib e revisão quando aplicável. Não reconstituir tributo, emitir, cancelar, alterar estoque ou financeiro. O status é projeção, não prova de homologação. O projetor deve ler o arquivo canônico e validar autorização; nenhum endpoint para enviar resultado externo foi montado.
- Bridge permanece com preparação e document_id, autenticação/grants e idempotência atuais. O envelope não valida como requisição de emissão. Não alterar contratos/SDK existentes nem Bling. ERP-05 transforma, ERP-06 conecta APIs/eventos, inbox/outbox e persistência, ERP-07 harness de adapter, ERP-08 compatibilidade operacional Bling, ERP-09 Olist v3 pinado, demais fases conforme Master.

## Testes e aceite

Novos testes focais: 14 round-trips de fixtures, validação de schema espelhado e manifest/Bridge, Bling e fonte sintética, cada eixo de identidade, saída não autorizada no ingresso, divergência de documento/resultado/arquivo, chaves evento/API/lote e conflito/versão, dados ambíguos, precisão, injection, provenance, hashes, limites de wire, 420 células explícitas (60 meses x 7 famílias), ajustes e documentos históricos. Fixtures sintéticas não são provas de fornecedor. Não houve execução local desta suíte nem nova CI aprovada no momento da publicação; CI remota é a prova obrigatória. E2E do contrato é serialização/validação/round-trip, não jornada HTTP/DB/ERP real. Cobertura runtime de adapters, atomicidade durável, autenticação e homologação externas: NÃO COMPROVADO nesta etapa; executar nas fases correspondentes.

## Continuidade

Checklist e critérios: schema/manifest e testes no HEAD exato, Ruff/Mypy/pytest/CI integral, revisão interna, T2 fora do Draft, merge autorizado, árvore idêntica e CI pós-merge; só então ERP-02 DONE_CERTIFIED_INTERNAL e Master 24/51. Nenhum deploy. Registrar lacunas de fornecedor por capability, incluindo OLIST-G01–G15; não inventar endpoints nem layouts. Auditoria independente consolidada final. Próxima ERP-03: manifesto/registry de conectores, resolução explícita de versão e binding, reutilizar o contrato desta etapa sem criar nova autoridade de tenant.

## Correção CI #3931 — 10/12/2026

[CI #3931](https://github.com/faabio3131/nf-core-v001/actions/runs/48465677487) reprovou antes do Pytest: Mypy inferiu tuple[Any] no ramo event e rejeitou a tupla de duas partes no ramo batch (linha 430, assignment; 516 fontes, um erro). Causa raiz corrigida com anotação explícita tuple[str, ...] de delivery_parts. Algoritmo, chaves, schema, fixtures e asserções preservados. Ruff e gates anteriores passaram; governança #3335 e completude #1767 em Draft passaram. Nova CI integral no HEAD corrigido é obrigatória; nenhuma alegação de teste focal aprovado antes da sua execução.
