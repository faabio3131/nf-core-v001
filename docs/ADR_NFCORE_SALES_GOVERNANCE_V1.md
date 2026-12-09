# ADR — Registro fiscal governado (NFCore × AtendeVendeIA)

Ordem do Diretor: [execução coordenada, comentário 7284045704](https://github.com/faabio3131/nf-core-v001/pull/640#issuecomment-7284045704) e [arquitetura universal, comentário 7284959873](https://github.com/faabio3131/nf-core-v001/pull/640#issuecomment-7284959873). O pedido de continuidade de 30/11/2026, “Terminar implantação”, determina o fechamento desta frente pelos gates aplicáveis. Não altera a autoridade fiscal nem constitui evidência de merge, implantação ou emissão já executados.

## Estado da decisão e base de evidência

A implementação descrita nesta ADR está presente no SHA NFCore `dcef6466d4f9679c3657ac5f035cad67852b100d`, da [PR #640](https://github.com/faabio3131/nf-core-v001/pull/640). Sua [CI #3805](https://github.com/faabio3131/nf-core-v001/actions/runs/46467078167) terminou com SUCCESS: 44/44 etapas, 7.478 testes Python aprovados e um skip preexistente, 30 testes frontend e 90 Playwright aprovados. [Governança #3227](https://github.com/faabio3131/nf-core-v001/actions/runs/46467077976) também passou.

Esta reconciliação documental substitui a matriz de pendências do primeiro incremento. Não modifica runtime, contratos, testes ou o cronograma mestre. O novo HEAD documental exige sua própria CI; a evidência do SHA acima não é reaproveitada como certificação de outro commit. O fechamento da integração é registrado na PR #640 com T2 efetiva fora de Draft, SHA de merge e CI/Governança pós-merge. Implantação e ativação têm comprovação separada.

## Decisão

Reutilizar FiscalAccountBinding, unidade fiscal, perfis de produto canônicos, recipient_from_review, NfseServiceLine e o armazenamento transacional de configuração existente (SQLite/PostgreSQL). Não criar motor tributário concorrente. Chaves do registro incluem vínculo fiscal e escopo externo exato; histórico por revisão, CAS de cabeça, comandos idempotentes. Cifrar conteúdo com AES-256-GCM e autenticação do contexto; pin HMAC-SHA256, não expor CPF/CNPJ, endereço ou conteúdo em recibos. Chave de 32 bytes em arquivo privado de runtime (`NFCORE_SALES_GOVERNANCE_KEY_FILE`), sem segredo de produção no código.

Estados: draft, approved, rejected, revoked. Proposta não aprova; aprovação de pessoa distinta, evidência e validade; alterações exigem versão esperada. Estado atual e validade conferidos antes do uso. O armazenamento é a mesma autoridade durável e não exige migration adicional neste incremento.

## Matriz de escopo implementado

| Frente | Autoridade reutilizada | Estado comprovado no SHA de engenharia |
|---|---|---|
| Destinatário | recipient_from_review | Registro, validação, histórico, revisão e inativação persistidos por escopo |
| Produto | resolve_product_profile | Vínculo versionado ao perfil efetivo, revalidado na preparação |
| Serviço | NfseServiceLine e BrazilianJurisdiction | Cadastro e revisão de classificação; sem preparação ou emissão NFS-e |
| Política | load_sale_policy e políticas canônicas | Política/hash e vigência vinculados à revisão de operação e revalidados pelo NFCore |
| Revisão de operação | origem v1 / política / perfis | Revisão persistida por snapshot/fingerprint; referências e aprovação verificadas antes da preparação e no commit transacional |
| S2S / humano | Bridge, RBAC, CSRF, MFA | APIs de consulta/proposta/preparação e administração fiscal nativa integradas ao runtime; autoridades separadas |
| Prova | SQLite/PostgreSQL, fixtures, CI | Testes próprios e CI integral aprovados; integração consumidora contra runtime real em loopback comprovada com dados sintéticos |

Rotas, headers, erros, exemplos e comandos reproduzíveis estão no [handoff técnico](NFCORE_FISCAL_GOVERNANCE_V1_HANDOFF.md).

## Arquitetura universal

O registro reutilizável deriva o namespace do escopo autenticado, resolve binding exato e não contém restrição a fm.vendedor-ia. A entrada nativa explícita usa a conta/unidade fiscal autenticadas (fm-nfcore), sem depender de cadastro ou vínculo de SaaS consumidor. As restrições de homologation e host da extensão inicial pertencem ao adaptador. Módulo fiscal por unidade exige habilitação explícita, sem concessão automática ou alteração de planos comerciais.

O portal NFCore contém a administração fiscal própria, segregada por conta/unidade e permissões. CRM, atendimento, catálogo comercial e pedidos continuam no AtendeVendeIA; suas telas comerciais não são incorporadas ao portal dos assinantes independentes do NFCore. Os testes da entrega cobrem isolamento entre hosts, acesso nativo, histórico e CAS.

## Interoperabilidade comprovada

A [PR #44 do AtendeVendeIA](https://github.com/faabio3131/ai-sales-saas-vendedor-ia/pull/44) foi integrada no commit `fe33eb1e65c195428f88b1b22c91b74a68c5191b`. A [CI pós-merge #793](https://github.com/faabio3131/ai-sales-saas-vendedor-ia/actions/runs/46522999612) passou 50/50 etapas e a [qualificação cruzada #9](https://github.com/faabio3131/ai-sales-saas-vendedor-ia/actions/runs/46522999099) passou 17/17 etapas.

O consumidor usa o NFCore fixado em `dcef6466d4f9679c3657ac5f035cad67852b100d`: duas empresas/contas fiscais sintéticas independentes, grants exatos, autoridade humana sintética separada, transporte HTTP ao runtime real, journal persistido, ACK, replay e revalidação de revogação. Trata-se de interoperabilidade interna executada, sem transmissão fiscal externa. O merge do consumidor não integra automaticamente a PR NFCore #640.

## Limites e fechamento

- O alcance desta entrega é cadastro/revisão governados e preparação NF-e/NFC-e no pack vigente (SP/MG, BRL, PIX integral). PREPARED não é AUTHORIZED.
- A extensão exige runtime `staging` e escopo fiscal `homologation`. O código atual também recusa `NFCORE_FISCAL_REGISTRY_ENABLED=true` ou `NFCORE_SALES_GOVERNANCE_ENABLED=true` em runtime `production`. A independência do cadastro nativo em relação ao consumidor não remove essa guarda.
- Preparação NFS-e, emissão/reconciliação S2S vinculadas à origem, demais extensões de pack e rotação operacional da chave exigem implementação/validação próprias. São limites internos de engenharia distintos; não classificá-los como simples dependências externas nem declará-los concluídos pelos testes desta frente.
- Dados/credenciais reais, habilitação contratual, autoridade humana fiscal real e homologações aplicáveis pertencem ao go-live. Não bloqueiam construção e testes sintéticos.
- A execução [PR Block Completeness #1589](https://github.com/faabio3131/nf-core-v001/actions/runs/46467077986) ocorreu em Draft e não comprova T2 efetiva. O novo HEAD precisa de CI e revisão, T2 após Ready e CI/Governança pós-merge antes do encerramento da integração.
- Esta reconciliação não declara merge NFCore, deploy, alteração de flags/grants reais ou emissão executados. Não altera T21/#639, #625, outras branches ou o cronograma mestre. A certificação independente consolidada pelo Claude Code permanece no encerramento de toda a V1.0.

## Histórico preservado

A base `fea2d94f5a7f43fc944dcc1cd63ee6af8a1ef5e4` foi validada na [CI #3795](https://github.com/faabio3131/nf-core-v001/actions/runs/46452111828). A [CI #3798](https://github.com/faabio3131/nf-core-v001/actions/runs/46458933373), no SHA `bffc16f11a429a362644fda4ec59fde4f55f7456`, aprovou a fundação do registro, quando ainda faltavam rotas, revisão ligada à preparação e testes próprios. Essas pendências foram implementadas no SHA de engenharia citado acima; os resultados históricos não certificam o novo HEAD documental.
