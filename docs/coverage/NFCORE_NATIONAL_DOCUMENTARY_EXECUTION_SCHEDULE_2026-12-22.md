# NFCore — cronograma de execução documental da cobertura nacional

CURRENT em 22/12/2026: main `ad32e486ca874204f15390828bb5358a795e2b83` (certificação #739 no SHA 455ed7c5d953d9809e22890d2c8b5bb78f5fad54); referência subordinada à Master v4.2. Escopo exclusivamente documental, sem autoridade de runtime, sem alterar a ordem de implementação/homologação comercial da Master, sem promover IDs do ledger.

## Controle único dos seis lotes

| Lote | Escopo | IBGE únicos | Situação | Evidências e próximo gate |
| --- | --- | ---: | --- | --- |
| 1 | SP, MG | 43 | CERTIFIED_DOCUMENTARY_RECONCILIATION | #728 merge `dce68a904759ba8e0ea3a850970bb97f02054afd`; CI #4178, gov #3576, T2 #2088, pós #4181 PASS. [Checkpoint](../checkpoints/NFV1_DRIVE_SP_MG_CONSOLIDATED_AVAILABILITY_2026-12-21.md). 19 encerramentos declarados pelo proprietário, 24 pendências externas; nenhuma homologação ou promoção. |
| 2 | ES, RJ, PR, SC, RS | 80 | CERTIFIED_DOCUMENTARY_RECONCILIATION | #730 merge `5ca114115771cc7a3abf89eb86e1faf4fffc41cf`; CI #4187, gov #3585, T2 #2097, pós #4189, gov #3587 PASS. [Checkpoint](../checkpoints/NFV1_DRIVE_LOTE2_CONSOLIDATED_2026-12-21.md). 11/11 residuais materializados; nenhuma promoção. |
| 3 | GO, MT, MS, DF | 49 | CERTIFIED_DOCUMENTARY_RECONCILIATION | #732 merge `1d96cddb2060d364fe0a1d91782fad88517fdddb`; CI #4193, gov #3591, T2 #2105 PASS; pós #4195 e gov #3593 PASS. Delta de oito blobs idêntico ao diff da PR sobre a main anterior. [Checkpoint](../checkpoints/NFV1_DRIVE_LOTE3_CONSOLIDATED_2026-12-22.md). |
| 4 | Nordeste: AL, BA, CE, MA, PB, PE, PI, RN, SE | 84 | CERTIFIED_DOCUMENTARY_RECONCILIATION | #733 merge `a81ed25aec67ddc2c90c33c4d2ec07f7bd792c77`; CI #4196, gov #3594, T2 #2109 PASS no HEAD `cde69b4`; pós #4199 e gov #3596 PASS. A execução T2 anterior no mesmo HEAD reprovou porque a PR saiu de Draft sem a seção E2E; a descrição foi completada antes do merge. [Checkpoint](../checkpoints/NFV1_DRIVE_LOTE4_CONSOLIDATED_2026-12-22.md). 52 auditados, 26 pendentes, seis PI rede BR preservados. |
| 5 | Norte: AC, AM, AP, PA, RO, RR, TO | 42 | CERTIFIED_DOCUMENTARY_RECONCILIATION | 49 subpastas sem arquivos diretos visíveis, 14 relatórios lidos; 6 TO auditados, 12 AM/PA pendentes e 24 AC/AP/RO/RR rede BR preservados; [Checkpoint](../checkpoints/NFV1_DRIVE_LOTE5_CONSOLIDATED_2026-12-22.md). #735 integrada em `9f193835ef90086e8ae39395a13afd601bda6844`; CI #4204, gov #3601, T2 #2118 PASS; pós #4208 e gov #3605 PASS; árvore idêntica. |
| 6 | Reconciliação transversal nacional, resíduos e evidências compartilhadas | 0 adicionais | CERTIFIED_DOCUMENTARY_RECONCILIATION | Cinco manifestos reconciliados, 298 códigos distintos; CI integral #4212 PASS (inclui Pytest, sem skips Lote 6). [Checkpoint](../checkpoints/NFV1_DRIVE_LOTE6_CONSOLIDATED_2026-12-22.md). #739 integrada em 455ed7c5d953d9809e22890d2c8b5bb78f5fad54; CI #4212, governança #3609 e T2 efetiva #2129 PASS; pós-merge #4215 e governança #3611 PASS; árvore idêntica à candidata. |

A divisão regional dos lotes 4–6 é a organização proposta de continuidade dos seis lotes aprovados; não é nova decisão de ativação ou data de entrega. Lotes 1–5 particionam exatamente os 298 IBGE em 27 UFs, sem sobreposição; lote 6 não adiciona códigos.

## Indicadores — escopo documental, não comercial

- Catálogo: 298 códigos, 27 UFs, 38 grupos.
- Reconciliação de disponibilidade integrada e certificada: 298/298 (100% do recorte prioritário documental), lotes 1–5, todos integrados e certificados. Cinco manifestos comparados ao catálogo: zero código faltante/extra/duplicado, zero divergência de status/UF e autoridade runtime falsa. Lote 6 integrado e certificado; seis de seis lotes concluídos no recorte documental. Nenhum código adicional.
- Status do catálogo inalterado: 128 municípios (18 grupos) docs_audited; 116 (13 grupos, 9 UFs) docs_ready_audit_pending; 54 (7 grupos, 7 UFs) requires_br_network_check. Os 298 mantêm a necessidade de comprovação operacional dos seis campos; catalogado/reconciliado não significa homologado.
- Sete UFs em rede BR: AC, AP, DF, PI, RO, RR, SP. Nenhum provedor ativado. PI e as UFs do Norte preservam a classificação vigente. GO Onda 2 continua docs_ready_audit_pending.
- Fila nominal e evidência por campo: [fila municipal canônica](NFCORE_NATIONAL_MUNICIPAL_EVIDENCE_QUEUE_2026-12-21.md). Não duplicar status nem lista IBGE do catálogo. Confirmações oficiais por e-mail de 22/12 integradas pela #736 (pós #4203 e governança #3600 PASS): [registro próprio](NFCORE_MUNICIPAL_OFFICIAL_CONFIRMATIONS_2026-12-22.md).

## Procedimento de atualização obrigatório por incremento

1. Confirmar main e HEAD atuais, consultar catálogo e manifestos; ler pacotes originais do Drive com deduplicação e SHA-256. Não copiar credenciais/PII, nem presumir pastas vazias por ausência de listagem.
2. Registrar por PR o delta real, nomes/IBGE recém-encerrados (ou nenhum), arquivos materializados, excluídos e pendências externas; manter as comprovações no checkpoint e manifesto do lote. Respostas de prefeitura/provedor só encerram bloqueio com evidência oficial correspondente ao município e competência.
3. Atualizar este cronograma e a fila canônica no mesmo incremento elegível; estados de engenharia e comercial da Master/ledger permanecem distintos. Evitar PRs exclusivas de status e repetir CIs desnecessariamente.
4. CI integral verde, governança, T2 efetiva, autorização específica, merge e CI pós-merge com identidade de árvore; registrar hashes dos HEADs/runs. A CI de HEAD anterior não certifica HEAD novo. Nenhum monitoramento automático; somente consulta pontual autorizada.
5. Os seis lotes estão certificados no recorte documental; [parecer e matriz documental versus operacional](../checkpoints/NFV1_DRIVE_LOTE6_CONSOLIDATED_2026-12-22.md) para revisão humana antes de qualquer atualização dos sites FM/NFCore. Sem deploy ou ativação de provedores.
6. Novas evidências: consolidar lotes maiores sempre que possível, inclusive respostas oficiais recebidas; evitar PR por município salvo necessidade técnica demonstrada.

### Auditoria suplementar dos 116 municípios — 23/12/2026

Base #742 `086f7d27e7357155989bd01f3b84248a37836db9`, pós-merge #4222 e governança #3618 PASS. Três blocos grandes (MG/ES 30, GO/MT/MS 48, CE/PE/AM/PA 38), 116/116 revisados nominalmente; 17 encerramentos anteriores declarados, 12 com escopo consultivo/pin histórico e cinco sem original recuperado; 99 outros pendentes. 106 pastas sem entradas visíveis; 15 binários municipais (14 únicos) e sete compartilhados recuperados. Nenhuma promoção nova; catálogo permanece 128/116/54 e 298/27/38. [Checkpoint](../checkpoints/NFV1_NATIONAL_AUDIT_116_2026-12-23.md) e [matriz nominal](NFCORE_NATIONAL_AUDIT_116_2026-12-23.json). CI #4223, T2 #2145, merge e pós #4230 certificadas. Sem alterar runtime, ledger, bloqueios externos, deploy ou monitoramento automático.

### Respostas municipais — 23/12/2026

#744 integrada em `e9b930b325160560247c3774458fb73867a3685c`, CI #4223, governança #3619, T2 #2145, pós #4230 e governança #3623 PASS. Lote complementar: 24 IBGE da fila de 116; 32 mensagens examinadas; oito anexos conferidos (quatro novos hashes em relação à matriz). Nenhuma promoção: 128/116/54 e 298/27/38 preservados. A matriz de respostas não substitui a comprovação dos pacotes oficiais. [Checkpoint](../checkpoints/NFV1_NATIONAL_MUNICIPAL_REPLIES_2026-12-23.md) e [matriz](NFCORE_NATIONAL_MUNICIPAL_REPLIES_2026-12-23.json). CI #4233, T2 #2153, merge e pós #4235 certificadas. Sem runtime, ativação, deploy ou monitoramento automático.

### Recuperação complementar de fontes oficiais — 23/12/2026

#746 integrada em `658b993c56773150a37fddf13c4f3ce275c351b8`, CI #4233, governança #3625, T2 #2153, pós #4235 e governança #3627 PASS. Revalidação das 116 pastas Drive: 106 sem entradas visíveis e dez com arquivos já conhecidos por nome. Recuperação de fontes oficiais em dez municípios de seis UFs, incluindo quatro originais do pacote oficial de Garanhuns, três artefatos selecionados para materialização. Nenhum município promovido: 298/27/38 e 128/116/54 permanecem. Consultar [checkpoint](../checkpoints/NFV1_NATIONAL_OFFICIAL_SOURCE_RECOVERY_2026-12-23.md) e [matriz](NFCORE_NATIONAL_OFFICIAL_SOURCE_RECOVERY_2026-12-23.json). CI e T2 da candidata ainda pendentes; sem runtime, ledger, ativação, deploy ou monitoramento automático.

### Promoção documental por IBGE — 23/12/2026

Critério aprovado pelo proprietário: exclusividade vigente do Emissor Nacional, com fonte oficial e contrato Nacional já versionado, encerra a auditoria documental de emissão corrente, sem exigir ZIP local, RPS municipal ou evidências operacionais secundárias. Integração ao ADN, emissão restrita ao Simples e datas futuras não equivalem à exclusividade. Preservam-se competência histórica, exceções e bloqueios de autenticação, cancelamento/substituição, assinatura e homologação; nenhuma execução fiscal autorizada.

Candidata histórica da #748, dependente da #747 (HEAD `0f8d6bd32477b4a2df6e0dfc0d83749fafcd73f9`): 25 promoções nominais, placar efetivo **153 auditados / 91 pendentes / 54 rede BR**; 298 IBGEs, 27 UFs, 38 grupos. Baseline histórico 128/116/54 permanece íntegro; consumir `DocumentaryGroup.status_for(ibge)` para status efetivo e `document_status` somente para reconciliação histórica. O anexo de 21/12 é histórico, não uma segunda autoridade. Contrato Nacional 1.02 já arquivado (10 XSDs), somente documental. Sem alterar emissor, gateway, XML, ledger ou ativar provedores. CI/T2/merge próprios estavam pendentes naquele checkpoint; ver integração abaixo. [Checkpoint](../checkpoints/NFV1_NATIONAL_DOCUMENTARY_PROMOTION_2026-12-23.md).

## Integração e pausa aprovada — 23/12/2026

- #747 (fontes oficiais de dez municípios e Garanhuns): merge `6c209edecb467e2f3dbcdf387aaa08bd1de67190`, CI #4236, governança #3628, T2 #2156; pós-merge #4238 e governança #3630 SUCCESS.
- #748 (25 promoções documentais): HEAD `3bc234b1b42c79b22f08168077248f83a015123a`, CI #4239, governança #3631, T2 efetiva #2158 SUCCESS (log confirma bloco completo). Merge `8c6a694838cdd0112c8301fd60e56c40d5cae994`, árvore idêntica `e08be864ad6bb36b7d806894440f0ab399d9a225`; governança pós-merge #3632 SUCCESS, CI integral #4240 SUCCESS, certificação pós-merge registrada.
- CURRENT integrado: 153 auditados / 91 pendentes / 54 rede BR, 298 IBGE / 27 UFs / 38 grupos. Pausa da expansão em massa aprovada pelo proprietário, documentada na #748; lote adicional de seis municípios preservado sem merge na branch `docs/nfcore-national-exclusive-promotions-lote2-20261223`.
- Próxima prioridade: primeira contabilidade piloto, começando pelo gate R2/C1 (NFV1-P05-T03), sem alterar ordem do ledger, sem deploy, ativação fiscal real ou monitoramento automático.

## Checkpoint final certificado e pausa — 23/12/2026

- #748: pós-merge [CI #4240](https://github.com/faabio3131/nf-core-v001/actions/runs/51372597022) e governança #3632 SUCCESS; 25 promoções documentais certificadas.
- #749: preflight e transição documental, HEAD `9a38e03f7ccf6f1866fe861c0e6d5d360c6b7b75`, CI #4242 e #4243 tentativa 2 PASS, governança #3633, T2 efetiva #2162 PASS; merge `ac34c0dd7c0af69953b5bec83d5e939a5f0e669f`, árvore idêntica `f90922ed981853adf1fa64f473d5bb303ab03568`. [Pós-merge #4245](https://github.com/faabio3131/nf-core-v001/actions/runs/51391123656) quality e tenant-rls PASS, governança #3635 PASS. [Certificação final](https://github.com/faabio3131/nf-core-v001/pull/749#issuecomment-8003795332).
- Base observada em 23/12: main `4672a7eadac45d24cb52fe9eef94060d6d119105` após #750 da outra frente, fora desta certificação. Master v4.2 preservado. Nenhum novo ID do ledger promovido.
- **PAUSADO POR DECISÃO DO PROPRIETÁRIO:** 153 auditados / 91 pendentes / 54 rede BR, total de 298 IBGE / 27 UFs / 38 grupos. Retomar municípios específicos sob demanda, com fonte oficial e bloqueios preservados; seis promoções adicionais permanecem preservadas na branch `docs/nfcore-national-exclusive-promotions-lote2-20261223`, sem merge. Não confundir documentação auditada com homologação.
- Piloto contábil: responsabilidade transferida para outra frente. Não iniciar smoke autenticado, criar contas/ambientes, ativar provedor ou executar deploy ou monitoramento automático nesta frente. Próximo gate R2/C1 permanece no cronograma sob responsabilidade da outra frente.
