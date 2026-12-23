# FIS-03 — pinning de certificados signatários de recibos nacionais

**Status:** proteção de pinagem + validação offline de caminho/CRL para transporte real; **não encerra FIS-03 nem autoriza deploy/emissão real**.

## Fronteira de segurança

O verificador já confere XMLDSig RSA-SHA256, XSD NFSe NT009, chave e DPS
canônica. Antes deste incremento, o certificado X509 incluído no próprio
XML poderia ser autoassinado: integridade criptográfica não prova a
autoridade do signatário. Um comprovante sintético assinado não deve ser
confundido com autorização da SEFIN.

A configuração `NFCORE_NFSE_RECEIPT_SIGNER_SHA256` aceita **1 a 8**
fingerprints SHA-256 (64 caracteres hexadecimais cada) separados por vírgula,
sem espaço. Os hashes representam o certificado **DER exato que assina
o elemento externo NFSe**, não o certificado A1 do emitente presente em
DPS aninhada. O conteúdo XML é verificado criptograficamente **antes**
de comparar o certificado.

Exemplo **fictício e inválido para operação real**:

```text
NFCORE_NFSE_RECEIPT_SIGNER_SHA256=0000000000000000000000000000000000000000000000000000000000000000
```

**Nunca instalar o exemplo acima.** O operador deve obter, por canal oficial
autenticado e independente da resposta recebida, os certificados de
assinatura realmente autorizados pela SEFIN, confirmar sua finalidade e
identidade, conferir os hashes e registrar evidência da fonte/versionamento.
Não pinçar como confiável o hash extraído de um XML não confiável.
O arquivo de configuração de produção permanece fora do repositório.

- POST nacional canônico e POST de baixo nível **com transporte real**
  recusam sem pins válidos antes de acessar a rede.
- GET nacional real recusa sem pins antes de resolver o A1/abrir rede.
- Com pins configurados, XML assinado por certificado diferente é recusado,
  inclusive em testes com transporte sintético injetado.
- Valor ausente não habilita automaticamente uma operação real; valor vazio,
  inválido, duplicado ou acima do limite falha fechado. A configuração
  é global à instância, não uma permissão para outro tenant/unidade.
- A configuração deve acompanhar o runtime API responsável pela emissão e
  pela recuperação. Rotação de certificado requer nova conferência oficial,
  publicação controlada e testes de aceitação/rejeição. Os pins antigos
  devem ser retirados apenas após o encerramento das pendências emitidas.

## Evidência e limitações obrigatórias

**Validação adicional de cadeia e revogação (incremento interno).** Os
transportes HTTP nacionais padrão exigem, além dos pins de signatário, os
três parâmetros a seguir **antes de TLS ou rede**:

```text
NFCORE_NFSE_RECEIPT_CA_BUNDLE=/caminho-absoluto/protegido/acs-autorizadas.pem
NFCORE_NFSE_RECEIPT_CRL_BUNDLE=/caminho-absoluto/protegido/lcrs-assinadas.pem
NFCORE_NFSE_RECEIPT_ROOT_SHA256=<fingerprint-64-hex-da-raiz-oficial>
```

O conteúdo deve vir de fontes oficiais autenticadas, verificadas fora do
XML recebido. O bundle de AC contém certificados PEM de raízes e
intermediárias autorizadas (sem segredo); o bundle de LCR contém PEM
assinado pela AC emissora de cada certificado não raiz. Ambos devem
ter permissões de leitura restritas ao runtime e substituição atômica.
A aplicação verifica: integridade criptográfica de cada ligação da
cadeia, raiz exata SHA-256, BasicConstraints/KeyUsage de AC, validade
temporal dos certificados, LCR emitida pela AC correta, assinatura
e frescor da LCR, e serial revogado em qualquer ligação não raiz.
Material ausente, corrompido, expirado, sem raiz pinada ou com revogação
fecha a emissão/consulta; não existe fallback para apenas XMLDSig.
O preflight antes de rede exige **uma LCR verificável e vigente por AC**
do bundle, raiz assinada por si própria e certificados intermediários
assinados pela AC superior sem revogação. LCR de emissora ausente
não pode disparar POST e ser descoberta só depois da resposta.

**Limites de certificação pendentes:** não há ainda validação completa
RFC 5280 (name constraints, políticas/OIDs e pathLen), consulta OCSP
alternativa, identificação formal do signatário SEFIN em todas as
competências, validação histórica no instante de autorização e pacote
de evidências da situação de revogação no momento do registro.
Não afirmar FIS-03 100% encerrado sem esses requisitos e testes externos.
O mecanismo atual aplica verificação de LCR vigente no relógio atual;
revalidação histórica pode precisar LTV e provas imutáveis adicionais.

Referências oficiais para instalação e atualização de raízes e regras de
revogação: [ITI — certificados das ACs ICP-Brasil](https://www.gov.br/iti/pt-br/assuntos/repositorio/certificados-das-acs-da-icp-brasil-arquivo-unico-compactado)
e [DOC-ICP-15.03](https://www.gov.br/iti/pt-br/assuntos/legislacao/documentos-principais/v9.1_IN2021_03_DOCICP15.03_compilada.pdf).

**Aceite deste incremento:** testes de pin correto, signer de outro
certificado, configuração malformada/ausente e prova de zero envio
na ausência de pins; Ruff/Mypy/Pytest/PostgreSQL/Browser/container em CI
do HEAD exato; revisão EGM independente. Sem dados, certificações,
ambiente ou credenciais reais incluídos. Não promover production antes
dos demais gates de FIS-03 e de infraestrutura.

## Pré-validação das folhas oficiais (19/11/2026)
A cadeia e a LCR da AC, sem o certificado folha, não comprovam que o signatário esperado permanece válido antes de um POST irreversível. O runtime exige agora bundles PEM separados de folhas de notas e eventos (`NFCORE_NFSE_RECEIPT_SIGNER_BUNDLE` e `NFCORE_NFSE_EVENT_SIGNER_BUNDLE`), idênticos em conjunto aos respectivos pins aprovados. Cada folha precisa passar na autoridade PKI existente antes da rede fiscal. Material parcial, duplicado, divergente, vencido ou revogado bloqueia. Não instalar do retorno não verificado. A fonte pública primária de raízes e LCRs é o repositório AC-Raiz do ITI (https://www.gov.br/iti/pt-br/assuntos/repositorio/repositorio-ac-raiz), atualizado em 13/11/2026 na consulta. Ainda é necessária evidência independente da identidade e finalidade do signatário SEFIN, do conjunto oficial e da validação histórica. Nenhum artefato oficial real foi instalado nesta alteração.

## Controles adicionais de caminho (19/11/2026)
O verificador rejeita policyMappings, policyConstraints e inhibitAnyPolicy mesmo quando marcados como não críticos, enquanto não existir processamento revisado de políticas de certificação. Também exige chaves RSA de pelo menos 2048 bits ou EC de pelo menos 224 bits em toda a cadeia, incluindo a folha e a raiz. Referências: RFC 5280 §§4.2.1.5, 4.2.1.11 e 4.2.1.14; RFC 9618. Esta é uma restrição defensiva local, não comprovação de conformidade integral ICP-Brasil, nem aprovação do perfil oficial SEFIN. Extensões CertificatePolicies não críticas continuam informativas. Regressões sintéticas adicionadas, não executadas nesta rodada.


## Evidência OCSP adicional (19/11/2026)

A mesma autoridade PKI aceita verificação **offline e opt-in** do RFC 6960.
Definir NFCORE_NFSE_RECEIPT_OCSP_DIR=/run/nfcore/sefin-trust/ocsp no ambiente
Compose já utilizado, após provisionar uma resposta DER oficial por folha,
com nome <sha256-da-folha>.der. Se configurado, ausência, ambiguidade,
UNKNOWN/REVOKED, CertID divergente, assinatura inválida, período vencido
ou futuro bloqueiam preflight e recibo. Exige resposta assinada pela AC
emissora ou por um responder diretamente delegado com id-kp-OCSPSigning,
assinatura de certificado e LCR válidas. LCRs continuam obrigatórias para
cada ligação, inclusive responder delegado; não existe fallback de CRL
revogada para OCSP GOOD. Não segue URLs de AIA do XML nem acessa a rede.
Não provisionado nesta sessão; a produção não ganha aprovação. OCSP online,
perfis de delegação não suportados, carimbo RFC 3161 e renovação LTV são
requisitos distintos. Fonte: https://www.rfc-editor.org/rfc/rfc6960.html.
Testes escritos, não executados.

## Homologação: envio 1.02 e modos de confiança do signatário (23/12/2026)

**Status:** PR em rascunho, sem merge, deploy, emissão real ou chamada à SEFIN.

### Envio 1.02 na produção restrita

A produção restrita publica o leiaute NT 009 (DPS 1.02, XSD 08/12/2026) no mesmo
endpoint já pinado (`sefin.producaorestrita.nfse.gov.br/API/SefinNacional/nfse`).
O envio de homologação passa a sair em **1.02** por padrão, com a chave nova da
NFS-e (código aleatório alfanumérico de 4 posições), evidência de despacho 1.02,
leitura do recibo e consulta pela chave nova. A produção continua em 1.01, atrás do
próprio gate de revisão; nenhuma configuração altera isso.

```text
# opcional, só para voltar o envio de homologação ao contrato 1.01
NFCORE_NFSE_HOMOLOGATION_DPS_VERSION=1.01
```

Valor diferente de vazio, `1.01` ou `1.02` bloqueia a preparação (fail-closed).
Cancelamento por evento (101101) segue no contrato 1.01: notas emitidas em 1.02
ainda não podem ser canceladas pelo NFCore até a migração dos eventos.

### Modos de confiança, só em tpAmb=2

Sem pins instalados, o host pode optar por um modo mais fraco **apenas para a
produção restrita**:

```text
NFCORE_NFSE_HOMOLOGATION_SIGNER_TRUST=icp-chain      # ou first-contact
```

- `icp-chain`: exige `NFCORE_NFSE_RECEIPT_CA_BUNDLE`, `NFCORE_NFSE_RECEIPT_CRL_BUNDLE`
  e `NFCORE_NFSE_RECEIPT_ROOT_SHA256` válidos (material público do ITI) antes de
  qualquer rede; o signatário do recibo precisa encadear até a raiz pinada, sem
  revogação. Não exige pins de folha.
- `first-contact`: sem pins e sem PKI. A assinatura XMLDSig do recibo continua
  verificada criptograficamente e amarrada à DPS canônica, mas o signatário é
  registrado como **não conferido**: o resultado fiscal grava
  `adapter_version = 1.0+signer-nao-conferido:<32 hex do SHA-256 do certificado>`.
  Use esse hash só como pista para o pedido oficial; nunca o instale como pin sem
  confirmação por canal oficial.

Regras invariáveis:
- tpAmb=1 (produção) ignora a variável: pins + cadeia ICP/LCR continuam obrigatórios.
- Pins instalados sempre vencem o modo fraco.
- Valor desconhecido bloqueia antes de A1 e rede.
- Política fiscal revisada (`NFCORE_NFSE_FISCAL_POLICY_ROOT`), vínculo de provedor,
  A1 do mesmo CNPJ e numeração durável continuam obrigatórios.
- Eventos (cancelamento) não usam esses modos.
