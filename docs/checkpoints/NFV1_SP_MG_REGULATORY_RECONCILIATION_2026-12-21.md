# NFCore NAT — reconciliação regulatória SP/MG e certificação pós-merge (21/12/2026)

## Certificação interna de integração
- PR #717: merge `7f686d61470995140d121dd928205291f038e1c6`, CI candidata #4153, T2 #2058, [CI pós-merge #4156](https://github.com/faabio3131/nf-core-v001/actions/runs/50844513199), governança #3554 PASS.
- PR #718: merge/main `b3cf85111fba4025f27a7b2a11a24aad50cbf19c`, CI candidata #4155, T2 #2060, [CI pós-merge #4158](https://github.com/faabio3131/nf-core-v001/actions/runs/50847164670), governança #3556 PASS.
- Ambos jobs quality success; PostgreSQL, Ruff, Mypy, Pytest, locks, auditorias de dependências, frontend, E2E, container smoke, segurança e ensaio de backup/restore aprovados. Etapa de build RFB cache MISS pulada por HIT; verificação RFB PASS. Certificação circunscrita à integração interna, sem certificar ativação fiscal ou comercial.
- #712 e #716 encontram-se integradas por ações anteriores, preservadas. #716 dá referência única ao pacote XSD GISS V2 de Santos/Guarulhos, não a endpoint, operação ou homologação.
- P0 RLS v27 permanece opt-in e NÃO ativável em staging/produção até integração dos caminhos de runtime e resolução dos demais blockers documentados na #717. Esta candidata não toca nessa frente.

## CURRENT → TARGET e fontes
- 43 códigos prioritários revisados: 23 SP e 20 MG; todo o catálogo 298 IBGE/27 UFs/38 grupos, mesma autoridade consultiva, 255 outras linhas inalteradas.
- Reconciliados SP-13/SP-22, MG-W1, relatórios MG-20 do Drive já ingeridos, dossiês existentes de Cajamar/Santos e novas publicações oficiais. 26 municípios receberam novas observações de fontes públicas; os demais receberam referência cruzada e fila explícita, sem transformar a ausência de documentação em prova.
- Campos documentais preenchidos (escopo limitado, não disponibilidade): provider/canal 4 → 22 de 43, cancelamento 2 → 6, flag de roteamento com observação 11 de 43. Série/tipo RPS continua limitado à observação Barueri; arredondamento não comprovado. Não promover nenhuma das 23/20 cidades a auditada por completo.
- Res. CGSN 191/2026: [comunicado Receita Federal 14/08/2026](https://www.gov.br/receitafederal/pt-br/assuntos/noticias/2026/agosto/simples-nacional-nfs-e-nacional-sera-obrigatoria-para-me-e-epp-a-partir-de-1o-de-novembro-de-2026) descreve prorrogação nacional para ME/EPP optantes a partir de 01/11/2026; IBS/CBS para o regime a partir de 01/01/2027. O recorte não autoriza emissão retroativa, não engloba automaticamente MEI/PF/demais regimes e não seleciona provider. Aviso Cajamar 15/07/2026 (setembro) anterior à prorrogação, confirmação local pendente; Barueri aviso contém data impossível 31/11/2026, não inferir substituição. Matriz MG-W1 anterior conflita com ato Divinópolis e cronograma federal, não promover histórico.
- As URLs nos registros são referências públicas documentais, nunca endpoints ou binding. Conteúdo HTML/PDF público consultado em 21/12/2026 não substitui originais íntegros, hashes de bytes, vigência superveniente ou contrato autenticado; os hashes dos PDFs Drive da #718 foram preservados. Fontes antigas e transcrições rotuladas como tal. Nenhum contato privado, segredo ou credencial.

## Fila por município — bloqueios externos preservados
| UF | Município / IBGE | Nova fonte | Campo observado (não operacional) | Próxima evidência |
|---|---|---|---|---|
| MG | Belo Horizonte / 3106200 | Sim | Emissor Nacional; Até 730 dias da emissão | Confirmar cronograma e elegibilidade por regime/competência; parâmetros e homologação. |
| MG | Betim / 3106705 | Sim | Emissor Nacional; Até 90 dias da emissão | Obter íntegra consolidada do Decreto 53.621/2026, evidência por operação. |
| MG | Contagem / 3118601 | Referência existente | Não comprovado | API/Swagger do ISS Digital e regra por regime; confirmar janela. |
| MG | Nova Lima / 3144805 | Sim | Emissor Nacional | Confirmar vigência superveniente do ato e contrato nacional. |
| MG | Uberlândia / 3170206 | Sim | Emissor Nacional | Obter portaria integral e exclusividade por regime. |
| MG | Uberaba / 3170107 | Referência existente | Não comprovado | XSD próprio WebISS RTC 2.02, não reutilizar pin Extrema; ato de cancelamento. |
| MG | Juiz de Fora / 3136702 | Sim | Emissor Nacional | Obter Decreto 17.913/2026 integral e tratar PF/RPA-e separadamente. |
| MG | Ipatinga / 3131307 | Referência existente | Não comprovado | DO 4.315, cronograma conflitante, WSDL em rede BR e parametrização. |
| MG | Pouso Alegre / 3152501 | Referência existente | Não comprovado | Ato oficial do cronograma IPM → Nacional, prazos e competência. |
| MG | Poços de Caldas / 3151800 | Referência existente | NFe-cidades | Resolver OCR de vigência do decreto e regras supervenientes de regime, XSD(s) e cancelamento. |
| MG | Varginha / 3170701 | Sim | Não comprovado | Manual/XSD Betha, homologação e ato regulamentar da Lei 7.524/2026. |
| MG | Sete Lagoas / 3167202 | Sim | Emissor Nacional | Confirmar ato local integral, prazos e operações. |
| MG | Montes Claros / 3143302 | Sim | Emissor Nacional; Até 90 dias da emissão | Obter publicação no Diário Oficial e alterações; validação de todos os predicados. |
| MG | Divinópolis / 3122306 | Sim | Emissor Nacional; Até 30 dias da emissão | Confirmar alterações supervenientes e janela por operação, sem promover matriz histórica. |
| MG | Araxá / 3104007 | Sim | Emissor Nacional | Obter ato integral, regras e homologação. |
| MG | Governador Valadares / 3127701 | Referência existente | Não comprovado | Confirmar canal normal, contrato E&L ou Nacional. |
| MG | Patos de Minas / 3148004 | Sim | Emissor Nacional | Confirmar ato integral e regras PF/PJ. |
| MG | Congonhas / 3118007 | Referência existente | Emissor Nacional | Confirmar vigência e contrato nacional por operação. |
| MG | Itabira / 3131703 | Referência existente | Não comprovado | Confirmar fornecedor e endpoints oficiais, XSD e prazos. |
| MG | Extrema / 3125101 | Referência existente | Não comprovado | Reconciliar pacote WebISS já pinado e homologação H01; não considerar runtime ativo. |
| SP | Barueri / 3505708 | Sim | Emissor Nacional (ME/EPP Simples Nacional); RPS RPS (restrito) | WSDL de produção e homologação em rede BR; confirmar contrato autenticado e homologação por operação. |
| SP | Santana de Parnaíba / 3547304 | Referência existente | Não comprovado | WSDL de produção em rede BR; manuais internos protegidos por JS. |
| SP | Osasco / 3534401 | Sim | Emissor Nacional (ME/EPP Simples Nacional) | WSDLs locais disponíveis; comparar versão/contrato autenticado e comprovar homologação por operação. |
| SP | Jundiaí / 3525904 | Sim | Emissor Nacional (ME/EPP Simples Nacional) | WSDL de produção com mTLS; obter manual/guia específico e verificar contrato municipal. |
| SP | Itu / 3523909 | Sim | GissOnline (comunicado anterior ao novo prazo federal) | WSDL de produção municipal mTLS; validar contrato específico. |
| SP | Guarujá / 3518701 | Referência existente | Não comprovado | WSDL de produção municipal mTLS e publicação municipal de 01/10/2025 para regra de cancelamento. |
| SP | Santos / 3548500 | Sim | dia 10 do mês subsequente | WSDL de produção municipal mTLS e contrato por operação; preservar caminho nacional existente. |
| SP | Guarulhos / 3518800 | Referência existente | Não comprovado | WSDL de produção municipal mTLS; PDF oficial do decreto 44.243/2026 referido no dossiê, revisão de prazo. |
| SP | São Vicente / 3551009 | Referência existente | Não comprovado | Manual v1.01 em rede BR; validar compatibilidade do WSDL armazenado com contrato e operações. |
| SP | Valinhos / 3556206 | Referência existente | Não comprovado | PDFs e XSDs internos via navegador BR; confirmar escopo do canal próprio por regime. |
| SP | Louveira / 3527306 | Referência existente | Emissor Nacional (PJ/CNPJ); dia 15 do mês subsequente | PDF oficial da Lei 3.023/2025; canal PF sem API documentada. Não ampliar escopo PJ. |
| SP | Salto / 3545209 | Referência existente | Emissor Nacional | PDF primário do Decreto 319/2025; homologação individual e contrato vigente. |
| SP | Monte Mor / 3531803 | Sim | Emissor Nacional | Confirmar decreto/portaria e escopo oficial; pasta específica vazia. |
| SP | São Paulo / 3550308 | Sim | Emissor Nacional (ME/EPP Simples Nacional) | Confirmar contrato paulistano para regimes não SN, competências anteriores, cancelamento e substituição. |
| SP | Campinas / 3509502 | Sim | Emissor Nacional (ME/EPP Simples Nacional) | Confirmar atividades e regimes restantes; contratos municipal e nacional por competência. |
| SP | Sorocaba / 3552205 | Referência existente | Não comprovado | Confirmar fornecedor atual, regra SN, layout/WSDL e cancelamento. |
| SP | São Caetano do Sul / 3548807 | Sim | Não comprovado | Confirmar conclusão da migração GissOnline, versão e operações por regime. |
| SP | Suzano / 3552502 | Sim | GissOnline (plataforma municipal referida) | Confirmar GissOnline em vigor, contrato por regime e competência. |
| SP | Itapevi / 3522505 | Sim | Não comprovado | Identificar fornecedor, contrato do emissor próprio e regras supervenientes. |
| SP | Jandira / 3525003 | Sim | Não comprovado | Protocolo de adesão não comprova canal; obter ato/contrato. |
| SP | Mairiporã / 3528502 | Sim | Não comprovado | Norma histórica; comprovar contrato vigente. |
| SP | Arujá / 3503901 | Sim | Não comprovado | Manual ISS-WEB não é contrato de emissão; verificar fornecedor e operações. |
| SP | Cajamar / 3509205 | Sim | Não comprovado | Confirmar calendário pós-Res. 191 e contrato GeisWeb por operação; preservar opt-in. |

## Gates
- SP permanece `requires_br_network_check` (23); MG `docs_ready_audit_pending` (20). Nacional: 128/116/54 por status documental; 27 UFs/38 grupos. Todos `is_runtime_authority: false`. Os recortes exclusivos não significam que serviços administrativos municipais foram encerrados.
- NF-e 55/NFC-e 65 estaduais: evidência nos inventários existentes; nenhuma nova certificação operacional neste recorte municipal NFS-e. Não deduzir cobertura comercial estadual. Reconciliar separadamente por UF/modelo/ambiente e prova de autorização antes de ativação.
- Validação local PASS: digests dos dois recursos e do TSV IBGE, parser real com fixtures de domínio, 298 linhas e exatos 43 deltas SP/MG, fontes primárias anteriores preservadas, sete mutações recusadas, duas funções específicas de testes executadas diretamente; sintaxe PASS. Pytest/Ruff indisponíveis no executor; CI integral obrigatória. E2E fiscal por município NÃO COMPROVADO.
- Nova candidata documental; sem tocar código fiscal, segurança, rotas, deploy, credenciais, provisionamento ou monitoramento automático. Próxima ação: certificar CI/T2, continuar obtenção dos dossiês/atos/contratos autenticados, homologação por regime e operação. Não declarar cobertura integral de SP/MG ou publicar cobertura comercial antes da prova.
