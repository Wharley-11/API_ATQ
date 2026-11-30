# Serviços do marketplace

Este módulo contém a lógica do catálogo, carrinho, frete, cupons, checkout,
pedidos, devoluções e ferramentas operacionais. As rotas e payloads HTTP estão
em [app/routes](../../routes/README.md#marketplace) e no
[README da raiz](../../../README.md#marketplace).

## Arquivos

| Arquivo | Responsabilidade |
|---|---|
| `client.py` | Orquestra operações Supabase, cache do catálogo, carrinho, cupons, checkout, sincronização de pagamentos, pedidos e produtos de vendedor. |
| `payments.py` | Cliente Mercado Pago Orders API, consulta/reembolso e verificação HMAC do webhook. |
| `shipping.py` | Validação/enriquecimento ViaCEP e cotação Melhor Envio. |
| `refund_worker.py` | Processo independente que busca reembolsos tardios, tenta executá-los e agenda novas tentativas/revisão manual. |

## Fluxo de compra

1. O cliente pede cotação com `POST /cart/shipping`; produtos, dimensões,
   quantidade e valor segurado vêm do banco, não do request.
2. `POST /checkout` exige `Idempotency-Key`, calcula fingerprint do corpo e
   recusa usar a mesma chave com payload diferente.
3. O serviço lê o carrinho, revalida opção de frete/cupom e recalcula total.
4. Registra pedido e itens, grava histórico e executa RPC para reservar
   estoque atomicamente.
5. Uma RPC serializa o envio ao Mercado Pago; a Orders API recebe chave
   idempotente associada ao pedido local.
6. Resposta de provedor é validada quanto a ID, referência externa, valor e
   moeda antes de atualizar o estado.
7. Webhook assinado ou `GET /order/{id}/payment` consulta o provedor; RPC
   finaliza reserva/estoque. Eventos repetidos são tratados idempotentemente.

Em erro de rede incerto, o cliente deve reenviar o mesmo corpo com a mesma
chave; não inicie tentativa paralela com nova chave sem consultar o pedido.
Produtos e estoque invalidam a tag de cache do feed público.

## Status, ownership e devolução

Pedidos são filtrados pelo usuário autenticado. Admin pode consultar pedidos
de outros usuários; vendedor só vê fulfillment com produtos próprios e só
altera pedidos que contenham item seu. A transição de vendedor é
`paid → processing → shipped → delivered`; o status `paid` só é definido pelo
fluxo verificado do provedor.

Devoluções/trocas só podem ser abertas após o pedido ser enviado ou entregue.
O ticket é persistido e notificado por e-mail. Veja
[serviço de suporte](../support/README.md).

## Dependências externas e variáveis

- `MP_ACCESS_TOKEN` para Orders API; `MP_WEBHOOK_SECRET` para a assinatura.
- `MELHOR_ENVIO_TOKEN` e `MELHOR_ENVIO_SANDBOX` para cotações.
- `SUPABASE_SECRET_KEY` para as RPCs e registros administrativos.
- `REDIS_URL` opcional para cache compartilhado.
- Variáveis SMTP/Resend e e-mail de suporte para tickets.

Pix solicita validade de 30 minutos; a reserva deve cobrir o prazo configurado
na migration, incluindo o desafio 3DS. O worker deve rodar como processo
separado e ser monitorado; após dez tentativas, o caso exige revisão manual.

## Contrato API do módulo

`GET /products` é público e retorna página com cursor; leitura de produto é
pública. Carrinho, frete, cupom, checkout, pedidos e devolução exigem Bearer
token. Rotas `/seller/*` exigem role 2+. O checkout aceita Pix ou cartão
tokenizado (nunca PAN/CVV), retorna ID do pedido e dados de pagamento, e
requer header `Idempotency-Key`. O endpoint `/checkout/webhook` é público,
oculto do OpenAPI e valida a assinatura antes de consultar estado no provedor.

## Banco e testes

O serviço depende de tabelas do marketplace, tentativas de checkout, reservas
de estoque e RPCs. A sequência de migrations e as tabelas estão descritas em
[db/README.md](../../../db/README.md). Os testes relevantes estão em
`tests/test_marketplace_*.py` e `tests/test_checkout_*migration.py`.

