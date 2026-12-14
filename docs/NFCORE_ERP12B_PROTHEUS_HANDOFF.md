# ERP-12B — TOTVS Protheus

14/12/2026 · feat/nfcore-erp12b-protheus · base ce8dd011ca0fa39465a9cfd674c454d5fe5035ac · IMPLEMENTED_NOT_CERTIFIED

## Escopo interno

Protheus Backoffice CRM 12.1.2510 com build explícito. [GET de cliente](https://centraldeatendimento.totvs.com/hc/pt-br/articles/360022851592) e [PUT](https://centraldeatendimento.totvs.com/hc/pt-br/articles/360023100051) em customerVendor. Recorte de cliente tipo 1, código de seis caracteres e loja de dois dígitos coincidente com a filial autorizada. Exigir prova independente do CPF/CNPJ vinculada ao digest do retorno, conta, CNPJ da instalação, filial e revisão. Sem inferir documento ou permissão pelo código. Excluída a API interna acdmob/products, sem SQL, TSS ou cálculo fiscal.

## Aceite e limites

O módulo totvs_sandbox é compartilhado pelas duas candidatas. A instalação usa a autoridade de sessão, MFA, CSRF, CAS, operação e perfil. OAuth2 é o perfil interno de teste, condicionado à prova do contrato do ambiente. ERP-04 valida credencial e destino. ERP-02 e ERP-06 validam e persistem parceiro com replay. O simulador só aceita alteração de shortName com hashes aprovados, verificação posterior e bloqueio de repetição após resultado incerto. Não registrar transporte real.

Executar pytest tests/contracts/test_totvs_protheus.py com NFCORE_TEST_POSTGRES_DSN isolado e CI integral. Evidência local de 27 casos SQLite e contratos, 27 casos PostgreSQL na CI. Conferir a última execução da PR, T2 e autorização no SHA. Exigir WinThor certificado separadamente. Homologação exige AppServer, LIB, contrato da instalação, autenticação, perfil de acesso e efeitos reais. Sem deploy.
