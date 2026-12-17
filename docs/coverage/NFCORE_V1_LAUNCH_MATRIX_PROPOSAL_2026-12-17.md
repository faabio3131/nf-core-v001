# Matriz de lançamento NFCore V1 — aprovada em 17/12/2026

> **Estado:** MATRIZ APROVADA PELO PROPRIETÁRIO em 17/12/2026 (Master v4.2, entrega D2 / NFV1-P07-T01), com as decisões da seção 5. Documento não é autoridade de runtime e não promove nenhuma célula. A autoridade de execução continua sendo `src/kordena_fiscal/control_plane/capability.py` e o binding real por emissor. A aprovação define o escopo comercial; não substitui R1–R3 nem a homologação H01 de cada célula.

## 1. Regra de leitura

- **Lançamento comercial** é o conjunto de células que já têm transporte implementado no código atual (main `10330c57b6c79394facbc438c8f7e11c73cfd436`) e que podem ser vendidas depois de R1, R2, R3 e da homologação H01 da própria célula.
- **Expansão nacional** é tudo o que depende de engenharia nova ou de contrato municipal ainda não comprovado. Não bloqueia o lançamento comercial e não é vendido até ser construído, certificado e homologado.
- Toda célula fiscal segue em `HOMOLOGATION` até H01. Nenhuma célula desta proposta autoriza emissão em produção fiscal; a virada fiscal real é H06.
- Implementação existente não equivale a homologação comprovada. Ausência de documento não equivale a ausência de implementação.

## 2. Fontes

- `docs/audit/NFCORE_CURRENT_RECONCILIATION_59_TASKS_42_MUNICIPALITIES_2026-11-19.md` (seção 3, SP-22 + MG-20 + Cajamar).
- `docs/coverage/NFCORE_SP22_OPERATION_READINESS_2026-11-12.json` (snapshot histórico; `is_runtime_authority=false`).
- `docs/coverage/NFCORE_MG_W1_MUNICIPAL_CELLS_2026-11-11.json`.
- `src/kordena_fiscal/gateway/municipal_sp_routing.py`, `src/kordena_fiscal/gateway/mg_nfse_channel_guard.py`, `src/kordena_fiscal/gateway/nfse_nacional_homologation.py`.
- Caminhos Python relativos a `src/kordena_fiscal/`. Ambientes municipais em `runtime/` (Barueri, Guarulhos GISS, Jundiaí GISS, Santana de Parnaíba Simpliss, Osasco RTC, Cajamar GeisWeb, Extrema WebISS).
- Matrizes `docs/V2_15_NFSE_HOMOLOGATION_MATRIX.md`, `docs/V2_15_NFE_HOMOLOGATION_MATRIX.md`, `docs/V2_15_NFCE_HOMOLOGATION_MATRIX.md`.

## 3. Lançamento comercial (proposta)

| Bloco | Célula | Transporte no código | Estado para venda | Condição de venda |
|---|---|---|---|---|
| L1 | NFS-e Nacional (SEFIN/ADN) para MEI e ME/EPP do Simples elegíveis, competência a partir de 01/11/2026, nos municípios SP-22 e MG-20 roteados ao Nacional | `gateway/nfse_nacional_homologation.py`, `gateway/municipal_sp_routing.py`, `gateway/mg_nfse_channel_guard.py` | IMPLEMENTADO, não homologado | R1–R3 + H01 por emissor |
| L2 | NFS-e municipal Barueri (próprio) | `runtime/barueri_environment.py` | IMPLEMENTADO, não homologado | PDF municipal e recuperação de evento conferidos na H01 |
| L2 | NFS-e municipal Guarulhos (GISS v2) | `runtime/guarulhos_giss_operational_composition.py` | IMPLEMENTADO, não homologado | idem |
| L2 | NFS-e municipal Jundiaí (GISS v2) | `runtime/jundiai_environment.py` | IMPLEMENTADO, não homologado | idem |
| L2 | NFS-e municipal Santana de Parnaíba (Simpliss) | `runtime/santana_environment.py` | IMPLEMENTADO, não homologado | contrato municipal e resultado incerto na H01 |
| L2 | NFS-e municipal Osasco (RTC) | `runtime/osasco_environment.py` | IMPLEMENTADO, não homologado | PDF municipal na H01 |
| L2 | NFS-e municipal Cajamar (GeisWeb) | `runtime/cajamar_environment.py` | IMPLEMENTADO, não homologado | incluída na matriz inicial **condicionada à homologação das operações efetivamente disponibilizadas** (emissão, consulta de lote/nota, cancelamento, XML). Limitações explícitas: **sem substituição** (GAP-CAJ-02) e **sem PDF municipal oficial** (GAP-CAJ-03); confirmação final de cancelamento incerto depende de contrato autenticado (GAP-CAJ-01). As três lacunas permanecem no cronograma (seção 4.1) |
| L2 | NFS-e municipal Extrema (WebISS RTC) | `gateway/webiss_extrema_canonical.py`, `runtime/extrema_webiss_environment.py` | IMPLEMENTADO, não homologado | impressão municipal e resultado incerto na H01 |
| L3 | NF-e modelo 55, SEFAZ-SP | `gateway/nfe_sp_homologation.py`, `gateway/nfe_sp_operations_homologation.py`, `signing/nfe_xmldsig.py` | IMPLEMENTADO PARCIALMENTE (snapshot 12/11) | escopo exato de operações a confirmar na H01 |
| L4 | Produtos internos da Master (Central de Economia Fiscal T01–T22, Folha/DP T23–T33, Hub ERP-01–18) | Portal e APIs atuais | DONE_CERTIFIED_INTERNAL | sem efeito fiscal externo; integrações externas reais seguem os gates H01–H06 |

## 4. Expansão nacional (fora do lançamento)

| Item | Motivo | Bloco da Master v4.2 |
|---|---|---|
| São Paulo capital por canal próprio (Nota Paulistana) | só existe envelope de teste; sem transporte operacional na factory | Expansão (engenharia nova) |
| Regime normal e competências anteriores fora do Nacional nos municípios sem driver próprio (Campinas, Sorocaba, Santos, São Caetano do Sul, Suzano, Itapevi, Jandira, Mairiporã, Arujá, Valinhos, Itu, Monte Mor, Guarujá, São Vicente e MG sem driver) | o guard bloqueia; driver municipal não identificado | Expansão |
| Matrizes tributárias de Belo Horizonte e Betim por regime/serviço/competência | política local por regime ainda não fechada | Expansão |
| PDF municipal oficial onde o município não usa DANFSe nacional | contrato de impressão não comprovado | Expansão |
| NFC-e modelo 65 completa e contingência offline/EPEC | snapshot 12/11 registra NFC-e não completa | **Expansão — prioridade 1 após o lançamento comercial** (decisão de 17/12/2026). A implementação NFC-e existente é preservada integralmente; nada é removido nem reescrito |
| Demais UFs para NF-e/NFC-e e demais municípios do país | fora do escopo V1 | Expansão |

### 4.1 Lacunas mantidas no cronograma

| Lacuna | Célula | Estado | Onde fica na Master v4.2 |
|---|---|---|---|
| GAP-CAJ-01 — confirmação final de cancelamento incerto | Cajamar | intent durável e ConsultaNfse conectados; falta contrato/prova autenticada | H01 de Cajamar; engenharia adicional só com contrato comprovado |
| GAP-CAJ-02 — substituição | Cajamar | revisão humana arquivada, sem simular substituição | Expansão (engenharia quando o formato municipal for comprovado) |
| GAP-CAJ-03 — PDF municipal oficial | Cajamar | indisponibilidade em homologação documentada no Portal; PDF não fabricado | Expansão (junto do item "PDF municipal oficial") |

### 4.2 Santos, Salto e Louveira — cobertura nacional preservada

As três cidades continuam no cronograma de cobertura nacional com os avanços existentes. Nada foi removido ou rebaixado.

| Município | IBGE | Avanço existente (preservado) | Onde fica na Master v4.2 |
|---|---|---|---|
| Santos | 3548500 | NFS-e Nacional para MEI e ME/EPP elegíveis pelo roteamento SP-22 (`gateway/municipal_sp_routing.py`, `tests/test_municipal_sp_routing_r16.py`); canal municipal Ginfes sem driver próprio | Lançamento em L1 (Nacional); regime normal e competências anteriores na Expansão |
| Salto | 3545209 | Município exclusivo do Emissor Nacional. Ciclo pelo Portal com binding durável, DPS 1.01 assinada, consulta e recuperação sem segundo POST, cancelamento 101101, reconciliação de cancelamento incerto e substituição (`docs/municipal/SALTO_NFSE_NACIONAL_2026.md`, `tests/web/test_native_nfse_preparation_http.py`) | Lançamento em L1 (Nacional); certificação individual do ciclo e decreto municipal na H01 |
| Louveira | 3527306 | Emissor Nacional para PJ/CNPJ com guarda do prazo municipal de cancelamento lido de `dhProc` (`compliance/louveira_national_legal.py`, `tests/compliance/test_louveira_national_legal.py`, `docs/municipal/LOUVEIRA_NFSE_NACIONAL_2026.md`) | Lançamento em L1 (Nacional, PJ); canal municipal de pessoa física (NFe-Cidades, issue #509) na Expansão |

## 5. Decisões do proprietário (17/12/2026)

1. **NFC-e completa:** fica na expansão nacional, como prioridade depois do lançamento comercial. A implementação existente é preservada integralmente. Consequência: o item E2 do R1 não é acionado.
2. **Cajamar:** entra na matriz inicial, condicionado à homologação das operações efetivamente disponibilizadas, com as limitações de substituição e PDF municipal registradas e mantidas no cronograma (seção 4.1).
3. **Santos, Salto e Louveira:** preservados no cronograma de cobertura nacional, com os avanços existentes (seção 4.2).
4. **L1–L4:** escopo do lançamento comercial conforme a seção 3.

## 6. O que esta proposta não faz

Não altera código, `control_plane/capability.py`, flags, bindings, ambiente fiscal, produção ou Contabo. Não transmite documento fiscal. Não declara homologação.
