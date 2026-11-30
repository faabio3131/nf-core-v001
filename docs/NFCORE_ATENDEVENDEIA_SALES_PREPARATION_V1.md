# NFCore × AtendeVendeIA — extensão coordenada de preparação v1

Frente autorizada pelo Diretor em 30/11/2026: [ordem integral](https://github.com/faabio3131/nf-core-v001/pull/640#issuecomment-7284045704) e [cadastro fiscal universal](https://github.com/faabio3131/nf-core-v001/pull/640#issuecomment-7284959873). O pedido de continuidade “Terminar implantação” orienta a conclusão desta frente após os gates aplicáveis. Preservar #625-05, T21/#639, PRs concorrentes e cronograma mestre.

**Estado comprovado:** implementação NFCore validada no SHA `dcef6466d4f9679c3657ac5f035cad67852b100d`; consumidor AtendeVendeIA integrado à main no SHA `fe33eb1e65c195428f88b1b22c91b74a68c5191b`, com teste cruzado contra esse pin NFCore. Esta revisão documental não declara merge NFCore, deploy ou operação fiscal real já executados. O novo HEAD documental precisa de sua própria CI; os eventos posteriores devem ser comprovados na [PR #640](https://github.com/faabio3131/nf-core-v001/pull/640).

## Fronteira do contrato histórico

`POST /v1/sales/preparations`, `nfcore.sales-preparation/v1`; schema em `contracts/v1/extensions/sales-preparation.schema.json`. Extensão aditiva ao Bridge 1.1.0, sem mudar o contrato histórico de emissão. A nova capacidade `fiscal.sale.prepare` é distinta de ISSUE e requer grant exato de tenant/unidade do host `fm.vendedor-ia` e ambiente homologation. Configuração de runtime opt-in `NFCORE_SALES_PREPARATION_ENABLED=true` somente em staging; padrão desligado. Sem novos grants provisionados. Portal humano continua com a autoridade anterior; não se fabrica uma sessão humana.

Primeiro incremento: NF-e/NFC-e em SP/MG, uma venda em BRL integralmente liquidada por PIX, seleção documental explícita, destinatário fiscal completo quando exigido, política fiscal revisada e pin de SHA-256, produtos e jurisdição vinculados à unidade fiscal canônica. O consumidor atesta a fonte comercial; NFCore verifica a identidade S2S, o vínculo, os fatos fiscais, os totais líquidos e de pagamento, as regras, o A1, numeração, XSD e assinatura, usando a preparação canônica existente. Não infere prontidão fiscal da liquidação. A preparação não transmite XML. Recebe apenas fatos, jamais códigos tributários, XML, certificado, provider ou autoridade de produção. Nenhum novo grant de ISSUE ou de RECONCILE.

O identificador da fonte inclui o escopo externo autenticado. Uma reserva durável independe do modelo documental; alterações de fato/modelo conflitam, inclusive com nova chave HTTP. O correlator interno estável mantém a mesma preparação em replay; a auditoria S2S conserva a correlação HTTP de cada chamada. A resposta ecoa a fonte exata, o modelo e o ID durável do documento, com `transmitted=false` referente à operação de preparação, não ao histórico de uma eventual emissão posterior.

## Preparação governada implementada

O incremento governado é aditivo e tem identificador `nfcore.sales-governance/v1`, [schema](../contracts/v1/extensions/sales-governance.schema.json) e [OpenAPI](../contracts/v1/extensions/sales-governance.openapi.json) próprios. Implementa cadastro persistente de destinatários, vínculos de produtos e perfis de serviços, versões imutáveis, aprovação/rejeição/revogação humanas e revisão fiscal da operação ligada ao snapshot comercial. A preparação revalida estado corrente, pin, política, referências e fatos antes de produzir o documento e na transação de commit.

As capacidades `fiscal.governance.read`, `fiscal.governance.propose` e `fiscal.sale.governed.prepare` separam consulta, proposta e preparação. O workload não aprova cadastros ou revisões. A decisão humana permanece nas APIs administrativas, sujeita à sessão, RBAC, CSRF, MFA e ao contador designado. Nenhuma capacidade ISSUE/RECONCILE é concedida por esta extensão.

No modo governado, `POST /v1/sales/governed-preparations` recebe exclusivamente a versão de contrato, a fonte comercial e a referência da revisão aprovada. A rota histórica `/v1/sales/preparations` fica sem handler nesse modo; não há fallback para pin arbitrário fornecido pelo consumidor. O modo histórico permanece disponível mediante configuração explícita quando o governado está desligado. Os dois contratos não devem ser confundidos nem alternados por parâmetros de request.

O registro é host-neutro, utilizável pela conta/unidade nativa `fm-nfcore` independentemente do AtendeVendeIA. O portal nativo oferece funções fiscais do módulo autorizado. As telas de CRM, atendimento e vendas permanecem no consumidor; assinar NFCore não concede automaticamente módulo ou telas AtendeVendeIA. No consumidor, adapter S2S, journal, interface autenticada e resolução multitenant por unidade estão implementados. Os detalhes operacionais e a sequência de chamadas estão no [handoff fiscal](NFCORE_FISCAL_GOVERNANCE_V1_HANDOFF.md) e na [ADR](ADR_NFCORE_SALES_GOVERNANCE_V1.md).

## Evidências verificadas

| Componente | Evidência ancorada no SHA | Resultado |
|---|---|---|
| NFCore `dcef6466d4f9679c3657ac5f035cad67852b100d` | [CI #3805](https://github.com/faabio3131/nf-core-v001/actions/runs/46467078167) | SUCCESS, 44/44 etapas; 7.478 testes Python aprovados e um skip, 30 frontend e 90 Playwright aprovados |
| Mesmo SHA NFCore | [Governança #3227](https://github.com/faabio3131/nf-core-v001/actions/runs/46467077976) | SUCCESS |
| Mesmo SHA NFCore, PR em Draft | [Completude #1589](https://github.com/faabio3131/nf-core-v001/actions/runs/46467077986) | SUCCESS no workflow em Draft; não equivale à T2 efetiva fora de Draft |
| AtendeVendeIA `fe33eb1e65c195428f88b1b22c91b74a68c5191b` | [PR #44 integrada](https://github.com/faabio3131/ai-sales-saas-vendedor-ia/pull/44) e [CI pós-merge #793](https://github.com/faabio3131/ai-sales-saas-vendedor-ia/actions/runs/46522999612) | SUCCESS, 50/50 etapas |
| Mesmo SHA consumidor × pin NFCore acima | [NFCore cross-system #9](https://github.com/faabio3131/ai-sales-saas-vendedor-ia/actions/runs/46522999099) | SUCCESS, 17/17 etapas; duas contas/empresas fiscais sintéticas independentes na mesma instância HTTP real |

A prova utiliza runtime NFCore real, identidade workload, binding durável, preparação canônica, assinatura/XSD e dados sintéticos. O E2E cruza a interface consumidora e as APIs, verifica ACK persistido, replay e revogação; não substitui o motor por mock nem transmite documento à autoridade fiscal. O conjunto NFCore inclui persistência SQLite/PostgreSQL, conflitos, restart, numeração, não transmissão e negação sem grant. O único skip e os limites de cada prova estão identificados no handoff.

O consumidor permanece pinado ao SHA NFCore comprovado. O merge consumidor não integra a PR NFCore. Um delta posterior restrito a documentação pode preservar equivalência do runtime e dos contratos, mas a CI anterior não é prova de execução contra esse novo SHA.

## Integração e implantação

A integração NFCore exige CI/Governança do novo HEAD, revisão do diff, T2 efetiva depois de retirar Draft e registro do merge e da CI/Governança pós-merge. A CI de completude executada em Draft não substitui esse gate. No snapshot desta reconciliação, a PR #640 ainda estava aberta e Draft.

A extensão S2S exige runtime `staging`, escopo fiscal `homologation`, módulo habilitado por unidade, bindings e grants exatos, persistência durável e chave privada. O registro nativo `NFCORE_FISCAL_REGISTRY_ENABLED` também exige ambiente não produtivo durável; `api.py` recusa essa flag ou `NFCORE_SALES_GOVERNANCE_ENABLED` em `production`. Concluir a implantação não autoriza retirar a guarda nem presume autoridade fiscal produtiva. Evidência de implantação deve identificar o SHA efetivamente executado, saúde e escopo do runtime; merge e CI não a substituem.

## Fronteiras ainda abertas

O cadastro governado, a revisão ligada à preparação e a captura/interface fiscal no consumidor deixaram de ser pendências desta preparação. O escopo comprovado continua restrito a NF-e/NFC-e, SP/MG, BRL e PIX integral. `PREPARED` não equivale a `AUTHORIZED`; `transmitted=false` descreve a operação de preparação.

Permanecem trabalhos internos próprios: preparação NFS-e neste pack, emissão/reconciliação S2S vinculadas à fonte comercial, outros métodos/jurisdições, prontidão produtiva desta composição e rotação operacional da chave. Perfis de serviços e revisão NFS-e oferecem classificação governada; não habilitam sua preparação ou transmissão. Esses limites de engenharia não devem ser reclassificados como dependência exclusivamente externa.

Dados/credenciais reais, autoridade humana fiscal real e homologações de go-live são requisitos da operação real e não bloqueiam construção ou testes sintéticos internos. A certificação independente total pelo Claude Code permanece reservada ao final da construção V1. Esta integração não certifica o fechamento fiscal integral.
