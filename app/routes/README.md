# Rotas HTTP

Este pacote converte requests em chamadas dos serviços e define o contrato
HTTP, autenticação e rate limits. A referência completa, com exemplos de
checkout e configuração, está no [README da raiz](../../README.md#api-http).
O OpenAPI é publicado em `/openapi.json` e `/docs`.

## Acesso

- **Público:** sem Bearer token.
- **Cliente:** qualquer usuário autenticado (`customer`, `seller` ou `admin`);
  os serviços restringem dados ao proprietário.
- **Vendedor:** role `seller` (2) ou `admin` (3).
- **Admin:** role `admin` (3).
- O checkout usa `Authorization: Bearer <token>` e `Idempotency-Key`.
- Rate limits são por IP e podem usar Redis compartilhado.

## Autenticação

| Método | Caminho | Acesso | Request / resultado |
|---|---|---|---|
| POST | `/auth/register` | Público, 5/min | `email`, `password`, `name`, `username`, `curso`, `birthday`; registra perfil e sessão ou solicita confirmação. |
| POST | `/auth/login` | Público, 10/min | `email`, `password`; retorna access/refresh tokens, expiração, ID e nome de exibição. |
| POST | `/auth/refresh` | Público, 30/min | `refresh_token`; renova a sessão. |
| GET | `/auth/confirm` | Público, 20/min | Query `token_hash`, `type`, `next`; verifica OTP, então redireciona ou responde JSON segundo `Accept`. |
| POST | `/auth/logout` | Cliente | Invalida refresh/access tokens; `204`. |
| GET | `/auth/confirmed` | Página interna | Oculta do OpenAPI; exige token de página temporário. |

O nome de usuário aceita 4–32 letras/números/`_`/`.`. A senha exige ao menos
8 caracteres, uma letra e um número. O login usa erro genérico para não
revelar se uma conta existe. A URL `next` na confirmação só aceita caminho
relativo seguro ou origem permitida.

## Perfil

Todas as rotas abaixo exigem autenticação.

| Método | Caminho | Request / resultado |
|---|---|---|
| GET | `/profile/me` | Perfil do usuário atual: `id`, `name`, `username`, `curso`, `avatar_url`, `role`. |
| PATCH | `/profile/me` | Atualização parcial dos campos de perfil; conflitos de username retornam `409`. |

## Marketplace

| Método | Caminho | Acesso | Observações |
|---|---|---|---|
| GET | `/products?cursor=` | Público | Feed paginado e cacheável; cursor opaco. |
| GET | `/product/{id}` | Público | Detalhe por UUID. |
| GET | `/cart` | Cliente | Carrinho do usuário atual. |
| POST | `/cart/items` | Cliente | `product_id`, `quantity` (1–99). |
| GET/PATCH/DELETE | `/cart/items/{id}` | Cliente | Consultar/alterar/remover item próprio. |
| POST | `/cart/shipping` | Cliente | `destination_cep`; devolve opções de frete. |
| GET | `/cart/cupom/{cod}` | Cliente | Valida cupom contra o subtotal. |
| POST | `/checkout` | Cliente | Requer header `Idempotency-Key`; cartão tokenizado ou Pix. |
| POST | `/checkout/webhook` | Mercado Pago | Não consta no OpenAPI; exige assinatura válida e sincroniza a Order. |
| GET | `/orders` | Cliente | Lista os pedidos próprios. |
| GET | `/order/{id}` | Dono/admin | Pedido e itens. |
| GET | `/order/{id}/status` | Dono/admin | Status e histórico de tracking. |
| GET | `/order/{id}/payment` | Dono/admin | Atualiza estado consultando o Mercado Pago. |
| PATCH | `/order/{id}/status` | Vendedor/admin | Altera estado e tracking, respeitando ownership/transições. |
| POST | `/orders/{id}/return` | Cliente | Abre ticket `troca` ou `devolucao` após envio. |
| GET/POST | `/seller/products` | Vendedor/admin | Lista/cria produtos do vendedor. |
| PATCH | `/seller/product/{id}` | Vendedor/admin | Atualiza produto; vendedor só altera o próprio. |
| DELETE | `/seller/products/{id}` | Vendedor/admin | Soft delete via `active=false`. |
| GET | `/seller/orders` | Vendedor/admin | Pedidos contendo itens do vendedor. |

O checkout reserva estoque de modo atômico, recalcula o valor no backend e
reutiliza a mesma resposta para replay idempotente. Os detalhes de request,
campos dos schemas, status e integração encontram-se no
[README principal](../../README.md#marketplace).

## PDF e Google Sheets

| Método | Caminho | Acesso | Observações |
|---|---|---|---|
| POST | `/api-sheets/presets` | Público | Nomes dos presets disponíveis. |
| GET | `/api-sheets/pdf-types` | Público | Tipos `1` (extrato) e `2` (relatório de vendas). |
| POST | `/api-sheets/process-preset` | Admin | Query `preset_name`, `pdf_type`; multipart PDF; sincroniza preset. |
| POST | `/api-sheets/process-advanced` | Admin | Query `sheet_id`, `worksheet_name`, `pdf_type`; multipart PDF, `column_configs` JSON e `start_row?`. |
| GET | `/api-sheets/api/transactions` | Público | Cache em memória; query `limit` 1–500 e `offset`. |

Rotas de processamento retornam `ProcessResult`; problemas de validação são
`400`, indisponibilidade de transporte Google `503`. A última rota de leitura
é local ao processo e não constitui histórico persistente. Veja
[serviço Sheets](../services/sheets/README.md).

## Outras rotas públicas

- `GET /api/health`: estado e versão.
- `GET /`: página inicial HTML.
- `GET /app` e `/app/{path}`: fallback do SPA compilado; `503` quando não há build.
- `GET /robots.txt` e `/sitemap.xml`: recursos SEO; o sitemap lista a página
  inicial e o robots.txt exclui endpoints, documentação e áreas do aplicativo
  do rastreamento.

