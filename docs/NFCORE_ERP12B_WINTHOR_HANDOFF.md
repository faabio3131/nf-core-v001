# ERP-12B — TOTVS WinThor

> **CURRENT — 14/12/2026 — ERP-12B DONE_CERTIFIED_INTERNAL • ERP-12C IN_PROGRESS.** Protheus #686 e4186f0ee507f198c2bb4f433361981af99e7b75 → e001566215ca075dc66be5cae6008d9a148ad30a. CI #4033, governança #3437, T2 #1910, [pós #4035](https://github.com/faabio3131/nf-core-v001/actions/runs/49332597601) e governança #3439 PASS (9.035 testes). WinThor #687 a7d74d41ceb324f4deee8c2c513a481c9b46cfee → 7bee172e5901679bb08d46e2250cab92d7471f03. CI #4034, governança #3438, T2 #1909, revalidação #4036 sobre e0015662 e [pós #4037](https://github.com/faabio3131/nf-core-v001/actions/runs/49338273371) com árvore idêntica b01cb71100609ac0cb8494634f23bb3d1c362354 e governança #3440 PASS (9.095 testes). Um skip preexistente por execução. Recorte TOTVS de clientes e retorno de alias simulado. Sem pedidos reais ou deploy. Master 35/51 (68,63%), ERP 13/18. Validar separadamente feat/nfcore-erp12c-business-one e feat/nfcore-erp12c-s4hana antes de fechar SAP.

Histórico pré-merge de 14/12/2026 · feat/nfcore-erp12b-winthor · base ce8dd011ca0fa39465a9cfd674c454d5fe5035ac · IMPLEMENTED_NOT_CERTIFIED

## Escopo conhecido

[Integrações de terceiros](https://centraldeatendimento.totvs.com/hc/pt-br/articles/56864713004179) na linha Distribuição, módulo 25, versão 31 com build explícito. [Contrato de clientes](https://tdn-homolog.totvs.com/pages/releaseview.action?pageId=632097966) do serviço winthor-pedido-venda, rotina 302. GET de cliente por customerId numérico. A integração exige confirmação da filial, do cadastro e do CPF/CNPJ com prova independente. O POST de retorno só simula tradeName sobre uma cópia interna restrita. A lista de campos obrigatórios, as regras de inscrição estadual e a possibilidade de atualização sem nova inclusão dependem da configuração do cliente. Não enviar esse corpo ao produto real.

## Validação

A autoridade compartilhada totvs_sandbox preserva o contrato e a instalação separados do Protheus. Perfil OAuth2 apenas interno. ERP-04 valida a concessão e o destino antes da leitura. ERP-02 e ERP-06 registram o parceiro, inbox/outbox e replay. O retorno exige uma aprovação específica, de uso único. Em timeout reler o cadastro. Se o valor não coincidir, reconciliar sem novo POST.

Executar pytest tests/contracts/test_totvs_winthor.py com NFCORE_TEST_POSTGRES_DSN isolado. Evidência local de 33 PASS com 27 casos adicionais de PostgreSQL na CI. Verificar o HEAD da PR, T2 e autorização antes do merge. Sem credenciais reais, SQL, objetos internos, ativação de serviços ou deploy. Fora do contrato comprovado ficam pedidos, integrações setoriais, autenticação e efeitos externos. A ERP-12C exige o fechamento também do Protheus.
