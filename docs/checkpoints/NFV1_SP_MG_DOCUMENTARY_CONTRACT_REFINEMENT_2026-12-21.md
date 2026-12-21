# NFCore NAT — SP/MG, refinamento documental de contratos (21/12/2026)

## Base certificada
- PR #715 integrada na main `0d67f05e1a85b6cd8358089375badcf2cae7b60b`; HEAD candidato `aff98b044be932961ff1d1cc89499b8315bcbaf1`, árvore idêntica `1c54ff0a4f72ef9cd7f9b096980e64bb3ac11ed3`.
- [CI #4152](https://github.com/faabio3131/nf-core-v001/actions/runs/50816559356), [T2 efetiva #2055](https://github.com/faabio3131/nf-core-v001/actions/runs/50830958617), Governança #3550, [CI pós-merge #4154](https://github.com/faabio3131/nf-core-v001/actions/runs/50831578898), Governança pós-merge #3552 PASS. Quality (incl. PostgreSQL, Ruff, Mypy, Pytest, E2E, segurança, imagens, backup/restore) PASS; build de base RFB em cache MISS não executado por cache HIT, verificação concluída.
- Certificação interna da integração documental, não comercial, fiscal externa ou produtiva. 298 IBGE/27 UFs/38 grupos, 128 auditados no nível documental, 116 pendentes de auditoria, 54 rede BR preservados.

## CURRENT → TARGET
- Recorte SP (23) + MG (20): 43 municípios já catalogados. Enriquecer o MESMO anexo consultivo, sem criar resolver, cadastro ou regra fiscal paralelos.
- Delta: 23 linhas (20 MG + 3 SP); pistas de canal 72 → 92, não seleção de provider. Confrontados os dois relatórios MG-20 com a matriz histórica MG-W1 e autoridade existente WebISS; o cabeçalho do relatório diz 10 exclusivos, mas enumera 11. Manter 11 como relato, oito híbridos/pendências como relato (Governador Valadares sem regime normal confirmado) e Extrema como implementação existente, não homologada.
- A matriz MG-W1 histórica registra competência 2025 em campos de Simples; não a promover a verdade nacional. Confrontar norma oficial e competência antes de qualquer regra de roteamento. Nenhuma alteração em runtime, tax, folha, persistência, workflows, infra ou sites.

## Evidências efetivamente lidas
Foram obtidos e calculados SHA-256 dos seis PDFs originais arquivados no Drive. A extração local via pdftotext confirmou conteúdo; os hashes constam do anexo (não são prova de vigência atual, assinatura digital ou homologação). Nenhum PDF bruto ou identificador privado foi publicado.
- Congonhas: Decreto 8.227/2025, arts. 2–5, emissão exclusiva Nacional a partir de 01/01/2026 no recorte PF/PJ obrigados. DPS substitui o RPS legado; não inferir cancelamento, série ou arredondamento.
- Poços de Caldas: Decreto 14.932/2025, art. 2, emissor próprio NFe-cidades com compartilhamento nacional; manual WS registra variações XSD. OCR ambíguo na vigência; não decidir regra superveniente do Simples nem roteamento duplo.
- Contagem: Portaria 04/2026, preâmbulo/art. 3, transição ISS Digital; fabricante, API, competência atual e cancelamento não comprovados.
- Barueri: RPS layout textual PMB004 v4.4, pág. 1 (28/05/2026), tipo RPS, série campo opcional de 4 posições. Não é série atribuída ao contribuinte nem regra SOAP/XML.
- Osasco: manual WS 2.1, NumeroRecibo e métodos de cancelamento. Conversão até dia 05 seguinte NÃO é prazo de cancelamento; não preencher este campo.
- São Vicente: transcrição técnica v1.01 referida no Drive, original do manual/XSD e compatibilidade WSDL pendentes. Não atribuir autoridade a transcrição.
- Extrema: `gateway/webiss_2026_schema.py` contém pin oficial para 3125101; Uberaba não possui pin próprio, não reutilizar hash de Extrema. Não alterar runtime.

## Fila nominal SP/MG
Todos os 43 conservam os respectivos gates e `is_runtime_authority: false`. A lista informa o delta documental desta candidata, não uma lista de cidades homologadas.

| UF | Município / IBGE | Delta e próxima validação |
|---|---|---|
| MG | Belo Horizonte / 3106200 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Betim / 3106705 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Contagem / 3118601 | Portaria; contrato ISS Digital pendente |
| MG | Nova Lima / 3144805 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Uberlândia / 3170206 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Uberaba / 3170107 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Juiz de Fora / 3136702 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Ipatinga / 3131307 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Pouso Alegre / 3152501 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Poços de Caldas / 3151800 | Emissor municipal documentado; resolver vigência/regimes |
| MG | Varginha / 3170701 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Sete Lagoas / 3167202 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Montes Claros / 3143302 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Divinópolis / 3122306 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Araxá / 3104007 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Governador Valadares / 3127701 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Patos de Minas / 3148004 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Congonhas / 3118007 | Decreto arquivado; validar vigência atual |
| MG | Itabira / 3131703 | Pista documental; comprovação de regime/contrato/competência pendente |
| MG | Extrema / 3125101 | Pista documental; comprovação de regime/contrato/competência pendente |
| SP | Barueri / 3505708 | Leiaute textual RPS; WSDL SOAP e regime pendentes |
| SP | Santana de Parnaíba / 3547304 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Osasco / 3534401 | Manual WS; prazo de cancelamento não comprovado |
| SP | Jundiaí / 3525904 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Itu / 3523909 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Guarujá / 3518701 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Santos / 3548500 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Guarulhos / 3518800 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | São Vicente / 3551009 | Transcrição; obter original v1.01 |
| SP | Valinhos / 3556206 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Louveira / 3527306 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Salto / 3545209 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Monte Mor / 3531803 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | São Paulo / 3550308 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Campinas / 3509502 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Sorocaba / 3552205 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | São Caetano do Sul / 3548807 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Suzano / 3552502 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Itapevi / 3522505 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Jandira / 3525003 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Mairiporã / 3528502 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Arujá / 3503901 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |
| SP | Cajamar / 3509205 | Gate rede BR preservado; consultar anexo e SP-13/SP-22 |

## Gates e continuidade
- Atualizados os dois recursos hash-pinned e apenas os hashes correspondentes no loader existente. Teste de regressão do recorte, preservação de 298 IBGE, 38 grupos, 27 UFs e estados.
- Validação local isolada PASS: catálogo IBGE oficial empacotado (5571 registros e SHA), parser real com imports de domínio substituídos por fixtures, digests, 23 mudanças exclusivamente SP/MG, seis hashes de PDFs, sete recusas negativas, sintaxe do teste. Pytest/Ruff não instalados no executor; CI integral obrigatória. E2E fiscal municipal real: NÃO COMPROVADO.
- Não alterar #712 ou #716, paths protegidos, runtime, providers ou bindings. Sem deploy, transmissão, homologação, publicação de site ou monitoramento automático. Próxima ação: CI candidata e T2 efetiva; merge somente com autorização. Completar contrato por município, rede BR/mTLS, regras por competência, fontes oficiais e homologações; não declarar SP ou MG integralmente cobertos.
