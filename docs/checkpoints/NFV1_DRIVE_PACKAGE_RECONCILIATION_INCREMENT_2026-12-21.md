# Incremento — identificação e curadoria de 101 originais

Base da PR #721: 7781fe7fc1b70602907050ea08be86a552026cc5; CI #4162 PASS no HEAD anterior. Mantidos os 101 SHA-256 históricos para compatibilidade; other_original_records acrescenta nome, pacote, município IBGE quando aplicável, tipo documental, status e aliases deduplicados. Não altera as fontes runtime, nem o inventário 298 / 27 UFs / 38 grupos.

101 registros únicos / 136 referências de origem, das quais 35 duplicadas. Prioridade: 43 SP, 4 MG pendentes; 33 SP/MG documentalmente encerrados; 17 referências nacionais comuns; 4 outras UFs. Referências nacionais não recebem IBGE fictício. Status de arquivo e estado documental do município são distintos.

21/47 prioritários com observação documental (nove do checkpoint #722, mais doze deste incremento em Barueri, Campinas, Santos e Guarulhos). Sete XML, incluindo dois prioritários de Cajamar, foram excluídos cautelarmente da publicação por apresentarem campos potencialmente pessoais preenchidos. Não foi verificada a natureza real ou fictícia desses valores. Restam 24 prioritários sem revisão, além dos dois em quarentena. Nenhum original bruto adicional publicado. Nenhum município promovido de pendente para encerrado; 19/43 originalmente declarados no Drive preservados, com 24 pendências externas.

Sem deploy, transmissão, habilitação de provedor, monitoramento automático ou alteração das áreas runtime. Teste direcionado verifica cobertura exata de hashes, escopo e aliases.
