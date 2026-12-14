# ERP-12B — TOTVS WinThor

14/12/2026 · feat/nfcore-erp12b-winthor · base ce8dd011ca0fa39465a9cfd674c454d5fe5035ac · IMPLEMENTED_NOT_CERTIFIED

## Escopo conhecido

[Integrações de terceiros](https://centraldeatendimento.totvs.com/hc/pt-br/articles/56864713004179) na linha Distribuição, módulo 25, versão 31 com build explícito. [Contrato de clientes](https://tdn-homolog.totvs.com/pages/releaseview.action?pageId=632097966) do serviço winthor-pedido-venda, rotina 302. GET de cliente por customerId numérico. A integração exige confirmação da filial, do cadastro e do CPF/CNPJ com prova independente. O POST de retorno só simula tradeName sobre uma cópia interna restrita. A lista de campos obrigatórios, as regras de inscrição estadual e a possibilidade de atualização sem nova inclusão dependem da configuração do cliente. Não enviar esse corpo ao produto real.

## Validação

A autoridade compartilhada totvs_sandbox preserva o contrato e a instalação separados do Protheus. Perfil OAuth2 apenas interno. ERP-04 valida a concessão e o destino antes da leitura. ERP-02 e ERP-06 registram o parceiro, inbox/outbox e replay. O retorno exige uma aprovação específica, de uso único. Em timeout reler o cadastro. Se o valor não coincidir, reconciliar sem novo POST.

Executar pytest tests/contracts/test_totvs_winthor.py com NFCORE_TEST_POSTGRES_DSN isolado. Evidência local de 33 PASS com 27 casos adicionais de PostgreSQL na CI. Verificar o HEAD da PR, T2 e autorização antes do merge. Sem credenciais reais, SQL, objetos internos, ativação de serviços ou deploy. Fora do contrato comprovado ficam pedidos, integrações setoriais, autenticação e efeitos externos. A ERP-12C exige o fechamento também do Protheus.
