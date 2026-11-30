# ADR — Registro fiscal governado (NFCore × AtendeVendeIA)

Ordem do Diretor: [PR #640, comentário 7284045704](https://github.com/faabio3131/nf-core-v001/pull/640#issuecomment-7284045704).
Base certificada histórica fea2d94f5a7f43fc944dcc1cd63ee6af8a1ef5e4, CI 46452111828. Construção incremental, não certificada até CI própria.

## Decisão

Reutilizar FiscalAccountBinding, unidade fiscal, perfis de produto canônicos, recipient_from_review, NfseServiceLine e o armazenamento transacional de configuração existente (SQLite/PostgreSQL). Não criar motor tributário concorrente. Chaves do registro incluem vínculo fiscal e escopo externo exato; histórico por revisão, CAS de cabeça, comandos idempotentes. Cifrar conteúdo com AES-256-GCM e autenticação do contexto; pin HMAC-SHA256, não expor CPF/CNPJ, endereço ou conteúdo em recibos. Chave de 32 bytes em arquivo privado de runtime (NFCORE_SALES_GOVERNANCE_KEY_FILE), sem segredo de produção no código.

Estados: draft, approved, rejected, revoked. Proposta não aprova; aprovação de pessoa distinta, evidência e validade; alterações exigem versão esperada. Estado atual e validade conferidos antes do uso. O armazenamento é a mesma autoridade durável e não exige migration adicional neste incremento.

## Matriz de escopo

| Frente | Autoridade reutilizada | Estado deste incremento |
|---|---|---|
| Destinatário | recipient_from_review | Registro, validação, revisão persistida |
| Produto | resolve_product_profile | Vínculo versionado ao perfil efetivo |
| Serviço | NfseServiceLine e BrazilianJurisdiction | Cadastro de atributos, sem emissão NFS-e |
| Política | load_sale_policy | Integração com revisão de operação pendente |
| Revisão operação | origem v1 / política / perfis | Reserva do tipo de registro, validação e ligação à preparação pendentes |
| S2S / humano | Bridge, RBAC, CSRF, MFA | Rotas e integração runtime pendentes |
| Prova | SQLite/PostgreSQL, fixtures, CI | Testes de registro e CI próprios pendentes |

Nenhuma permissão real concedida. Nenhum merge, deploy, emissão ou ativação. Auditoria independente Claude Code ao final da V1.


## Complemento vinculante — arquitetura universal (comentário 7284959873)

O registro reutilizável deriva o namespace do escopo autenticado, resolve binding exato e não contém restrição a fm.vendedor-ia. A entrada nativa explícita usa a conta/unidade fiscal autenticadas (fm-nfcore), sem depender de cadastro ou vínculo de SaaS consumidor. As restrições de homologation e host da extensão inicial pertencem ao adaptador. Módulo fiscal por unidade exige habilitação explícita, sem concessão automática ou alteração de planos comerciais. A CI #3798 aprovou a fundação histórica sem testes específicos; o incremento adiciona testes do isolamento entre hosts e acesso nativo, histórico e CAS. Resultados deste novo SHA pendentes.
