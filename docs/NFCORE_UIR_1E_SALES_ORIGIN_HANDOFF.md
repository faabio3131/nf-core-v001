# UIR-001 / 1E — Origem histórica de vendas NF-e/NFC-e
Checkpoint 07/12/2026 BRT. Candidata Draft, construção parcial da segunda fatia.
BASE 4e202dd3d955a1b58328f56bd68ab5854ae77c4e; #670 DONE_CERTIFIED_INTERNAL, CI 47965818729, governança 47965818805.
#641 histórica HEAD 30273674480cde9b6af6a04b08ca5a63f03fdad8 somente leitura.
Production a489cfb090f52ac40ecaa0a8da47ed697c6db8ff e #639/#641/#642/#653/#664 protegidas.

## CURRENT -> TARGET e escopo deste incremento
A preparação v1 possui o mesmo ledger de origem e command, e o arquivo
preparation-input já pinado ao fingerprint do request XML e à reserva fiscal.
Os recibos anteriores de venda contêm apenas document_id e não provam que uma
revisão específica foi usada. O prefixo native-sale- cobre Portal e Bridge;
não pode ser utilizado sozinho para classificar origem governada. Não inferir
origem antiga de uma revisão hoje aprovada ou do nome do consumidor.

Esta candidata captura o pin da revisão histórica autenticada, binding, source,
pack/use case, fingerprint do ledger e do arquivo e hash do XML no próprio
recibo da fonte existente, com HMAC e chave do registro já configurada.
Sem segundo ledger, segunda regra fiscal, segredo, migration ou alteração de API.
O callback existente da preparação assina e completa a prova na mesma UoW.
Replay verifica igualdade e não sobrescreve a prova. A validação explícita no
replay interno impede criar a prova retroativamente quando o recibo original
está ausente. Um replay cru não pode sobrescrever recibo governado.
Leitura histórica é somente leitura e não requer aprovação corrente.

## Critérios e testes
NF-e/NFC-e reais em ambiente de teste sintético, persistência e replay com nova
chave, revisão revogada depois da preparação, origem inexistente/corrompida,
nenhuma reparação silenciosa. Preservar testes da primeira fatia e catracas;
executar SQLite/PG, Ruff, Mypy e CI integral, depois revisão independente.
Não afirmar que os novos testes passaram antes dos logs.

## Pendências obrigatórias (não certificadas neste incremento)
- Integrar esta prova à mesma fronteira S2S, aplicação e handlers ISSUE e
  RECONCILE para XML; exigir grant/binding exato, ação de use case e readiness;
  diferenciar documento legado sem prova de documento comprovadamente não
  governado, sem bloquear indiscriminadamente Portal ou outros consumidores.
- Resolver política de tratamento dos documentos Bridge anteriores sem prova.
  Não conceder autoridade retroativa, nem inventar migração ou revisão histórica.
- Primeiro ISSUE: revalidar revisão, catálogo, política, perfil e provider sob
  as autoridades/locks canônicos antes do claim, sem revalidar aprovação atual
  para recuperação legítima de submissão incerta. Verificar seleção do provider,
  inclusive recuperação após rotação, com testes de concorrência e no-I/O.
- Testes adversariais de isolamento, ações, payload, conflito e recuperação para
  ambas as famílias e todas as rotas; reconciliação de provas restantes #641.
- Não ampliar pack SALES para NFS-e, não alterar matriz fiscal real, credenciais,
  production ou consumidores. Não iniciar publicação ou operação fiscal real.
- Parecer independente, T2 efetiva, autorização específica de merge e CI
  pós-merge continuam obrigatórios. Certificação integral final Claude Code.

## Limitação
O Commander não concluiu o preflight de criação do worktree por timeout na
checagem do PowerShell. Esta candidata será publicada diretamente por objetos
Git em branch exclusiva; não declarar execução local. CI remota é gate real.
