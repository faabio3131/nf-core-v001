# T23 — Fundação da folha e múltiplos vínculos

15/12/2026 · feat/nfcore-t23-payroll-foundation · base c4819ff5c8282e66de0eeffabc01b25f0461fa29 · IN_PROGRESS

A [ERP-15](NFCORE_ERP15_HANDOFF.md) fechou a trilha interna. As 18 entregas não equivalem à homologação dos fornecedores. Permanecem os limites de sandbox, layouts sintéticos e quotas por processo. A auditoria independente global fica para o final da V1.

## Primeiro incremento

Os serviços tributários já consomem valores agregados da folha. Preservar os consumidores atuais de Fator R e comparação anual até T24. Nenhum cadastro de DP foi identificado nos módulos pesquisados. O domínio em src/kordena_fiscal/domain/payroll.py reutiliza ExecutionScope.identity_material. A referência de trabalhador é opaca. O identificador de contrato é único dentro do conjunto de vínculos desse trabalhador. A correlação de uma requisição não altera a partição.

Modelo interno proposto para CLT, sócio com pró-labore, RPA, intermitente, aprendiz e estágio. Horas, comissão e componente fixo são dimensões combináveis. Datas de início e fim inclusivas. Não inferir enquadramento legal, códigos do eSocial, incidências ou permissões a partir dessas categorias.

Executar PYTHONPATH=src python -m pytest tests/test_t23_payroll.py. Conferir vínculos simultâneos, datas, referências repetidas, partição por host, tenant, unidade e ambiente. A verificação de domínio não substitui autorização ou RLS.

## Pendências de T23

1. Revisar modelo e contrato de cadastro. Vincular à identidade autorizada da unidade, sem duplicar autenticação. Definir permissões de DP, minimização e auditoria.
2. Versionar o esquema por migration e testar RLS, escrita concorrente e isolamento com papéis reais no PostgreSQL descartável. Consultar o padrão de economy_schema.py sem usar o armazenamento de snapshots como cadastro.
3. Validar catálogo e vigência das rubricas nas fontes oficiais do eSocial antes de carregar dados. Distinguir natureza oficial da rubrica configurada pelo empregador.
4. Concluir CRUD, interface, testes de autorização e jornadas integradas. Exigir CI integral, aprovação do SHA e certificação pós-merge antes da T24. H01 depende de T33. Nenhum deploy ou envio externo.
