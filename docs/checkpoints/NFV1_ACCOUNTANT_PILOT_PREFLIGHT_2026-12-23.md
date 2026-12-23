# NFCore — primeira contabilidade piloto, preflight R2/C1

23/12/2026. Base integrada `8c6a694838cdd0112c8301fd60e56c40d5cae994`, #748 (25 promoções documentais). Governança pós-merge #3632 PASS, CI #4240 SUCCESS na certificação subsequente. Expansão em massa pausada por decisão do proprietário; 153/91/54, 298 IBGE, 27 UFs. Escopo: sonda de diagnóstico GET anônima, testes e documentação, sem runtime fiscal, deploy ou monitoramento automático.

## CURRENT verificado

A sonda canônica scripts/pilot_contabo_preflight.py retornou nove dos dez checks Web positivos, exceto rtc09_portal_deployed. Prova de causa: GET público /app.js HTTP 200, 478462 bytes e ambos os marcadores da RTC presentes; HEAD do repositório contém portal/app.js de 482118 bytes. O limite padrão de 131072 bytes rejeitava o bundle. Não confundir tamanho ou marcadores com igualdade de release.

Correção: apenas /app.js passa a ter limite de 1048576 bytes; os demais cinco GETs conservam 131072; excesso continua rejeitado. Sem remover checks. Teste de regressão de limites, verificação isolada de seis rotas, rejeição de excesso, sintaxe e comprimento de linhas PASS. Pytest/Ruff/Mypy indisponíveis localmente; CI remota obrigatória.

## Evidência pontual do preflight corrigido

10/10 checks Web positivos: portal alcançável, API live/ready, bootstrap protegido (401), identidade humana, executor portal, PostgreSQL, recuperação, entrega de senha e dois marcadores RTC. fiscal_provider_ready=true; accountant_configuration_ready=true; public_sales_ready=true. Estados da própria sonda: CONFIGURED_NOT_HOMOLOGATED, PER_TENANT_HOMOLOGATION_REQUIRED, CHECK_EXTERNALLY. Não houve login real, transmissão, compra, provisionamento ou alteração produtiva. Não há prova do SHA implantado. Não inferir sucesso do envio de recuperação apenas de configuração declarada.

## Próximo gate formal (R2/C1, NFV1-P05-T03)

- Identificar escritório piloto e empresa(s) emitente(s), município/UF e operações desejadas em canal privado; não publicar CNPJ, e-mail pessoal, dados fiscais, senha ou A1.
- Em ambiente autorizado, validar login, recuperação, bootstrap, onboarding, Worker e DB com escopo tenant/unidade, papéis e dados sintéticos; testar negação entre tenants. Registrar evidências sanitizadas, SHA implantado e ambiente. Não avançar ledger por resultado anônimo.
- R2/C5: comprovar restore isolado da cópia externa, RPO <=900 s, RTO e comportamento com WAL ausente; R2/C6 Go/No-Go humano. R3/C2-C4 e H01-H06 continuam conforme Master, sem antecipar compra ou piloto real.
- H01/H05: utilizar ControlledPilotGovernanceService existente (allowlist de operações, readiness por tenant/unidade/provider/jurisdição, kill switch, reconciliação, incident procedure). A1 da própria empresa emitente e credenciamento por célula, confirmação oficial e autorização humana; não usar A1 da FM para outros CNPJs. 
- Status: PREFLIGHT_WEB_AND_PLATFORM_CONFIGURATION_PASS; AUTHENTICATED_SMOKE_PENDING; EXTERNAL_HOMOLOGATION_PENDING. Sem ativação fiscal ou comercial real.

## Checkpoint final certificado e pausa — 23/12/2026

- #748: pós-merge [CI #4240](https://github.com/faabio3131/nf-core-v001/actions/runs/51372597022) e governança #3632 SUCCESS; 25 promoções documentais certificadas.
- #749: preflight e transição documental, HEAD `9a38e03f7ccf6f1866fe861c0e6d5d360c6b7b75`, CI #4242 e #4243 tentativa 2 PASS, governança #3633, T2 efetiva #2162 PASS; merge `ac34c0dd7c0af69953b5bec83d5e939a5f0e669f`, árvore idêntica `f90922ed981853adf1fa64f473d5bb303ab03568`. [Pós-merge #4245](https://github.com/faabio3131/nf-core-v001/actions/runs/51391123656) quality e tenant-rls PASS, governança #3635 PASS. [Certificação final](https://github.com/faabio3131/nf-core-v001/pull/749#issuecomment-8003795332).
- Base observada em 23/12: main `4672a7eadac45d24cb52fe9eef94060d6d119105` após #750 da outra frente, fora desta certificação. Master v4.2 preservado. Nenhum novo ID do ledger promovido.
- **PAUSADO POR DECISÃO DO PROPRIETÁRIO:** 153 auditados / 91 pendentes / 54 rede BR, total de 298 IBGE / 27 UFs / 38 grupos. Retomar municípios específicos sob demanda, com fonte oficial e bloqueios preservados; seis promoções adicionais permanecem preservadas na branch `docs/nfcore-national-exclusive-promotions-lote2-20261223`, sem merge. Não confundir documentação auditada com homologação.
- Piloto contábil: responsabilidade transferida para outra frente. Não iniciar smoke autenticado, criar contas/ambientes, ativar provedor ou executar deploy ou monitoramento automático nesta frente. Próximo gate R2/C1 permanece no cronograma sob responsabilidade da outra frente.
