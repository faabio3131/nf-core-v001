# NFCore — confirmações municipais oficiais recebidas por e-mail (22/12/2026)

Base main `654bbd5` (#734). Escopo exclusivamente documental, subordinado à
Master v4.2 e ao [cronograma documental dos seis lotes](NFCORE_NATIONAL_DOCUMENTARY_EXECUTION_SCHEDULE_2026-12-22.md).

Registro dos fatos confirmados por resposta oficial de prefeitura ou ouvidoria,
recebida por e-mail e informada pelo proprietário em 22/12/2026. Só constam os
fatos declarados nas respostas; nenhum endpoint, URL de serviço, WSDL, alíquota
ou prazo foi inferido.

O registro original da #736 **não** altera o catálogo canônico, o status documental das
células (`docs_audited`, `docs_ready_audit_pending`, `requires_br_network_check`),
o JSON consultivo `runtime/official/national_municipal_evidence_20261221.json`,
os manifestos em `contracts/official/` nem os arquivos `national_expansion_*.json`.
Nenhum provedor foi ativado. Nenhum município foi homologado ou promovido.
Resposta de prefeitura é evidência documental, não prova operacional de
transporte, assinatura, retorno ou homologação.

O [adendo RS de 22/12](NFCORE_RS_NFSE_2026-12-22.md) atualiza separadamente
o anexo consultivo e propõe recusas técnicas de canal, sem ativação fiscal.

## Confirmações

| Município (IBGE) | UF | Lote | Fato confirmado | Pendência registrada |
| --- | --- | ---: | --- | --- |
| Ipojuca (2607208) | PE | 4 | Somente optantes do Simples Nacional emitem NFS-e pelo Portal Nacional; os demais contribuintes emitem no sistema municipal. Alíquota de ISS 5%. Retenção obrigatória conforme a Portaria 05/2020. | PDFs oficiais (CTM, Decreto 710/2020 e Portaria 05/2020) arquivados no Drive em `07_IPOJUCA_2607208`; materialização no repositório não feita nesta rodada. Contrato técnico do sistema municipal não comprovado. |
| Abreu e Lima (2600054) | PE | 4 | MEI emite pelo Portal Nacional. Optante do Simples Nacional emite obrigatoriamente e exclusivamente pelo Portal Nacional desde 01/11/2026. Regime Regular emite no Portal Municipal. | Dúvidas técnicas encaminhadas ao suporte da SEFIN, sem resposta registrada. Contrato técnico do Portal Municipal não comprovado. |
| Navegantes (4211306) | SC | 2 | Resposta via Fala.BR, protocolo 00479.2026.002643-19: mantida a data de 01/01/2027 para a migração integral ao Emissor Nacional, com encerramento do IPM/Atende.Net. Cancelamento e substituição no ADN automáticos até 30 dias. | Nenhuma além da operação real no Emissor Nacional, ainda não comprovada. |
| Cachoeirinha (4303103) | RS | 2 | Novas emissões nacionais a partir de 04/01/2027, respeitadas as obrigações nacionais anteriores. Histórico municipal até 03/01 no IPM. Integração nacional sem homologação municipal do integrador. | O link recebido aponta para atos de conselhos. Faltam o decreto fiscal correto e os prazos de RPS e cancelamento. |
| São Leopoldo (4318705) | RS | 2 | ISS confirma emissão exclusivamente nacional. A hipótese de roteamento duplo via Thema foi superada para novas notas. | Validar marco histórico do regime geral e regras de eventos. A republicação do Decreto 11.174/2025 diverge dos 30 dias sugeridos no levantamento. |
| Três Lagoas (5008305) | MS | 3 | A prefeitura direcionou as informações ao ISSWEB: http://pmtreslagoas.rcmsuporte.com.br:8085/issweb/home | Contrato técnico, layout e autenticação do ISSWEB não levantados; endereço registrado como canal informativo indicado pela prefeitura, não como endpoint de integração. |

## Efeito sobre a fila e o catálogo

- Ipojuca e Abreu e Lima seguem na lista de auditoria documental pendente de PE
  na [fila municipal canônica](NFCORE_NATIONAL_MUNICIPAL_EVIDENCE_QUEUE_2026-12-21.md);
  Três Lagoas segue na lista de MS. Estas confirmações reduzem dúvida de canal por
  regime, mas não encerram a auditoria documental de cada célula.
- Navegantes e Cachoeirinha continuam `docs_audited` no JSON consultivo; as datas
  acima são as referências de corte para o roteamento futuro e não ativam nada.
- Na #736, a promoção estruturada destes fatos para o JSON consultivo ou para os manifestos
  de lote dependia de decisão do proprietário, pois esses arquivos estavam fora do
  escopo daquela rodada.

## Prova de ponta a ponta (E2E)

NÃO COMPROVADO: nenhuma transmissão, assinatura com A1/mTLS ou retorno municipal
foi executado. Registro exclusivamente documental.
