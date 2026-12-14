# ERP-12C — SAP S/4HANA

14/12/2026 · feat/nfcore-erp12c-s4hana · base 7bee172e5901679bb08d46e2250cab92d7471f03 · IMPLEMENTED_NOT_CERTIFIED

2025 FPS01 on-premise ou Private Edition. Sales Order A2X com itens expandidos, empresa e organização de vendas atestadas. Pedido OR em BRL. Exigir evidência independente vinculada ao hash de que os itens estão completos e aceitos e o líquido coincide com o bruto sem ajustes. Conferir centavos, quantidades e total. Retorno restrito a PurchaseOrderByCustomer. Public Edition e IDoc fora do contrato.

## Execução e aceite

O contrato parcial e as referências SAP estão em src/kordena_fiscal/integrations/erp_contracts/saps4-reviewed-subset.json. Conferir a versão e o hash do XML de metadados OData 4.0. Configurar pela autoridade ERP com MFA, CSRF e revisão esperada em homologação. Injetar verificador e simulador internos. A leitura validada alimenta ERP-06 com assinatura, idempotência e outbox. O PATCH simulado exige permissão, ETag e aprovação específica dos hashes da leitura e alteração. A reserva é consumida antes da chamada. Se houver dúvida, reconciliar a leitura e exigir nova aprovação para nova tentativa.

Executar python -m pytest tests/contracts/test_saps4.py em SQLite e PostgreSQL. Conferir rejeição de dados ambíguos, revogação, isolamento, replay e perda de resposta. Aguardar CI, governança e T2 por produto. Exigir autorização e certificação pós-merge das duas PRs antes da ERP-13. Para desativar, revogar a instalação pela mesma autoridade.

## Limites

Dados e atestações sintéticos. Autenticação SAP real, metadados e permissões do cliente, transporte TLS e homologação externa NÃO COMPROVADOS. Sem credenciais reais, emissão fiscal, migration ou deploy.
