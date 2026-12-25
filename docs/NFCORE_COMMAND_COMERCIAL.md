# NFCore vendido só pelo FM Command + Cakto (Bloco Comercial 1)

Decisão do proprietário em 25/12/2026: o NFCore é vendido 100% pelo FM Command
com a Cakto. A venda direta Cakto → NFCore foi desligada (PR #757).

## Fluxo

1. O site ou o portal cria a aquisição no NFCore (`/v1/commercial/acquisitions`
   assinado, ou a rota pública), com plano, preço, e-mail e razão social.
2. Com `NFCORE_COMMERCIAL_CHECKOUT_PROVIDER=command`, o NFCore devolve uma URL do
   checkout do Command assinada por HMAC (`runtime/command_checkout.py`):
   `<NFCORE_COMMAND_CHECKOUT_BASE_URL>?plan=&price=&acq=&exp=&kid=&sig=`.
   - `sig = hex(HMAC-SHA256(segredo, "nfcore.command.checkout.v1|kid|acq|plan|price|exp"))`
   - validade de 30 minutos; o segredo (`NFCORE_COMMAND_CHECKOUT_SECRET_BASE64`,
     no mínimo 32 bytes) é o mesmo configurado no Command.
3. O Command confere a assinatura, cria a sua assinatura interna (UUID) ligada à
   aquisição e redireciona para a oferta Cakto do plano com `sck=<UUID>`.
4. O webhook Cakto chega ao Command, que envia o evento assinado para
   `POST /v1/commercial/command/events` do NFCore (cabeçalho `X-NFCore-Signature:
   t=<unix>,kid=<chave>,v1=<hex HMAC-SHA256(segredo, "<t>.<corpo>")>`).

## Eventos do contrato v1

Campos fixos: `version`, `event_id`, `event_type`, `occurred_at`, `product_id`,
`environment`, `command_customer_id`, `command_subscription_id`,
`command_invoice_id`, `acquisition_id`, `plan_id`, `price_id`.

| Evento | Efeito no NFCore |
|---|---|
| `sale_confirmed`, `subscription_activated` | abre a compra e a ativação |
| `subscription_renewed`, `subscription_recovered` | assinatura ativa, novo período pago |
| `subscription_payment_late` | carência (`grace`) |
| `subscription_paused` | suspensa: novas emissões bloqueadas |
| `subscription_canceled`, `refund_confirmed`, `chargeback_confirmed` | cancelada: novas emissões e novos CNPJs bloqueados (PR #759) |
| `subscription_plan_changed` | troca de plano: novo `plan_id`/`price_id`, cotas e direitos do plano novo, períodos pagos e uso preservados |

Depois de uma troca de plano, os eventos seguintes precisam trazer o plano novo.
A troca só é aceita para assinatura ativa ou em carência, para um plano e preço
habilitados na precificação publicada.

Consulta e download de documentos já emitidos continuam liberados após a
revogação, por causa da retenção fiscal.
