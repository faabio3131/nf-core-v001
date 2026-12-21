# SP — Santos/GISS: identidade de pacote e delimitação do contrato (21/12/2026)

Base CURRENT: main `61f954b86c55c17efbb0f990426278ae20b12119`, PR #714 integrada.
[CI pós-merge #4150](https://github.com/faabio3131/nf-core-v001/actions/runs/50806647497)
e [Governança #3548](https://github.com/faabio3131/nf-core-v001/actions/runs/50806647716)
PASS; 10.017 Pytest PASS, 7 skips, 145 Playwright PASS. T2 #2048 PASS.
Certificação exclusivamente do bloco SP-13 documental.

## Current → Target

- Fonte: dossiê Drive NFCORE_V1_NFSe_Documentacao, 01_SANTOS e 02_GUARULHOS,
  arquivo original Schemas_XSD-Servicos_Prestados.rar de cada pasta.
- Bytes dos dois arquivos lidos; ambos 41.333 bytes e SHA-256
  `c14a542de5fa2ce1a6a2b43da6e4eb0bebab12e6ebc850fe24dbdc8f6bb04356`.
  O digest coincide com o arquivo-fonte registrado no manifesto Guarulhos.
- Os 24 XSD existentes referenciados por esse manifesto foram lidos da main,
  tiveram hashes verificados e foram compilados offline via lxml (24/24 PASS).
  O RAR não foi extraído neste executor; a cadeia de evidência utiliza o
  digest idêntico ao arquivo-fonte previamente registrado e os XSD canônicos.
- Usar uma única referência compartilhada, sem copiar os schemas ou criar
  segunda autoridade. Corrigir o rótulo **candidato** de Santos de GINFES
  para GISS Online V2 conforme documentação; o resolver persistido continua
  autoridade exclusiva de seleção e não há novo provider.
- O relatório do Drive descreve seis métodos (recepção de lote, consulta de
  lote, consulta por RPS, cancelamento, consulta por faixa e serviços
  prestados); a presença de schema não prova exposição/semântica de cada
  método. Substituição dedicada e PDF via API não comprovados. WSDL
  autenticado, política municipal por competência, assinatura e retorno
  oficial continuam pendentes. Nenhum método ou endpoint novo ligado.
- Preservar SP-13, PJ/PF Louveira, Salto, GO e demais bloqueios. #715
  permanece em candidata independente, sem mudança de prioridade.

## Gates

Teste de referência, hash e compilação dos XSD; teste de rótulo candidato.
CI integral no HEAD da candidata, T2 efetiva e autorização de merge
obrigatórias. E2E fiscal real não comprovado. Não alterar bindings,
configuração, autorização, certificados, runtime operacional, produção,
sites ou deploy. Próxima ação: obter o contrato WSDL municipal revisado e
reconciliar cada operação antes da composição operacional Santos.

Evidência local: duas funções de teste executadas diretamente em Python (PASS),
24/24 hashes e compilação XSD, verificação literal do rótulo e sintaxe PASS
em fixture isolada. Pytest e Ruff indisponíveis; teste completo do módulo
runtime e CI integral pendentes. IMPLEMENTED_NOT_CERTIFIED.
