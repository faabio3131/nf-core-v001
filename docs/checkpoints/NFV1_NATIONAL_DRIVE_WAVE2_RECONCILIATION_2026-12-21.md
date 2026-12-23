# Expansão nacional — reconciliação dos dossiês Drive, Onda 2 (21/12/2026)

**Classificação:** IMPLEMENTED_NOT_CERTIFIED (delta documental; não runtime).
Base CURRENT: main `bc222afe4e48d55deb10a9b25b7a3364b65cfb2e` (#713).
#714 continua candidata separada (SP-13); não alterar ou presumir sua certificação.

## Current → Target
- Catálogo certificado de ingresso: 27 UFs, 33 grupos, 248 códigos únicos.
- Levantamento de 29 pastas-raiz de cobertura/base nacional no Drive:
  297 códigos de pastas municipais e DF (5300108) na raiz específica.
  Correspondência exata dos 298 códigos com o catálogo proposto.
- Delta: CE, ES, MS, MT, PE, dez polos Onda 2 em cada UF. As 11 ondas
  adicionais passam a constar do mesmo catálogo existente, sem concorrência
  de autoridade; 38 grupos e 298 códigos, todos nas 27 UFs.
- Os 50 códigos novos constam tanto nos respectivos resumos e pendências
  como nas pastas numeradas #07–#16. Todos conferidos no TSV IBGE empacotado.
- Os dossiês registram auditorias documentais positivas, mas também
  dependências técnicas/respostas municipais. Sem verificação independente
  de toda a evidência, usar `docs_ready_audit_pending` para os cinco grupos.
  Não reproduzir destinatários, contatos, IDs Drive, arquivos brutos ou
  credenciais. Não converter estatísticas econômicas em cobertura comercial.

## Dependências externas mantidas
- CE: confirmar SpeedGov, roteamento por regime, FISCO e contrato oficial.
- ES: confirmar divergências EN/E&L e contratos dos canais municipais.
- MS: esclarecer Betha/Fiorilli/Cidade 360 e contratos de roteamento duplo.
- MT: divergências de provedor/roteamento e documentos primários.
- PE: confirmar contratos de roteamento duplo e divergência Tinus.
- GO Onda 2 permanece `docs_ready_audit_pending`; PI/RO/AC/RR/AP, SP e DF
  preservados. Nenhum dos 33 grupos anteriores alterado semanticamente.
- SP mantém prioridade, 23 municípios (SP-22 + Cajamar); não é
  `UF_100_COMPLETA`. A #714 trata evidências de SP-13 sem ativar providers.
- Catálogo não é autorização fiscal, disponibilidade, homologação,
  runtime, binding, API, segredo, produção ou deploy. #712 intacta.

## Evidência e gates
- SHA original e SHA do TSV IBGE conferidos localmente.
- Verificação isolada PASS: 298 códigos únicos, 38 grupos, 27 UFs,
  50 novos, todos os grupos anteriores iguais, UF/IBGE coerentes.
- Parser candidato executado isoladamente com mapeamento IBGE exato e
  fixtures dos cinco pilotos canônicos; sete casos negativos rejeitados.
  Sintaxe de testes OK. Pytest/Ruff indisponíveis neste ambiente;
  regressão integral e T2 efetiva no HEAD da candidata ainda pendentes.
- Manter a ordem de engenharia SP-22 → MG-W1 → demais frentes e os gates.
  Qualquer mudança de roteamento só com contratos e prova individual.
- Próximo bloco: concluir SP por regime, operação, ambiente e município,
  incluindo NF-e/NFC-e estaduais e os contratos municipais comprovados.
  Após certificação, projetar matriz pública de cobertura a partir dos
  estados comprovados (homologação e operação distintos) nos sites
  institucionais FM e NFCore. Nenhuma publicação de site nesta etapa.
