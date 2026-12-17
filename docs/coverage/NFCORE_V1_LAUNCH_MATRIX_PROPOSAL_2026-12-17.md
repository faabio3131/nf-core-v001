# PROPOSTA — Matriz de lançamento NFCore V1 — 17/12/2026

> **Estado:** PROPOSTA R0 (Master v4.2, entrega D2 / NFV1-P07-T01). Documento não é autoridade de runtime e não promove nenhuma célula. A autoridade de execução continua sendo `src/kordena_fiscal/control_plane/capability.py` e o binding real por emissor. Aprovação do proprietário pendente.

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
| L2 | NFS-e municipal Cajamar (GeisWeb) | `runtime/cajamar_environment.py` | IMPLEMENTADO, não homologado | vender sem substituição e sem PDF municipal até fechar GAP-CAJ-01/02/03 |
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
| NFC-e modelo 65 completa e contingência offline/EPEC | snapshot 12/11 registra NFC-e não completa | Expansão (ou E2 do R1, se o proprietário incluir NFC-e no lançamento) |
| Demais UFs para NF-e/NFC-e e demais municípios do país | fora do escopo V1 | Expansão |

## 5. Decisões do proprietário pedidas por esta proposta

1. Confirmar L1–L4 como o escopo do lançamento comercial.
2. Confirmar se NFC-e entra no lançamento. Se entrar, a engenharia vira E2 obrigatória no R1; se não entrar, permanece na expansão.
3. Confirmar que Cajamar entra sem substituição e sem PDF municipal.

## 6. O que esta proposta não faz

Não altera código, `control_plane/capability.py`, flags, bindings, ambiente fiscal, produção ou Contabo. Não transmite documento fiscal. Não declara homologação.
