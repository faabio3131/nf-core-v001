# NFCore — auditoria suplementar dos 116 municípios (23/12/2026)

CURRENT: main `086f7d27e7357155989bd01f3b84248a37836db9`, #742 integrada, CI pós-merge #4222 e governança #3618 PASS. Esta candidata não altera o catálogo, código, contratos operacionais, status do ledger ou runtime. Gate CI/T2/merge desta candidata ainda não comprovado.

## Resultado

Três blocos de revisão, uma candidata consolidada: MG/ES (30), Centro-Oeste GO/MT/MS (48), Nordeste/Norte CE/PE/AM/PA (38). 116/116 códigos revisados nominalmente, 9 UFs, 13 grupos. Matriz estruturada: [auditoria nominal](../coverage/NFCORE_NATIONAL_AUDIT_116_2026-12-23.json). Não confundir revisão com aprovação documental integral.

| UF | Revisados | Encerramentos anteriores declarados no Drive | Pastas sem entradas visíveis |
| --- | ---: | ---: | ---: |
| AM | 6 | 0 | 6 |
| CE | 16 | 0 | 15 |
| ES | 10 | 0 | 10 |
| GO | 16 | 1 | 14 |
| MG | 20 | 12 | 15 |
| MS | 16 | 0 | 16 |
| MT | 16 | 4 | 15 |
| PA | 6 | 0 | 6 |
| PE | 10 | 0 | 9 |

17 encerramentos declarados anteriormente: Aparecida de Goiânia (5201405); Belo Horizonte (3106200); Betim (3106705); Nova Lima (3144805); Uberlândia (3170206); Juiz de Fora (3136702); Sete Lagoas (3167202); Montes Claros (3143302); Divinópolis (3122306); Araxá (3104007); Patos de Minas (3148004); Congonhas (3118007); Extrema (3125101); Cuiabá (5103403); Várzea Grande (5108402); Sinop (5107909); Lucas do Rio Verde (5105259). Destes, 12 em MG têm evidência consultiva de escopo limitado ou pin histórico (Extrema, hash 8e0f2a9174cbfafa5a601a7003c5f3d4408ceadd01de1e87b9be12c09cc762ee confirmado em CURRENT); cinco declarações em GO/MT ainda sem original primário recuperado. Não há novo município promovido a docs_audited: os grupos são atômicos no catálogo vigente; nenhum grupo pendente foi comprovado integralmente. Os 99 demais têm pendências técnicas ou de fonte. A matriz registra o próximo gate individual, sem alterar a classificação de 128/116/54, 298/27/38 ou autoridade runtime falsa.

## Inspeção do Drive e integridade

- 116 pastas municipais localizadas por IBGE e listadas integralmente: 106 sem retornos diretos, 10 com 17 arquivos; sem erro ou token restante. A ausência não demonstra pasta fisicamente vazia; pode ser visibilidade/listagem ou pasta realmente vazia. Nenhum atalho retornado. 8 pastas SEFAZ também sem entradas; base compartilhada MG apresentou sete arquivos.
- 26 relatórios regionais e duas referências nativas lidos. PASS anterior refere-se também a pesquisa, organização e envio de solicitações, não a contrato/homologação. Não reproduzir e-mails, contatos ou listas de contribuintes.
- 15 binários municipais recuperados integralmente: 14 hashes únicos, dois XLSX de Anápolis idênticos (11442 linhas/11 colunas); WSDLs de Uberaba parseados, 30 elementos operation em cada. Sete arquivos compartilhados recuperados e todos os hashes correspondem a manifestos existentes; ZIP nacional possui 10 entradas e CRC sem erro. Cinco hashes municipais não encontrados nos dez manifestos anteriores: CTM Sobral, manual genérico NotaControl Goiânia e três PDFs históricos Ipojuca. Hashes e nomes registrados, originais mantidos no Drive, sem publicação de binários (um PDF lista contribuintes; material sem revisão integral de dados pessoais). OCR parcial de dois PDFs digitalizados de Ipojuca não comprova vigência ou contrato municipal; confirmação por e-mail prévia preservada. Nenhum URL, provedor ou alíquota novo inferido.
- Referências de confirmação oficial Ipojuca, Abreu e Lima e Três Lagoas no [registro existente](../coverage/NFCORE_MUNICIPAL_OFFICIAL_CONFIRMATIONS_2026-12-22.md); não encerram contrato técnico.

Exemplos para conferência manual:
- NFCORE_COBERTURA_MUNICIPAL_MG_20 > 08_IPATINGA_3131307 — 0 entradas visíveis, listagem concluída sem erro.
- NFCORE_COBERTURA_MUNICIPAL_MG_20 > 09_POUSO_ALEGRE_3152501 — 0 entradas visíveis, listagem concluída sem erro.
- NFCORE_COBERTURA_MUNICIPAL_MG_20 > 16_GOVERNADOR_VALADARES_3127701 — 0 entradas visíveis, listagem concluída sem erro.
- NFCORE_COBERTURA_MUNICIPAL_MG_20 > 19_ITABIRA_3131703 — 0 entradas visíveis, listagem concluída sem erro.
- NFCORE_COBERTURA_MUNICIPAL_MG_20 > 01_BELO_HORIZONTE_3106200 — 0 entradas visíveis, listagem concluída sem erro.

## Gate e continuidade

Próximo passo: recuperar originais nas 106 pastas via conferência manual/visibilidade, consolidar respostas externas de prefeituras pelos IBGE e promover somente grupos com evidência integral. Sem ativação fiscal, sem transmissão, sem deploy ou acompanhamento automático. #737 permanece separada. E2E fiscal real NÃO COMPROVADO.
