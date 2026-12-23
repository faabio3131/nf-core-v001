# NFCore — fila municipal de evidências operacionais (21/12/2026)

Base main `61f954b86c55c17efbb0f990426278ae20b12119`; candidata #715.
Escopo consultivo: 298 códigos IBGE, 27 UFs, 38 grupos. Nenhum provider ativado.
CI do HEAD anterior #4149 e Governança #3547 PASS; os novos arquivos exigem CI própria.

## CURRENT — 22/12/2026

O parágrafo de base acima é histórico da #715. Controle de continuidade: [cronograma documental dos seis lotes](NFCORE_NATIONAL_DOCUMENTARY_EXECUTION_SCHEDULE_2026-12-22.md). Main `ad32e486ca874204f15390828bb5358a795e2b83`: lotes 1 (#728) e 2 (#730) com CI pós-merge #4181/#4189 PASS; 123 municípios reconciliados nos dois primeiros lotes e 11/11 evidências residuais Lote 2 materializadas. Lote 3 (#732, 49 municípios) integrado e certificado; CI #4193, governança #3591, T2 #2105, pós-merge #4195 e governança #3593 PASS. Subtotal lotes 1–3: 172/298. Lote 4 (84 municípios, #733) integrado na main em `a81ed25`; CI #4196, governança #3594 e completude #2109 PASS no HEAD `cde69b4`; pós-merge CI #4199 e governança #3596 PASS. Subtotal lotes 1–4: 256/298. Lote 5 #735 (42 municípios) integrado com CI #4204, gov #3601 e T2 #2118 PASS, pós #4208 e gov #3605 PASS; Total certificado: 298/298 na main. Lote 6: #739 integrada em 455ed7c5d953d9809e22890d2c8b5bb78f5fad54; CI #4212, governança #3609 e T2 efetiva #2129 PASS; pós-merge #4215 e governança #3611 PASS. Confirmações oficiais por e-mail de 22/12 (Ipojuca, Abreu e Lima, Navegantes, Cachoeirinha, Três Lagoas) em [registro próprio](NFCORE_MUNICIPAL_OFFICIAL_CONFIRMATIONS_2026-12-22.md), sem promoção de status. Mantidos 52 docs_audited, 26 docs_ready_audit_pending e seis PI requires_br_network_check no recorte Nordeste. Nenhum status municipal promovido, lista nominal abaixo permanece válida pelo catálogo CURRENT. Os seis lotes estão certificados no recorte documental. O próximo gate é a revisão humana da matriz documental versus operacional; não confundir reconciliação documental com cobertura operacional ou homologação.

## Reconciliação de contagem

- `docs_ready_audit_pending`: 9 UFs, 13 grupos, 116 municípios.
  A referência a oito UFs não corresponde ao catálogo real: ES e PE têm onda 1
  auditada e onda 2 pendente, assim como os demais grupos pendentes abaixo.
  Não promover nem rebaixar células para forçar uma contagem.
- `requires_br_network_check`: 7 UFs, 7 grupos, 54 municípios.
- `docs_audited`: 18 grupos, 128 municípios (auditoria documental não implica
  contrato operacional, autenticação, assinatura, homologação ou comercialização).
- A fila de verificação dos cinco campos operacionais ainda abrange todos os 298,
  inclusive grupos auditados, pois não há prova integral de todos os campos.

## Evidência por campo

O JSON consultivo `runtime/official/national_municipal_evidence_20261221.json`
é anexado ao catálogo canônico por nome e SHA-256, sem alterar o tipo
de retorno do catálogo ou o resolver durável. Há um registro por código IBGE.
Foram lidos 76 resumos/pendências de cobertura no Drive, confrontados com os
códigos; a fonte SP-22 está no GitHub. Cajamar usa dossiê canônico de operação.
A presença do código no documento prova rastreabilidade, não validade do contrato.

- 72 municípios têm pistas de canal documental, inclusive os novos polos Onda 2
  e as referências SP anteriores. São pistas **não verificadas operacionalmente**;
  divergências permanecem sem decisão; `reported_dual_routing` é somente relato.
- Salto: comunicado municipal arquivado confirma canal Nacional desde 01/01/2026;
  Decreto 319/2025 integral não localizado; recorte temporal explícito.
- Louveira: recorte PJ/CNPJ, prazo até 15 do mês seguinte, conforme transcrição
  arquivada da Lei 3023/2025 e dossiê canônico. A fonte integral e o canal PF
  seguem pendentes, sem inferir roteamento duplo por regime.
- Santos: PDF do Decreto 10324/2024 art. 21 lido, prazo até dia 10 do mês seguinte;
  vigência posterior e operação municipal não certificadas.
- Série/tipo RPS e arredondamento não preenchidos por ausência de evidência
  específica conferida nesta rodada. Nenhum default presumido.
- As observações têm escopo e fonte explícitos. `null` indica não comprovado
  neste levantamento. Todos os 298 registros mantêm `is_runtime_authority: false`.
  Res. CGSN 191/2026 é contexto de pesquisa por regime/competência, não seleção
  automática de provedor ou autorização fiscal. Nenhuma alíquota ou URL inventada.

## Lista exata de pendências por grupo

### Auditoria documental pendente

- **AM (6):** Manaus (1302603); Coari (1301209); Itacoatiara (1301902); Manacapuru (1302504); Parintins (1303403); Tefé (1304203).
- **CE (16):** Fortaleza (2304400); Caucaia (2303709); Maracanaú (2307650); Juazeiro do Norte (2307304); Sobral (2312908); Eusébio (2304285); Crato (2304202); Aquiraz (2301000); Iguatu (2305506); Itapipoca (2306405); Horizonte (2305233); Tianguá (2313401); Maranguape (2307700); Aracati (2301109); Russas (2311801); São Gonçalo do Amarante (2312403).
- **ES (10):** Aracruz (3200607); Viana (3205101); Colatina (3201506); São Mateus (3204906); Guarapari (3202405); Nova Venécia (3203908); Santa Maria de Jetibá (3204559); Castelo (3201407); Barra de São Francisco (3200904); Domingos Martins (3201902).
- **GO (16):** Goiânia (5208707); Aparecida de Goiânia (5201405); Anápolis (5201108); Rio Verde (5218805); Luziânia (5212501); Valparaíso de Goiás (5221858); Catalão (5205109); Jataí (5211909); Itumbiara (5211503); Senador Canedo (5220454); Trindade (5221403); Formosa (5208004); Águas Lindas de Goiás (5200258); Caldas Novas (5204508); Cristalina (5206206); Mineiros (5213103).
- **MG (20):** Belo Horizonte (3106200); Betim (3106705); Contagem (3118601); Nova Lima (3144805); Uberlândia (3170206); Uberaba (3170107); Juiz de Fora (3136702); Ipatinga (3131307); Pouso Alegre (3152501); Poços de Caldas (3151800); Varginha (3170701); Sete Lagoas (3167202); Montes Claros (3143302); Divinópolis (3122306); Araxá (3104007); Governador Valadares (3127701); Patos de Minas (3148004); Congonhas (3118007); Itabira (3131703); Extrema (3125101).
- **MS (16):** Campo Grande (5002704); Dourados (5003702); Três Lagoas (5008305); Corumbá (5003207); Ponta Porã (5006606); Naviraí (5005707); Maracaju (5005400); Nova Andradina (5006200); Rio Brilhante (5007208); Selvíria (5007802); Costa Rica (5003256); Sidrolândia (5007901); Aparecida do Taboado (5001003); Nova Alvorada do Sul (5006002); Chapadão do Sul (5002951); São Gabriel do Oeste (5007695).
- **MT (16):** Cuiabá (5103403); Várzea Grande (5108402); Rondonópolis (5107602); Sinop (5107909); Sorriso (5107925); Lucas do Rio Verde (5105259); Primavera do Leste (5107040); Nova Mutum (5106224); Tangará da Serra (5107958); Campo Novo do Parecis (5102637); Campo Verde (5102678); Pontes e Lacerda (5106752); Sapezal (5107875); Barra do Garças (5101803); Diamantino (5103502); Cáceres (5102504).
- **PA (6):** Belém (1501402); Ananindeua (1500800); Santarém (1506807); Marabá (1504208); Parauapebas (1505536); Barcarena (1501303).
- **PE (10):** Ipojuca (2607208); Goiana (2606200); Paulista (2610707); Vitória de Santo Antão (2616407); Igarassu (2606804); Belo Jardim (2601706); Garanhuns (2606002); Itapissuma (2607752); Camaragibe (2603454); Abreu e Lima (2600054).

### Confirmação em rede BR

- **AC (6):** Rio Branco (1200401); Cruzeiro do Sul (1200203); Epitaciolândia (1200252); Brasiléia (1200104); Tarauacá (1200609); Sena Madureira (1200500).
- **AP (6):** Macapá (1600303); Santana (1600600); Laranjal do Jari (1600279); Oiapoque (1600501); Mazagão (1600402); Porto Grande (1600535).
- **DF (1):** Brasília (5300108).
- **PI (6):** Teresina (2211001); Parnaíba (2207702); Picos (2208007); Floriano (2203909); Piripiri (2208403); Campo Maior (2202208).
- **RO (6):** Porto Velho (1100205); Ji-Paraná (1100122); Vilhena (1100304); Ariquemes (1100023); Cacoal (1100049); Jaru (1100114).
- **RR (6):** Boa Vista (1400100); Rorainópolis (1400472); Alto Alegre (1400050); Bonfim (1400159); Caracaraí (1400209); Mucajaí (1400308).
- **SP (23):** Barueri (3505708); Santana de Parnaíba (3547304); Osasco (3534401); Jundiaí (3525904); Itu (3523909); Guarujá (3518701); Santos (3548500); Guarulhos (3518800); São Vicente (3551009); Valinhos (3556206); Louveira (3527306); Salto (3545209); Monte Mor (3531803); São Paulo (3550308); Campinas (3509502); Sorocaba (3552205); São Caetano do Sul (3548807); Suzano (3552502); Itapevi (3522505); Jandira (3525003); Mairiporã (3528502); Arujá (3503901); Cajamar (3509205).

## Gates

Validação isolada do parser e anexo PASS (298 registros, SHA do JSON e IBGE, grupos anteriores inalterados, sete recusas negativas, sintaxe dos testes). Pytest/Ruff indisponíveis no executor; CI integral no novo HEAD e T2 efetiva pendentes. Sem alteração nos caminhos protegidos, deploy, homologação ou monitoramento automático.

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
