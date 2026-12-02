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
