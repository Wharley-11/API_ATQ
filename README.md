# ATQ API

API REST da plataforma ATQ/Alcateia, construída com FastAPI, Pydantic e
Supabase. O backend reúne autenticação e perfis, marketplace e checkout,
processamento de extratos PDF para Google Sheets, páginas públicas e um worker
separado para reembolsos de pagamentos tardios.

> **Frontends:** `/app` continua servindo a prévia demonstrativa Alcateia. Uma
> prévia administrativa separada e opcional está em `frontend/src/admin-preview`;
> ela reutiliza a navegação visual do app, chama apenas rotas existentes da API
> e fica desativada por padrão. Consulte
> [Prévia administrativa](#prévia-administrativa).

## Índice

- [Visão geral](#visão-geral)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Preparar e executar](#preparar-e-executar)
- [Configuração](#configuração)
- [API HTTP](#api-http)
- [Autenticação e autorização](#autenticação-e-autorização)
- [Prévia administrativa](#prévia-administrativa)
- [Marketplace e checkout](#marketplace-e-checkout)
- [Processamento de PDFs e Google Sheets](#processamento-de-pdfs-e-google-sheets)
- [Banco de dados e migrations](#banco-de-dados-e-migrations)
- [Testes](#testes)
- [Guias por seção](#guias-por-seção)

## Visão geral

- **FastAPI** publica os endpoints e o contrato OpenAPI em `/docs` e
  `/openapi.json`.
- **Supabase Auth/PostgREST** gerencia contas e persiste perfis, catálogo,
  carrinhos, pedidos, posts, comentários, likes e histórico. A API usa clientes
  assíncronos inicializados no ciclo de vida da aplicação e clientes
  request-scoped para operações sociais autenticadas.
- **Mercado Pago Orders API** cria e consulta pagamentos por cartão tokenizado
  ou Pix. Webhooks assinados atualizam o pedido; o total é sempre recalculado
  no servidor.
- **Melhor Envio** e **ViaCEP** fornecem cotações e validação/enriquecimento
  de CEP.
- **PyPDF2 e Google Sheets** extraem transações de PDFs e sincronizam os
  resultados com planilhas autorizadas.
- **Redis** é opcional para compartilhar cache do catálogo e limites entre
  workers. Sem Redis, o cache é local em desenvolvimento e desabilitado em
  produção.

## Estrutura do projeto

```text
app/
  main.py                 inicialização, middleware, handlers e montagem das rotas
  config.py               settings, clients Supabase e cache no lifespan
  routes/                 endpoints HTTP
  schemas/                contratos e validação Pydantic
  services/               regras de negócio e integrações externas
  templates/              HTML, CSS e JavaScript servidos pelo backend
  utils/                  autenticação, dependências, erros e cache
db/                       scripts SQL de migrations do Supabase
frontend/                 aplicação React demonstrativa servida em /app
tests/                    testes automatizados do backend e das migrations
```

O diretório `app/models/` está reservado, mas atualmente não contém modelos.
As consultas ao banco são feitas por Supabase/PostgREST, não por ORM. Os guias
em cada seção descrevem os módulos e responsabilidades:
[app](app/README.md), [rotas](app/routes/README.md),
[schemas](app/schemas/README.md), [serviços](app/services/README.md),
[utilitários](app/utils/README.md), [templates](app/templates/README.md),
[testes](tests/README.md) e [migrations](db/README.md).

## Preparar e executar

Requer Python 3.10 ou superior. A partir da raiz:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Crie um `.env` na raiz com as variáveis obrigatórias indicadas em
[Configuração](#configuração). Inicie a API:

```powershell
uvicorn app.main:app --reload
```

Endereços locais:

| Recurso | URL |
|---|---|
| Swagger / OpenAPI interativo | `http://127.0.0.1:8000/docs` |
| ReDoc | `http://127.0.0.1:8000/redoc` |
| Health check | `http://127.0.0.1:8000/api/health` |
| Página pública | `http://127.0.0.1:8000/` |
| Prévia React (se compilada) | `http://127.0.0.1:8000/app` |

O processo de reembolsos tardios é independente da API e deve usar as mesmas
variáveis de ambiente:

```powershell
python -m app.services.marketplace.refund_worker
```

## Configuração

As configurações são carregadas do `.env` da raiz e também podem ser fornecidas
como variáveis de ambiente. Não versione o `.env`, chaves de serviço,
credenciais de pagamento ou o arquivo de credenciais Google.

| Variável | Obrigatória | Finalidade |
|---|---:|---|
| `DATABASE_URL` | Sim | URL do projeto Supabase. |
| `SUPABASE_KEY` | Sim | Chave anon/publishable usada pelo client sujeito a RLS. |
| `SUPABASE_SECRET_KEY` | Sim | `service_role`, somente no backend para operações privilegiadas. |
| `SUPABASE_JWT_SECRET` | Não | Segredo HS256 legado. Vazio usa as chaves públicas JWKS do Supabase. |
| `ENVIRONMENT` | Não | `development` por padrão; `production` ativa HSTS e muda o cache sem Redis. |
| `DEBUG` | Não | Flag de diagnóstico exposta no health check. |
| `CORS_ALLOWED_ORIGINS` | Não | Lista JSON de origens adicionais, por exemplo `["https://app.example.com"]`. A API também inclui origens configuradas no código. |
| `PUBLIC_BASE_URL` | Não | URL pública usada em `robots.txt` e `sitemap.xml`. |
| `AUTH_ACTION_REDIRECT_URL` | Para ações de conta | Destino fixo dos e-mails de recuperação de senha e confirmação de e-mail; deve constar na allowlist Redirect URLs do Supabase. |
| `REDIS_URL` | Não | Redis para cache e limites de requisição compartilhados entre processos. |
| `PUBLIC_CATALOG_CACHE_TTL_SECONDS` | Não | TTL do catálogo público, de 1 a 300 segundos; padrão 30. |
| `POST_TITLE_MAX_LENGTH` | Não | Limite de título (padrão 150, máximo 1000). |
| `POST_SUBTITLE_MAX_LENGTH` | Não | Limite de subtítulo (padrão 250, máximo 2000). |
| `POST_CONTENT_MAX_LENGTH` | Não | Limite de conteúdo antes/depois da sanitização (padrão 50000, máximo 200000). |
| `POST_IMAGE_MAX_BYTES` | Não | Limite de imagem (padrão 10 MiB, máximo 100 MiB). |
| `POST_GIF_MAX_BYTES` | Não | Limite de GIF (padrão 20 MiB, máximo 100 MiB). |
| `POST_VIDEO_MAX_BYTES` | Não | Limite de vídeo (padrão 100 MiB, máximo 100 MiB). |
| `POST_COVER_SIGNED_URL_SECONDS` | Não | Validade de URLs assinadas de leitura (padrão 900 s, intervalo 60–3600). |
| `MP_ACCESS_TOKEN` | Para pagamentos | Access token do Mercado Pago mantido no servidor. |
| `MP_WEBHOOK_SECRET` | Para validar webhooks | Segredo usado para validar `x-signature`. |
| `MELHOR_ENVIO_TOKEN` | Para frete | Token da API Melhor Envio. |
| `MELHOR_ENVIO_SANDBOX` | Não | Usa sandbox por padrão; use `false` para produção. |
| `MELHOR_ENVIO_CONTACT_EMAIL` | Não | Campo configurado para contato da integração. |
| `SUPPORT_EMAIL` | Não | Destinatário dos tickets de troca/devolução. |
| `RESEND_API_KEY` | Não | Preferencial para e-mail de suporte; se vazio, a implementação tenta SMTP. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | Se SMTP | Configuração do fallback SMTP. |
| `GOOGLE_CREDENTIALS_FILE` | Para Sheets | Caminho para a credencial JSON de service account; padrão `credentials.json`. |

Configure também as migrations e políticas de RLS do Supabase antes de habilitar
as operações correspondentes. A chave `service_role` ignora RLS e nunca pode
ser enviada ao cliente.

## API HTTP

Todos os caminhos abaixo são relativos à origem da API. Salvo indicação
contrária, erros são JSON; requisições inválidas retornam `422`, ausência de
autenticação `401`, falta de permissão `403`, limite excedido `429` e falhas
inesperadas `500`. Os detalhes do contrato validado estão no Swagger.

### Saúde e páginas públicas

| Método e caminho | Acesso | Descrição |
|---|---|---|
| `GET /api/health` | Público | Retorna estado, identificador do serviço, versão e flag `debug`. |
| `GET /` | Público | Página HTML de apresentação. |
| `GET /app`, `GET /app/{path}` | Público | Serve o SPA compilado; retorna `503` se `frontend/dist/index.html` não existir. |
| `GET /robots.txt` | Público | Instruções de rastreamento; exclui endpoints, documentação e áreas do aplicativo. |
| `GET /sitemap.xml` | Público | Sitemap de páginas públicas; não lista endpoints de API nem `/app`. |

O app e a prévia administrativa fazem uma chamada imediata a `/api/health` e
repetem a verificação a cada cinco minutos enquanto a página estiver aberta.
Na prévia administrativa, o BFF encaminha esse health check à API e devolve
somente um status genérico; a rota também permanece desativada quando
`ADMIN_PREVIEW_ENABLED` está falso.

Os handlers globais preservam respostas JSON para clientes HTTP e renderizam
HTML para páginas de navegador. `404`, `401`, `403`, `422` e `500` usam os
templates apropriados quando a rota/negociação pede HTML. Exceções inesperadas
são registradas no servidor, sem expor detalhes internos na resposta.

### Autenticação — `/auth`

| Método e caminho | Acesso | Contrato e resultado |
|---|---|---|
| `POST /auth/register` | Público; 5/min por IP | JSON: `email`, `password`, `name`, `username`, `curso`, `birthday` (`YYYY-MM-DD`). Cria conta e perfil; retorna tokens se houver sessão (`201`) ou informa confirmação de e-mail (`202`). |
| `POST /auth/login` | Público; 10/min | JSON: `email`, `password`. Retorna `access_token`, `refresh_token`, `token_type`, `expires_in`, `user_id`, `display_name`. Credenciais inválidas têm resposta genérica. |
| `POST /auth/refresh` | Público; 30/min | JSON: `refresh_token`. Emite um novo conjunto de tokens. |
| `POST /auth/password/recovery` | Público; 5/min | JSON: `email`. Envia instruções de recuperação; resposta `202` genérica para impedir enumeração de contas. |
| `POST /auth/password/reset` | Público; 5/min | JSON: `token_hash`, `new_password`. Verifica OTP `recovery`, atualiza senha e revoga sessões; não retorna tokens. |
| `POST /auth/password/change` | Bearer; 5/min | JSON: `current_password`, `new_password`. Verifica a senha atual e altera a senha da conta autenticada. |
| `POST /auth/email/change` | Bearer; 5/min | JSON: `current_password`, `new_email`. Inicia a confirmação de mudança de e-mail no Supabase, sem sincronização em tabelas próprias. |
| `POST /auth/account/delete` | Bearer; 5/min | JSON: `current_password`, `confirmation: "EXCLUIR_CONTA"`. Revoga sessões e remove a conta autenticada; exige aplicar `db/account_deletion.sql` primeiro. |
| `GET /auth/confirm` | Público; 20/min | Query `token_hash`, `type` e `next`. Verifica OTP de confirmação; recovery é exclusivo do POST de reset com token no corpo. |
| `POST /auth/logout` | Bearer | Revoga a sessão e atualiza `tokens_valid_after` para invalidar imediatamente tokens emitidos anteriormente. Retorna `204`. |
| `GET /auth/confirmed` | Página interna | Não aparece no OpenAPI; exige token temporário assinado recebido no fluxo de confirmação. |

Senha de cadastro: mínimo de 8 caracteres, com pelo menos uma letra e um
número. O `username` aceita letras, números, `_` e `.`, com 4–32 caracteres.
E-mail e nome são validados antes da criação. A página `/auth/confirmed` usa um
token HMAC com validade de cinco minutos.
Configure `AUTH_ACTION_REDIRECT_URL` com um destino permitido no Supabase. As
rotas de recuperação não diferenciam e-mails cadastrados de não cadastrados.
O cliente que recebe o link deve enviar `token_hash` no corpo do endpoint de
reset; não se envia esse token em query string para a API.
Para excluir contas sem apagar histórico comercial, aplique
[`db/account_deletion.sql`](db/account_deletion.sql) no Supabase. O trigger
anonymiza dados de entrega/justificativa e desassocia pedidos; conteúdo não
comercial associado ao perfil é removido pelas FKs existentes.

### Perfil — `/profile`

Ambas as rotas exigem `Authorization: Bearer <access_token>`.

| Método e caminho | Descrição |
|---|---|
| `GET /profile/me` | Retorna `id`, `name`, `username`, `curso`, `avatar_url` e `role` do usuário atual. |
| `PATCH /profile/me` | Atualiza parcialmente `name`, `username`, `curso` e/ou `avatar_url`. Corpo vazio não é necessário; campos ausentes não são alterados. Username duplicado retorna `409`. |

### Posts — `/posts`

| Método e caminho | Acesso | Contrato / comportamento |
|---|---|---|
| `POST /posts/media/upload-url` | Bearer; 10/h | JSON `{mime_type}`; retorna `post_id`, `upload_id`, path, URL/token temporários e `max_bytes`. |
| `POST /posts/{id}/cover/upload-url` | Autor; 10/h | Emite URL de upload para a nova capa do post próprio. |
| `POST /posts` | Bearer; 5/h | Cria com IDs do upload, título, subtítulo, conteúdo HTML limitado e status. `author_id` vem do JWT. |
| `GET /posts` | Público; 60/min | Feed publicado com cursor, `author_id` opcional e busca `q`; retorna resumo e contagem de comentários/likes. |
| `GET /posts/me` | Bearer; 60/min | Lista posts próprios, inclusive rascunhos. |
| `GET /posts/{id-ou-slug}` | Público/autor; 120/min | Detalhe publicado ou rascunho próprio autenticado. |
| `PATCH /posts/{id}` / `DELETE /posts/{id}` | Autor | Atualiza/publica/despublica ou faz soft delete. Trocas/exclusões de capa usam fila de limpeza do Storage. |
| `GET/POST /posts/{id-ou-slug}/comments` | Público/cliente | Lista com cursor ou cria comentário em post publicado; criação 10/min. Respostas têm apenas um nível. |
| `PATCH/DELETE /posts/comments/{id}` | Autor | Edita comentário próprio; comentário pode ser removido pelo autor ou pelo autor do post. |
| `POST/DELETE /posts/{id-ou-slug}/like` | Bearer; 60/min | Like/unlike idempotente com constraint única por usuário/post. |

O conteúdo usa HTML limitado sanitizado no servidor com `nh3`; links são
somente HTTP/HTTPS e recebem `rel="noopener noreferrer nofollow"`. Uploads
usam URLs assinadas com nome gerado pelo servidor. A API verifica o limite por
tipo e magic bytes via leitura parcial do arquivo antes de associá-lo ao post.
O fluxo do cliente é: solicitar `POST /posts/media/upload-url`, enviar o arquivo
ao Supabase Storage usando `path` e `token` retornados, e então criar o post com
`post_id`, `upload_id` e `mime_type`. O link de upload é temporário; não o
registre em logs nem o compartilhe. As capas são privadas e os links de leitura
assinados expiram.
Para ativar, aplique
[`db/001_posts.sql`](db/001_posts.sql), que cria tabelas, índices, RLS, views e
bucket/policies. A exclusão de conta apaga objetos sob o prefixo do usuário;
as FKs removem posts, comentários e likes.

### Marketplace

Produtos, valores monetários e pedidos usam UUID/Decimal. Endpoints marcados
como **cliente** exigem Bearer token. Endpoints **vendedor** exigem role
`seller` ou `admin`. Limites são por IP.

| Método e caminho | Acesso | Contrato / comportamento |
|---|---|---|
| `GET /products?cursor=...` | Público; 60/min | Página de catálogo `{items, next_cursor}`. O cursor opaco é opcional; a API retorna `next_cursor: null` ao final. |
| `GET /product/{id}` | Público; 120/min | Detalhe de produto ativo; `id` UUID. |
| `GET /cart` | Cliente; 60/min | Carrinho atual e subtotal. |
| `POST /cart/items` | Cliente; 30/min | JSON `{product_id, quantity?}`; quantidade de 1 a 99. |
| `GET /cart/items/{id}` | Cliente; 60/min | Obtém item pertencente ao usuário atual. |
| `PATCH /cart/items/{id}` | Cliente; 30/min | JSON `{quantity}` entre 1 e 99. |
| `DELETE /cart/items/{id}` | Cliente; 30/min | Remove item; retorna `204`. |
| `POST /cart/shipping` | Cliente; 20/min | JSON `{destination_cep}`; retorna endereço resumido e modalidades de frete. |
| `GET /cart/cupom/{cod}` | Cliente; 20/min | Verifica cupom sobre o subtotal atual. |
| `POST /checkout` | Cliente; 10/min | Cria pedido e pagamento; exige header `Idempotency-Key`. Corpo detalhado em [Checkout](#checkout). |
| `POST /checkout/webhook` | Mercado Pago; 60/min | Endpoint público fora do OpenAPI; valida assinatura e consulta o recurso no provedor antes de atualizar o pedido. |
| `GET /orders` | Cliente; 30/min | Lista pedidos do usuário autenticado. |
| `GET /order/{id}` | Dono ou admin; 60/min | Detalhe do pedido e seus itens. |
| `GET /order/{id}/status` | Dono ou admin; 30/min | Estado atual, código de rastreio e histórico de eventos. |
| `GET /order/{id}/payment` | Dono ou admin; 30/min | Consulta estado atualizado na Orders API do Mercado Pago. |
| `PATCH /order/{id}/status` | Vendedor/admin | Altera estado conforme regras de autorização e transição; corpo `{status, tracking_code?, note?}`. |
| `POST /orders/{id}/return` | Cliente; 5/min | Abre ticket com `{kind: "troca" \| "devolucao", reason}`. Só é permitido após envio do pedido. |
| `GET /seller/products` | Vendedor/admin; 30/min | Lista produtos do vendedor atual. |
| `POST /seller/products` | Vendedor/admin; 10/min | Cria produto, preço, estoque e dimensões para frete. |
| `PATCH /seller/product/{id}` | Vendedor/admin; 20/min | Atualiza parcialmente produto próprio (admin pode gerir todos). |
| `DELETE /seller/products/{id}` | Vendedor/admin; 10/min | Desativa o produto (soft delete); retorna `204`. |
| `GET /seller/orders` | Vendedor/admin; 20/min | Lista pedidos de fulfillment que contêm itens do vendedor. |

Estados de pedido: `pending_payment`, `paid`, `processing`, `shipped`,
`delivered`, `cancelled` e `returned`. Vendedores só podem avançar pedidos em
que tenham produtos, respeitando o fluxo `paid → processing → shipped →
delivered`; administradores têm escopo ampliado. A API não permite que o
vendedor marque o pedido como `paid`.

#### Checkout

O total é calculado no servidor com os preços atuais, estoque, cupom válido e
frete escolhido. O cliente não envia total ou preço autoritativo. A chave de
idempotência deve ser nova por tentativa lógica; para repetir uma requisição
incerta, reenvie **a mesma chave e o mesmo corpo**. Reutilizar a chave com
outro corpo resulta em `409`.

Exemplo Pix:

```http
POST /checkout
Authorization: Bearer <access_token>
Idempotency-Key: compra-8e99c01c
Content-Type: application/json
```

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

Use exatamente um `service_name` retornado por `POST /cart/shipping`. Resposta
contém `order_id`, `total`, `mercadopago_order_id`, estado do pagamento e, para
Pix, QR Code/código de pagamento quando retornados pelo provedor.

Cartões aceitam `payment.method` igual a `credit_card` ou `debit_card`,
`payment_method_id`, `installments` (1–24) e `token` de uso único criado pelo
MercadoPago.js/Card Payment Brick. **Nunca envie número completo ou CVV do
cartão à API.** Pix e cartões são os métodos aceitos; boleto não está
habilitado. Para testes de integração use credenciais e cenários de teste do
Mercado Pago, nunca credenciais reais em ambiente local.

Configure o webhook do evento **Order (Mercado Pago)** para
`https://<dominio-publico>/checkout/webhook` e defina `MP_WEBHOOK_SECRET`.
O endpoint valida o HMAC de `x-signature`, busca a Order diretamente no Mercado
Pago e processa notificações repetidas de forma idempotente. Em local, use
`GET /order/{id}/payment` para sincronizar; um `localhost` não recebe webhooks
externos.

#### Carrinho, estoque e pedidos

O carrinho e as reservas usam funções RPC atômicas do Supabase para evitar
condições de corrida. O checkout cria uma tentativa idempotente, grava pedido
e itens, reserva estoque antes de chamar o provedor e exige reserva completa e
válida para iniciar o pagamento. O fluxo persiste a identidade do pagamento e
trata aprovação tardia após expiração da reserva como reembolso integral.

Produtos alterados e movimentações de estoque invalidam a tag de cache do
catálogo público. Carrinho, perfil e pedidos não são armazenados em cache.
Consulte [serviços do marketplace](app/services/marketplace/README.md) para o
fluxo de recuperação, integração de frete e worker de reembolsos.

### PDFs e Google Sheets — `/api-sheets`

As rotas que processam PDFs e escrevem em planilhas exigem role `admin` (3).
`/api/transactions` é uma leitura do cache em memória do processo, não um
histórico persistido.

| Método e caminho | Acesso | Parâmetros e resposta |
|---|---|---|
| `POST /api-sheets/presets` | Público | Retorna a lista de nomes de presets configurados. |
| `GET /api-sheets/pdf-types` | Público | Retorna tipos de arquivo: `1` extrato bancário Infinite Pay; `2` relatório de vendas Infinite Pay. |
| `POST /api-sheets/process-preset` | Admin | Query `preset_name`, `pdf_type`; multipart com `file` PDF. Extrai transações e sincroniza o preset no Google Sheets. |
| `POST /api-sheets/process-advanced` | Admin | Query `sheet_id`, `worksheet_name`, `pdf_type`; multipart `file`, `column_configs` (JSON) e `start_row?`. Permite mapear entradas/saídas para colunas. |
| `GET /api-sheets/api/transactions?limit=50&offset=0` | Público | Lê transações recentes em memória; `limit` 1–500 e `offset` ≥ 0. |

As respostas de processamento seguem `{success, message, transactions_count,
data}`. Uma transação contém `tipo`, `status`, `valor`, `nome` e `data`.
Falha de comunicação com Google retorna `503`, erros de validação `400` e erro
inesperado de processamento `500`. O PDF é analisado em memória.

## Autenticação e autorização

Envie `Authorization: Bearer <access_token>` para rotas protegidas. O JWT do
Supabase é validado localmente com JWKS (cache de chaves por cinco minutos) ou
com `SUPABASE_JWT_SECRET` em projetos legados HS256. A resolução do usuário
consulta o perfil para obter role e `tokens_valid_after`; isso permite revogar
tokens ainda não expirados após logout/banimento.

Papéis atuais:

| Papel no perfil | Nível | Permissões |
|---|---:|---|
| `customer` | 1 | Perfil próprio, carrinho, checkout, pedidos e devoluções próprias. |
| `seller` | 2 | Recursos de cliente e gestão/fulfillment dos próprios produtos. |
| `admin` | 3 | Gestão ampliada de produtos/pedidos e processamento de planilhas. |

O client Supabase padrão usa a chave anon/publicável e obedece RLS. O client
administrativo usa `service_role`, ignora RLS e é restrito a ações internas do
servidor; não o utilize para devolver dados sem validar propriedade e
autorização.

### Prévia administrativa

O BFF independente em `frontend/server/` protege `/admin-preview`, os assets e
as chamadas `/admin-preview-api/*`. A interface reutiliza o dock e a identidade
visual do `/app`: Início abre o feed de posts, Loja abre marketplace/carrinho/
checkout e Configurações oferece pedidos, perfil e segurança da conta. Em Loja,
o modo Minha loja lista, cadastra, edita, desativa e reativa produtos pela API,
além de exibir pedidos e perfil suportados por ela; não simula métricas de venda
ou configurações comerciais ausentes no backend. Ele
autentica pelo endpoint existente
`/auth/login`, valida novamente o perfil por `/profile/me` em cada requisição e
permite apenas contas com role `3` ou `"admin"`. Tokens ficam numa sessão
criptografada em cookie `HttpOnly`; não são entregues ao JavaScript. O preview
não acessa o banco diretamente e a API FastAPI não precisa ser alterada.

Para executar como serviço Node separado:

```powershell
Set-Location frontend
pnpm install --frozen-lockfile
pnpm build:admin-preview
pnpm start:admin-preview
```

Configure estas variáveis no serviço:

| Variável | Obrigatória | Finalidade |
|---|---:|---|
| `ADMIN_PREVIEW_ENABLED` | Sim para ativar | `true` ativa as rotas; padrão `false` retorna `404`. |
| `ADMIN_PREVIEW_SESSION_SECRET` | Sim para ativar | Segredo aleatório de pelo menos 32 bytes para criptografar cookies de sessão e upload. |
| `API_BASE_URL` | Não | Origem HTTPS da FastAPI; padrão `https://api-atq.onrender.com`. |
| `SUPABASE_STORAGE_ORIGIN` | Sim para ativar | Origem HTTPS do projeto Supabase, por exemplo `https://<project-ref>.supabase.co`, para proxy privado de capas. |
| `ADMIN_PREVIEW_COOKIE_SECURE` | Não | `true` por padrão; mantenha assim em produção. `false` serve apenas para desenvolvimento HTTP local. |
| `MP_PUBLIC_KEY` | Para checkout com cartão | Chave pública do Mercado Pago; não é uma chave secreta. |

O BFF deve ser publicado em um serviço Node independente; nesse caso, abra
`/admin-preview` na origem desse serviço. Para servi-lo sob outro domínio ou
sob a origem da API, configure um reverse proxy externo para encaminhar as
rotas do preview ao BFF. Não configure CORS para expor tokens ao browser.
Teste a autorização com contas sem sessão (`401`), com role diferente de 3
(`403`) e com role `3`/`admin` (acesso permitido). Execute
`pnpm test:admin-preview` para os testes automatizados de gate e proxy.

## Processamento de PDFs e Google Sheets

O parser reconhece dois formatos Infinite Pay: extrato bancário e relatório de
vendas. Ele associa datas e fragmentos de transação ao longo das páginas,
separa entradas/saídas e valida o alinhamento de valores, nomes e datas antes
da escrita. A sincronização usa uma service account Google configurada em
`GOOGLE_CREDENTIALS_FILE`; compartilhe cada planilha com o e-mail dessa conta.

Os presets atuais e suas colunas estão em
[app/services/presets/presets.py](app/services/presets/presets.py). O modo
`1` grava entradas e saídas em conjuntos de colunas separados; o modo `2`
alinha os nomes e escreve entradas e saídas lado a lado. O modo avançado recebe
mapeamento explícito por categoria (`income` ou `expenses`) e campo
(`transaction_type`, `name`, `amount`, `date`).

## Banco de dados e migrations

O banco precisa conter as tabelas base usadas pelo código, incluindo perfis,
produtos, carrinho, pedidos, itens, histórico de status e devoluções. Checkout
também requer tabelas de tentativas idempotentes/reservas e RPCs. Os scripts
SQL são migrations: revise o SQL, confira o esquema atual e aplique em ambiente
de teste antes de produção. Não reaplique migrations cegamente.

Para habilitar o fluxo de checkout com reserva de estoque, aplique na ordem:

1. `db/add_to_cart_atomic.sql` — adição atômica ao carrinho.
2. `db/checkout_stock_reservations.sql` — reservas e finalização do estoque.
3. `db/mercadopago_orders_checkout.sql` — identidade de Orders e tentativas idempotentes.
4. `db/checkout_stock_reservation_join_fix.sql` — corrige validação/finalização das reservas, persiste identidade do pagamento, torna replays idempotentes e restringe grants necessários.
5. `db/checkout_provider_attempt_claim.sql` — serializa o envio ao provedor e exige reserva completa e vigente.

Confirme as dependências da instalação e o histórico de migrations do Supabase
antes de aplicar essa sequência. A migration não substitui a revisão de RLS.
Detalhes por arquivo em [db/README.md](db/README.md).

Para posts, aplique também `db/001_posts.sql` depois de conferir o schema de
`profiles` e testar policies em ambiente não produtivo. O script configura o
bucket privado `post-covers`, MIME types e limite máximo global de 100 MiB;
limites menores por tipo são controlados pelas variáveis da API.

### Worker de reembolso

Mantenha `python -m app.services.marketplace.refund_worker` ativo como processo
separado, com acesso `service_role` e `MP_ACCESS_TOKEN`. O worker consulta RPCs
de claim/finalização e tenta reembolsar pagamentos aprovados após a validade da
reserva. Após dez tentativas sem sucesso, a tentativa exige revisão manual; os
logs operacionais devem ser monitorados.

## Testes

Execute a suíte padrão:

```powershell
python -m unittest discover -s tests -v
```

Os testes cobrem autenticação/confirmação, cache, CORS, respostas de rotas,
carrinho, checkout/idempotência, pagamentos, pedidos de vendedor, worker de
reembolsos, parsing de PDF e invariantes das migrations. Os testes SQL usam
assertivas de conteúdo e cenários de integração SQLite para verificar regras
específicas; eles não aplicam migrations em um projeto Supabase.

## Guias por seção

- [Aplicação FastAPI](app/README.md)
- [Rotas HTTP](app/routes/README.md)
- [Schemas e contratos](app/schemas/README.md)
- [Serviços](app/services/README.md)
- [Marketplace e pagamentos](app/services/marketplace/README.md)
- [PDF e Google Sheets](app/services/sheets/README.md)
- [Presets de planilhas](app/services/presets/README.md)
- [Tickets de suporte](app/services/support/README.md)
- [Autenticação, erros e cache](app/utils/README.md)
- [Templates HTML](app/templates/html/README.md)
- [Assets estáticos](app/templates/static/README.md)
- [Testes](tests/README.md)
- [Migrations SQL](db/README.md)

## Evolução e manutenção

Para adicionar ou alterar um endpoint:

1. Defina ou atualize o schema Pydantic correspondente em `app/schemas/`.
2. Implemente a rota em `app/routes/`, conectando dependências e limites de
   acesso explicitamente.
3. Mantenha regra de negócio e integração em `app/services/`; valide
   propriedade do recurso antes de operações administrativas.
4. Atualize os contratos descritos neste README e no guia da seção afetada.
5. Adicione testes focados e execute a suíte.
6. Se o schema do Supabase mudar, crie/revise migration SQL e sua ordem de
   aplicação. Nunca exponha secrets nos logs, no frontend ou em respostas.
