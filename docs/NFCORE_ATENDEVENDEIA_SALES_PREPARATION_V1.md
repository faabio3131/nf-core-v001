# NFCore × AtendeVendeIA — extensão coordenada de preparação v1

Autorização expressa do Diretor em 30/11/2026. Trabalho isolado da #625-05, T21 e PRs concorrentes; sem merge, deploy, promoção, alteração do cronograma mestre ou operação fiscal real.

## Fronteira

`POST /v1/sales/preparations`, `nfcore.sales-preparation/v1`; schema em `contracts/v1/extensions/sales-preparation.schema.json`. Extensão aditiva ao Bridge 1.1.0, sem mudar o contrato histórico de emissão. A nova capacidade `fiscal.sale.prepare` é distinta de ISSUE e requer grant exato de tenant/unidade do host `fm.vendedor-ia` e ambiente homologation. Configuração de runtime opt-in `NFCORE_SALES_PREPARATION_ENABLED=true` somente em staging; padrão desligado. Sem novos grants provisionados. Portal humano continua com a autoridade anterior; não se fabrica uma sessão humana.

Primeiro incremento: NF-e/NFC-e em SP/MG, uma venda em BRL integralmente liquidada por PIX, seleção documental explícita, destinatário fiscal completo quando exigido, política fiscal revisada e pin de SHA-256, produtos e jurisdição vinculados à unidade fiscal canônica. O consumidor atesta a fonte comercial; NFCore verifica a identidade S2S, o vínculo, os fatos fiscais, os totais líquidos e de pagamento, as regras, o A1, numeração, XSD e assinatura, usando a preparação canônica existente. Não infere prontidão fiscal da liquidação. A preparação não transmite XML. Recebe apenas fatos, jamais códigos tributários, XML, certificado, provider ou autoridade de produção. Nenhum novo grant de ISSUE ou de RECONCILE.

O identificador da fonte inclui o escopo externo autenticado. Uma reserva durável independe do modelo documental; alterações de fato/modelo conflitam, inclusive com nova chave HTTP. O correlator interno estável mantém a mesma preparação em replay; a auditoria S2S conserva a correlação HTTP de cada chamada. A resposta ecoa a fonte exata, o modelo e o ID durável do documento, com `transmitted=false` referente à operação de preparação, não ao histórico de uma eventual emissão posterior.

## Evidências exigidas

HTTP real do Bridge com identidade workload, binding durável, SQLite/PostgreSQL, XSD e assinatura sintética, replay/restart, conflito, numeração, não transmissão e negação de ISSUE sem grant. CI integral e governança próprias. Sem declaração de certificação antes da prova do SHA. Não substituir o motor por mock.

## Fronteiras ainda abertas

Não amplia o pack sales para NFS-e, não implementa captura governada de cadastro fiscal no consumidor, emissão/reconciliação S2S vinculada à fonte ou prontidão fiscal geral do runtime. Estes são próximos incrementos internos. A extensão é restrita ao primeiro contrato de preparação, não equivale ao fechamento fiscal integral. Certificação independente total Claude Code ao final da construção V1.
