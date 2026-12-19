# cBenef × CST ICMS × vigência — validação interna A15/C2

A função canônica `kordena_fiscal.tax.rtc_cbenef_catalog.verify_cbenef_cst_validity`
consulta os bytes originais e retorna a linha, versão, vigência, hash e URL
quando UF, código, CST de ICMS e data são compatíveis. Não confunde CST de ICMS
com CST IBS/CBS ou CSOSN. Não altera autorização de emissão, habilitação do
contribuinte, aplicação legal da operação, regras do Simples, cálculo ou XML.

| UF | Origem oficial | Versão | Códigos / linhas oficiais por período |
|---|---|---|---:|
| ES | [SEFAZ-ES](https://sefaz.es.gov.br/codigos-de-beneficios-fiscais-cbenef) | 2026-11-12 | 248 / 249 |
| RS | [Receita Estadual](https://atendimento.receita.rs.gov.br/upload/arquivos/202612/14102521-tabela-cbenef-x-cst-14-12-2026.xlsx) | 2026-12-14 | 537 / 541 |

A contagem não significa códigos ativos. O catálogo canônico
`rtc_official_artifacts.py` fixa os hashes e tamanhos dos dois XLSX. A carga
verifica os bytes, as colunas e as contagens. Só indicadores `SIM` permitem o
CST; marcadores especiais de omissão não são benefícios fiscais. Preservam-se
as linhas históricas e recusam-se início desconhecido, janelas concorrentes,
código/CST ausente e datas posteriores à captura verificada. Um término em
branco não ganha data de expiração fictícia. Este comprovante, por si só, não
pode liberar emissão.

GO conserva apenas o índice documental anterior. SP tem catálogo CST mas
não datas por linha no XLSX; não se atribui a data da planilha a todos os
benefícios. PR, SC e DF ainda não têm projeção tabular validada para este
contrato; RJ e outras UFs sem fonte verificada continuam fechadas. Não há
alegação de cobertura nacional, homologação SEFAZ ou compatibilidade com
outros modelos fiscais/regimes.
