# NFCore NAT — reconciliação de pacotes Drive

Data: 2026-12-21. Base main: 13efe43db866bb240551c7545fe624ecbd0d5d6b. PR #720 independente, CI #4161 em execução na consulta única. Não altera catálogo runtime, configurações de provedores ou schema vigente.

- 30 pastas raiz, 331 subpastas; 295 sem arquivos visíveis pelo conector. 78 relatórios/controles lidos; 165 originais obtidos, 126 hashes distintos.
- 27 referências WSDL/WADL, 24 arquivos únicos preservados; 10 XSD da referência nacional 1.02, ZIP de produção/restrita idêntico. SHA-256 por arquivo e referência no manifesto. XML analisado offline, 5 schemas de entrada compilados offline. O pin runtime existente permanece inalterado.
- 101 hashes adicionais inventariados, não publicados nesta candidata; documentos e exemplos ainda requerem curadoria de dados pessoais e confirmação de completude. Arquivo de cadeia de certificação excluído da ingestão; sem credenciais, certificados ou comunicações pessoais publicados.
- A classificação de encerramento documental do Drive é 7/23 SP e 12/20 MG. As listas de ambos os estados estão no manifesto; esta classificação não substitui homologação, auditoria de vigência ou evidência de execução real. Extrema conserva o pin existente e H01 pendente. As 11 referências nacionais de MG não habilitam roteamento.
- GISS RAR compartilhado já possui hash registrado no repositório, não duplicado. Os WSDLs byte-idênticos de SCS e Suzano são referenciados a um único caminho. Os demais contratos são evidências adicionais, não autoridade.
- SP permanece requires_br_network_check, MG docs_ready_audit_pending; os demais bloqueios e 298 códigos/27 UFs/38 grupos ficam inalterados. Aguardam respostas municipais, validação de rede BR, autenticação e homologação quando aplicáveis.
- Sem deploy, transmissão, ativação ou monitoramento automático. Próximo passo: CI integral desta candidata, T2 efetiva quando verde e merge somente mediante autorização; continuar reconciliação de originais e recuperar pastas sem conteúdo visível.
