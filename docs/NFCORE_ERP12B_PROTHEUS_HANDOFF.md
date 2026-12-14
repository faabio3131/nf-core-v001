# ERP-12B — TOTVS Protheus

> **CURRENT — 14/12/2026 — ERP-12B DONE_CERTIFIED_INTERNAL • ERP-12C IN_PROGRESS.** Protheus #686 e4186f0ee507f198c2bb4f433361981af99e7b75 → e001566215ca075dc66be5cae6008d9a148ad30a. CI #4033, governança #3437, T2 #1910, [pós #4035](https://github.com/faabio3131/nf-core-v001/actions/runs/49332597601) e governança #3439 PASS (9.035 testes). WinThor #687 a7d74d41ceb324f4deee8c2c513a481c9b46cfee → 7bee172e5901679bb08d46e2250cab92d7471f03. CI #4034, governança #3438, T2 #1909, revalidação #4036 sobre e0015662 e [pós #4037](https://github.com/faabio3131/nf-core-v001/actions/runs/49338273371) com árvore idêntica b01cb71100609ac0cb8494634f23bb3d1c362354 e governança #3440 PASS (9.095 testes). Um skip preexistente por execução. Recorte TOTVS de clientes e retorno de alias simulado. Sem pedidos reais ou deploy. Master 35/51 (68,63%), ERP 13/18. Validar separadamente feat/nfcore-erp12c-business-one e feat/nfcore-erp12c-s4hana antes de fechar SAP.

Histórico pré-merge de 14/12/2026 · feat/nfcore-erp12b-protheus · base ce8dd011ca0fa39465a9cfd674c454d5fe5035ac · IMPLEMENTED_NOT_CERTIFIED

## Escopo interno

Protheus Backoffice CRM 12.1.2510 com build explícito. [GET de cliente](https://centraldeatendimento.totvs.com/hc/pt-br/articles/360022851592) e [PUT](https://centraldeatendimento.totvs.com/hc/pt-br/articles/360023100051) em customerVendor. Recorte de cliente tipo 1, código de seis caracteres e loja de dois dígitos coincidente com a filial autorizada. Exigir prova independente do CPF/CNPJ vinculada ao digest do retorno, conta, CNPJ da instalação, filial e revisão. Sem inferir documento ou permissão pelo código. Excluída a API interna acdmob/products, sem SQL, TSS ou cálculo fiscal.

## Aceite e limites

O módulo totvs_sandbox é compartilhado pelas duas candidatas. A instalação usa a autoridade de sessão, MFA, CSRF, CAS, operação e perfil. OAuth2 é o perfil interno de teste, condicionado à prova do contrato do ambiente. ERP-04 valida credencial e destino. ERP-02 e ERP-06 validam e persistem parceiro com replay. O simulador só aceita alteração de shortName com hashes aprovados, verificação posterior e bloqueio de repetição após resultado incerto. Não registrar transporte real.

Executar pytest tests/contracts/test_totvs_protheus.py com NFCORE_TEST_POSTGRES_DSN isolado e CI integral. Evidência local de 27 casos SQLite e contratos, 27 casos PostgreSQL na CI. Conferir a última execução da PR, T2 e autorização no SHA. Exigir WinThor certificado separadamente. Homologação exige AppServer, LIB, contrato da instalação, autenticação, perfil de acesso e efeitos reais. Sem deploy.
