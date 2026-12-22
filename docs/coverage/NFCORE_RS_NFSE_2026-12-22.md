# NFS-e no RS — Cachoeirinha e São Leopoldo

Candidata local de 22/12/2026 sobre `5b8cea5cfd3277a32e6a072a1e34dfcea43af01b` (#736). Lote 2, RS, onda 2. Sem aprovação operacional. Nenhum município encerrado, arquivo fiscal original importado, contrato municipal liberado ou alteração de ambiente.

## O que mudou

O anexo consultivo tinha os dois campos de provedor vazios e nenhuma evidência primária nas duas linhas. A #736 registrava somente Cachoeirinha entre os dois municípios. Os relatórios do Drive `00_RESUMO_EXECUTIVO_RS_ONDA2.md` e `00_PENDENCIAS_RS_ONDA2.md` indicavam Thema + ADN para São Leopoldo. A resposta do ISS de 22/12 supera essa hipótese para novas emissões. Não há prova de que a aplicação já transmitisse por Thema. O ADN compartilha dados e não autoriza a emissão.

Os nomes dos recursos de 21/12 permanecem estáveis para os consumidores. O campo `as_of` avança para 22/12 nos dois JSONs e no validador. O anexo e o catálogo têm SHA-256 encadeados. O manifesto do Drive mantém seu retrato de 21/12. A classificação `docs_audited` dos dois IBGE permanece consultiva. Os 296 registros restantes permanecem idênticos.

## Decisão de canal para nova emissão

A jurisdição é a do emitente. A data civil de emissão deriva de `issued_at` com fuso America/Sao_Paulo. A competência do serviço é uma data independente. A avaliação abaixo é uma restrição adicional ao vínculo exato e nunca cria uma autorização.

| Emitente | Condição verificada | Resultado permitido pela regra de canal |
| --- | --- | --- |
| Ambos, MEI | Competência desde 01/09/2023 | Somente nacional. Antes desse limite, revisão. |
| Cachoeirinha 4303103, ME/EPP optante, inclusive excesso de sublimite | Competência desde 01/11/2026 | Somente nacional. Preservar as regras próprias de tributação e sublimite. |
| Cachoeirinha, casos municipais remanescentes | Emissão em 2026 até 03/01/2027 inclusive | Referência IPM/FiscalWeb. Recusar SEFIN e qualquer adaptador municipal sem contrato. |
| Cachoeirinha, demais novas notas | Emissão e competência desde 04/01/2027 | Somente nacional. Não há retorno automático ao IPM. |
| Cachoeirinha, competência anterior ao corte com nova emissão após o corte | Sem regra nacional anterior aplicável | Reter para revisão. Não converter RPS nem presumir elegibilidade retroativa. |
| São Leopoldo 4318705, optantes do Simples | Competência desde 01/12/2025, mantendo o caso anterior do MEI | Nacional conforme IN SEMFA 03/2025, art. 5º, I. Casos anteriores e listas específicas exigem revisão. |
| São Leopoldo, regime geral | Competência desde a confirmação de 22/12/2026 | Nacional exclusivo. O limite conservador representa a evidência disponível e não a data legal da migração. Competências anteriores ficam em revisão. |

A regra de emissão não altera documentos existentes. Não se infere migração da data de consulta. Repetições da preparação preservam a conferência de escopo, versão, fingerprint e idempotência. Uma primeira transmissão ainda passa pela verificação do canal e pela recusa de emissão futura. Consulta de recuperação nos dois municípios usa o vínculo QUERY da unidade. Para GET nacional, exige a DPS de envio arquivada e vinculada à requisição. A ausência de evidência impede reconstruir o número para procurar no canal errado. Nenhum POST na consulta. Não há adaptador histórico IPM ou Thema aprovado neste lote.

## Evidências e pendências

### Cachoeirinha

- **RS-CACH-01**. SMPOF, Departamento de ISS, 22/12/2026 às 11h45 de Brasília. O corte é de novas emissões. A consulta das notas municipais emitidas até 03/01 continua no IPM. Cadastro ativo, declarações, escrituração e guias ISSQN do regime geral permanecem municipais. A dispensa de homologação local do integrador para o padrão nacional não dispensa as provas de integração do NFCore. IBS/CBS segue a documentação nacional. Nenhum novo padrão técnico, autenticação ou campo foi presumido.
- **RS-CACH-02 — bloqueado**. O [arquivo indicado pela SMPOF](https://cachoeirinha.atende.net/cidadao/pagina/atende.php?rot=1&aca=119&ajax=t&processo=viewFile&ajaxPrevent=1797949912772&file=2C375D91FFAFD740D685E3BE48CF26F99367AABC&sistema=WPO&classe=UploadMidia) é a edição 3.335 de 09/12/2026. As nove páginas consultadas incluem os Decretos 9.132 e 9.133, nas páginas 2 e 3, sobre composição de conselhos. Nenhum deles regulamenta a transição da NFS-e. Falta localizar o ato correto no [Diário Oficial](https://cachoeirinha.atende.net/cidadao/pagina/diario-oficial-de-cachoeirinha), obter o original e validar número, publicação, artigos, prazos de conversão de RPS e cancelamento. Não importar os prazos de Navegantes ou de outra cidade.

### São Leopoldo

- **RS-SL-01**. Departamento de ISS, 22/12/2026 às 13h36 de Brasília. Confirma emissão exclusiva no Portal Nacional e remete à [documentação técnica](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica). O encaminhamento anterior ao protocolo eletrônico não especifica contrato de emissão. O art. 3º da [IN SEMFA 03/2025](https://www.diariomunicipal.com.br/famurs/materia/5A6F82B7) mantém a guia municipal, ressalvados os optantes do Simples.
- **RS-SL-02 — bloqueado**. A IN foi publicada em 28/11/2025. O art. 5º, II menciona 01/01/2025 em contexto de revogação da [IN 02 de outubro de 2025](https://www.diariomunicipal.com.br/famurs/materia/FFB6023E). Exigir retificação ou ato oficial para automatizar o marco histórico geral. Não substituir o ano por conjectura.
- **RS-SL-03 — bloqueado para parametrização automática**. [Decreto 11.174/2025, republicação de 16/10/2025, edição 4.185, pp. 151–152, código 9EB46876](https://www.diariomunicipal.com.br/famurs/download/edicao/FFB6023E#page=151). A redação do art. 6º do Decreto 6.790 prevê 180 dias da emissão para cancelamento ou substituição via sistema antes do pagamento. Após o pagamento, exige processo administrativo dentro do prazo. O art. 7º-A trata da declaração do tomador e o art. 18-A remete o canal a ato da Fazenda. Os 30 dias do resumo de pesquisa divergem da republicação. Verificar texto consolidado posterior, origem e regras por evento antes de automatizar qualquer janela. O lote preserva as validações e os fluxos de eventos existentes e não implementa uma nova trava legal de prazo.

Fontes federais de [MEI](https://www.gov.br/nfse/pt-br/mei-prestadores-de-servico-de-todo-o-pais-estao-obrigados-a-emitir-nfs-e) e [ME/EPP optantes por competência](https://www.gov.br/nfse/pt-br/noticias/nfs-e-informa-diretrizes-sobre-a-obrigatoriedade-da-emissao-da-nfs-e-nacional-para-optantes-do-simples-nacional). Mensagens privadas e dados pessoais ficam fora do repositório.

## Aceite técnico pendente

Validar o diff contra a main atual e conciliar o cronograma com o Lote 5 se houver mudança concorrente. Executar em checkout completo com dependências de desenvolvimento:

```sh
python -m pytest tests/gateway/test_rs_nfse_channel_guard.py tests/control_plane/test_rs_nfse_evidence.py tests/runtime/test_rs_nfse_routing.py tests/control_plane/test_national_expansion_catalog.py tests/control_plane/test_drive_lote2_consolidated_availability.py tests/runtime/test_nfv1_nfse_dps_builder_and_preaudit_wiring.py tests/web/test_native_nfse_preparation_http.py
python -m ruff check src tests
python -m mypy --strict src
```

Cobrir também PostgreSQL, concorrência de reserva, replay, recuperação de envio incerto com DPS original, isolamento por tenant/unidade, CI integral, governança e T2 efetiva. Nenhuma evidência de integração externa, assinatura real ou autorização comercial. Os vínculos duráveis, pré-auditoria, XSD, A1, mTLS, permissões e liberação produtiva continuam obrigatórios. Reversão antes da publicação por descarte do patch, sem migração de dados.
