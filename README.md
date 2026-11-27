Para iniciar: uvicorn app.main:app --reload
P/ testes login/cadastro: http://127.0.0.1:8000/docs

## Cache e limites de requisição

Configure `REDIS_URL` para compartilhar o cache do catálogo público e os
limites do SlowAPI entre processos/workers. Em desenvolvimento, sem essa
variável, o cache usa memória local; em produção ele fica desabilitado até
Redis ser configurado, e os limites permanecem locais a cada worker.
`PUBLIC_CATALOG_CACHE_TTL_SECONDS` define o TTL do catálogo (1 a 300
segundos; padrão 30). Carrinho, perfil e pedidos não são armazenados em cache.

Alterações de produtos e baixa de estoque invalidam a tag pública do catálogo.
Os endpoints de catálogo e operações de maior custo têm limites por IP. Como
esta API usa Supabase/PostgREST, as projeções explícitas e relações embutidas
substituem carregamento ORM; consultas com vários IDs usam filtros `IN` em vez
de consultas repetidas por item.

/routes/profile.py - definir html

melhorar os loggers:
DEBUG: Para informações detalhadas de diagnóstico. Desligado em produção. (Ideal para o seu exemplo de divergência de índices).

INFO: Para eventos importantes de alto nível (ex: "Usuário X realizou login com sucesso", "Iniciando processamento da planilha Y"). Não exagere na quantidade por requisição.

WARNING / ERROR: Para situações anormais que precisam de atenção (ex: falhas de conexão com banco, dados corrompidos).

## Reserva de estoque e reembolsos tardios

Antes de habilitar o checkout com reserva de estoque, aplique `db/add_to_cart_atomic.sql`
e depois `db/checkout_stock_reservations.sql` no projeto Supabase. O checkout
reserva o estoque antes de criar a preferência de pagamento. Reservas expiram
após 30 minutos; aprovações recebidas depois desse prazo são persistidas para
reembolso integral.

Execute o worker de reembolsos como um processo separado da API:

```powershell
python -m app.services.marketplace.refund_worker
```

O processo precisa das mesmas configurações de conexão Supabase com `service_role`
e do token do Mercado Pago usados pela API. Mantenha-o ativo e monitore seus logs:
após 10 tentativas sem sucesso, o reembolso fica em `manual_review` e exige
tratamento operacional.

## Checkout Transparente Mercado Pago (Orders API)

O checkout da API usa a Orders API do Mercado Pago em modo `automatic`.
O frontend `/app` continua sendo apenas uma preview visual: nao coleta
credenciais, nao tokeniza cartoes e nao participa do checkout.

### Configuracao de teste

Configure no ambiente do backend (nao no frontend):

```env
MP_ACCESS_TOKEN=<Access Token de teste da aplicacao Mercado Pago>
MP_WEBHOOK_SECRET=<assinatura secreta de Webhooks, quando configurada>
MELHOR_ENVIO_TOKEN=<token de sandbox do Melhor Envio>
MELHOR_ENVIO_SANDBOX=true
```

Mantenha tambem as variaveis Supabase existentes (`DATABASE_URL`,
`SUPABASE_KEY` e `SUPABASE_SECRET_KEY`). Use as credenciais exibidas no
ambiente **Teste** do painel Mercado Pago; nunca coloque Access Token ou
segredo em respostas, no frontend ou em logs. A Public Key nao e necessaria
para chamar a API pelo Swagger, mas e usada pelo MercadoPago.js para gerar
tokens de cartao.

Antes de testar, aplique `db/mercadopago_orders_checkout.sql` no Supabase,
depois das tabelas `orders` e `idempotency_keys` existentes e das migrations
de reserva de estoque. Em seguida, aplique
`db/checkout_provider_attempt_claim.sql`, que serializa o envio ao provedor
e exige que o pedido tenha uma reserva completa e ainda válida antes de
processar o pagamento. Estas migrations guardam o ID da Order do provedor e
as tentativas idempotentes. A tabela de tentativas tem RLS habilitada e acesso
restrito a `service_role`. Não aplique migrations antes de confirmar o esquema
e o estado atual do banco.

### Teste pelo Swagger (`/docs`)

1. Inicie a API (`uvicorn app.main:app --reload`) e acesse
   `http://127.0.0.1:8000/docs`.
2. Crie ou use uma conta de teste em `POST /auth/register` e `POST /auth/login`.
   Se o Supabase exigir confirmacao do e-mail, confirme antes do login.
3. Copie `access_token` da resposta do login, clique em **Authorize** e informe
   somente `<access_token>` (o Swagger acrescenta o prefixo `Bearer`).
4. Consulte `GET /products` e copie o UUID de um produto ativo. Adicione-o com
   `POST /cart/items`, consulte `GET /cart` e cotacoes com `POST /cart/shipping`.
   O frete exige um token de sandbox do Melhor Envio. Se nao houver produtos,
   crie-os com uma conta vendedora em `POST /seller/products`.
5. Chame `POST /checkout` com o nome exato do servico retornado pela cotacao,
   uma chave nova `Idempotency-Key` e um dos corpos de pagamento abaixo. O total
   e recalculado a partir dos produtos, cupom e frete no backend.
6. Guarde `order_id` da resposta e consulte `GET /order/{id}/payment` para
   atualizar o estado. Para Pix, a resposta inclui QR Code e codigo copia-e-cola.
   Repetir a mesma requisicao exige reutilizar a mesma chave; nao
   reutilize-a com outro corpo.

Corpo base Pix (use `first_name: "APRO"` para o cenario de teste Pix documentado
pelo Mercado Pago):

```json
{
  "destination_cep": "01001-000",
  "shipping_service": "PAC",
  "payment": { "method": "pix" },
  "payer": {
    "email": "comprador-teste@example.com",
    "first_name": "APRO"
  }
}
```

Para cartao, use `payment.method` `credit_card` ou `debit_card`, `payment_method_id`
da bandeira, `installments` e o `token` de uso unico gerado pelo MercadoPago.js.
Nunca envie numero completo ou CVV do cartao para a API. Gere o token com a
Public Key de teste e os dados de cartao de teste da documentacao oficial.
Os nomes de titular `APRO`, `OTHE`, `CONT`, entre outros, selecionam cenarios
de teste documentados.

Boleto nao e um metodo aceito pela API. O schema OpenAPI do endpoint oferece
somente cartao e Pix. Para Pix, a API pede validade de 30 minutos, conforme o
minimo documentado pelo Mercado Pago; a migration amplia a reserva de estoque
para 45 minutos, cobrindo a validade do Pix e o desafio 3DS de cartao (ate
40 minutos).

### Webhooks e fontes oficiais

Para receber atualizacoes fora do Swagger, configure no painel Mercado Pago o
evento **Order (Mercado Pago)** para uma URL HTTPS publica apontando a
`/checkout/webhook` e defina `MP_WEBHOOK_SECRET`. A API valida a assinatura,
consulta `GET /v1/orders/{id}` antes de atualizar o pedido e processa eventos
repetidos idempotentemente. Em desenvolvimento local, use
`GET /order/{id}/payment` para consultar o estado; localhost nao recebe
webhooks externos.

Documentacao oficial:

- [Checkout Transparente com Orders](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/integration-model)
- [Cartoes](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/payment-integration/websites/cards)
- [Pix](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/payment-integration/websites/pix)
- [Teste com cartoes](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/integration-test/cards)
- [Teste com Pix](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/integration-test/pix)
- [Notificacoes Orders](https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders/notifications)