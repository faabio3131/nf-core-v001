# NFCore × AtendeVendeIA — continuidade do fechamento fiscal interno

**02/12/2026 — em construção; sem certificação desta candidata.**

## CURRENT confirmado

- Repositório ativo `faabio3131/nf-core-v001`, main `f0cb6b44154a3bf415d7488f13553d703898d12c`, PR #640 integrada. CI pós-merge #46535257077 e governança #46535257015 SUCCESS. O nome histórico `kordena-fiscal-engine-v2` não foi resolvido pelo conector.
- Contraparte #44 AtendeVendeIA integrada em `fe33eb1e65c195428f88b1b22c91b74a68c5191b`: CI #46522999612 e qualificação cruzada #46522999099 SUCCESS, esta última pinada na engenharia NFCore `dcef6466`.
- #640 encerrou cadastro, revisão e preparação NF-e/NFC-e no pack SP/MG/BRL/PIX. Staging isolado implantado em 30/11, sem ativação e sem jornada positiva autenticada nesse ambiente. Gate documental posterior #46540068140 falhou por checklist interno incompleto; não ocultar.
- T21/#639 em candidata concorrente; preservada. C06 Command e construção AtendeVendeIA são responsabilidade dos respectivos agentes, fora deste bloco.

## Delta em validação

- Preparação governada Nacional NFS-e em homologação, uma linha de serviço doméstico, tributação ordinária com alíquota explicitamente revisada, sem deduções, retenções ou benefícios. Não infere pagamento.
- Opt-in `NFCORE_GOVERNED_NFSE_PREPARATION_ENABLED=true` dentro do runtime governado já restrito. OFF por padrão. Não habilitar no staging compartilhado ou produção antes dos gates.
- Reutiliza FiscalApplicationService, política National pinada, controle de provider, preaudit, numeração DPS durável e archive; revalida módulo, vínculo, revisão, material fiscal e provider antes da gravação, na mesma UoW. Reserva de fonte e chave HTTP compartilhada com NF-e/NFC-e. Contrato de resposta ampliado com nfse; exige alinhamento do consumidor antes de ativação, sem alterar seu repositório.
- Testes HTTP de opt-in, ausência de provider, persistência, replay após restart, conflito entre modelos, revogação e falta de ISSUE adicionados. **Não executados localmente**: estação Desktop Commander offline. CI oficial é a próxima evidência, não presumir aprovação.

## Pendências internas desta frente

1. Validar a candidata NFS-e nos gates Ruff/Mypy, SQLite/PostgreSQL, contrato e CI; corrigir qualquer regressão.
2. Ampliar o pack conforme autoridade fiscal comprovada (outros providers/regimes e métodos/jurisdições necessários), sem inferir tratamento nem alegar cobertura nacional.
3. Fechar emissão e reconciliação S2S vinculadas à origem/revisão, com grants separados, revalidação no despacho, recuperação de resultado incerto, idempotência e evidência de ciclo completo por modelo em ambiente sintético.
4. Validar implantação e jornada autenticada com identidades sintéticas, compatibilidade do consumidor e contrato entregue ao agente AtendeVendeIA; não confundir readiness com fluxo fiscal.
5. Reconciliar checklist #640 e prontidão produtiva/rotação de chave sem remover guardas, manter #639 e cronograma mestre intactos. Certificação independente consolidada Claude Code no fechamento V1.

Sem merge, deploy, credenciais/grants reais, mudança de main, produção, assinatura com A1 real ou transmissão fiscal. Homologações externas não bloqueiam construção interna.


## Continuidade 02/12/2026 — ciclo de vida fiscal vinculado à origem (candidata)

Baseline desta rodada: PR #641 HEAD `0f5493331eab873bb2d9bc77f5451337412baf4f`; main permanece `f0cb6b44154a3bf415d7488f13553d703898d12c`. Código de ciclo de vida e teste HTTP publicados até `542c7f6f2ec51821bb4d848d9b97916fa5b63609`.

- Recibo imutável de origem governada no ledger comercial já existente, com HMAC, escopo, binding externo, ID do documento, modelo e referência da revisão; reserva/commit na transação da preparação, sem nova tabela. Uma preparação anterior sem recibo não ganha autoridade de despacho automaticamente.
- Reutilização das rotas `POST /v1/issuances` e `POST /v1/reconciliations` e dos serviços de autorização/consulta existentes. Somente `document_id` é recebido nessa fronteira AtendeVendeIA. Identidade externa vem da autorização S2S, não do corpo.
- ISSUE e RECONCILE são grants distintos da preparação; para o host Atende exigem tenant/unidade exatos e homologação. Flags `NFCORE_GOVERNED_SALES_ISSUANCE_ENABLED` e `NFCORE_GOVERNED_SALES_RECONCILIATION_ENABLED` separadas, desligadas por padrão. Nenhum grant, flag real ou credencial foi provisionado. Não ativar antes dos gates.
- Emissão revalida origem, binding, módulo, revisão, política e catálogo no claim durável antes do despacho. O guard do application service impede o caminho genérico de transmitir um documento de venda Atende sem a autoridade requerida. Repetição de claim incerto não retransmite.
- Reconciliação consulta a autoridade configurada para resolver transmissão incerta, verifica origem/binding/módulo, e não transforma a revogação posterior de revisão em permissão para reenviar ou apagar histórico fiscal. Erros de conflito sanitizados.
- Teste HTTP sintético adicionado à suíte governada: flags desligadas, grant wildcard, ambiente produtivo, corpo indevido, origem ausente, resultado pendente, replay, revogação antes de novo despacho, recuperação após revogação e replay de consulta. Teste ainda **não executado**, inclusive seu trecho PostgreSQL. Não contabilizar como PASS.
- Limite desta execução: edição diretamente pelo GitHub; Desktop Commander offline durante atualização do computador. Consulta de workflows do SHA acima (pull_request e push) retornou zero registros; não há CI certificada. O conector disponível não expõe disparo de workflow novo. Verificar CI e estado de mergeabilidade, Ruff, Mypy, testes integrais, PostgreSQL, contratos e E2E no HEAD exato; corrigir falhas antes de liberar.
- Próximos itens internos: qualificar ciclo integral por NF-e/NFC-e/NFS-e (incluindo recuperação negativa/pendente, concorrência, segregação entre vínculos e integridade do recibo), ampliar packs NFS-e conforme autoridade existente, reconciliar contratos e entrega ao agente consumidor, validar staging sintético e atualizar checklist #640. Nenhuma integração, deploy, emissão real ou retomada T21 nesta rodada. Command e AtendeVendeIA permanecem intactos.
