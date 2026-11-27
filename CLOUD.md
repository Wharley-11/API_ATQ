# CLOUD — Frontend Alcateia / ATQ

## 1. Objetivo

Este documento descreve o design, a arquitetura e o estado atual do frontend da
Alcateia/ATQ. Ele é a referência para continuar o produto sem perder os padrões
visuais, comportamentos já preparados e a integração planejada com a API FastAPI.

Aplicação-alvo: aplicativo mobile-first em React com linguagem visual dark,
estilo premium e navegação por dock fixo.

Aplicação atual em preview: `frontend/src/App.tsx`, servida pelo Vite em
`/app` quando o build existe em `frontend/dist`.

---

## 2. Estado atual do projeto

### O que já está pronto

- Login visual e alternativa de cadastro.
- Tela inicial com feed de notícias, calendário e informativos.
- Navegação inferior fixa com `Loja`, `Início` e `Config`.
- Loja com busca, categorias, banner promocional e grade de produtos.
- Favoritos em estado local.
- Sacola com quantidade, subtotal, frete fictício, total e remoção.
- Configurações com perfil, métricas e grupos de opções.
- Animações de transição, coração, badge e voo do item até a sacola.
- Suporte a área segura de dispositivos móveis: `safe-area-inset-*`.
- Build Vite integrado ao FastAPI em `/app`.
- Rewrites do SPA: `/app` e `/app/{full_path}` devolvem o `index.html`.

### O que ainda é protótipo

- Login, cadastro e Google não chamam a API; o botão entra diretamente.
- Produtos, notícias, calendário, informativos e perfil usam dados estáticos.
- Favoritos e carrinho ficam apenas em memória e desaparecem ao recarregar.
- Não há persistência de sessão, refresh token ou logout real.
- Não há roteamento de URL com React Router.
- O calendário usa o mês/ano atual e associa os eventos a dias fixos de agosto.
- “Esqueci a senha”, termos, privacidade, itens de Configurações, checkout e
  Google não possuem ações reais.
- O perfil exibido está fixo em Ana Dura.
- Não há estados de loading, retry, erro de rede ou lista vazia provenientes da API.

### Fonte da verdade

- Componentes e estado visual: `frontend/src/App.tsx`
- Estilos globais e tokens extras: `frontend/src/index.css`
- Mount React: `frontend/src/main.tsx`
- Configuração Vite/Figma: `frontend/vite.config.ts`
- Metadados do preview: `frontend/.figma/make/site.json`
- Contrato backend: diretório `app/routes/` e `app/schemas/`

---

## 3. Stack e execução

- React 19
- React DOM 19
- TypeScript 5.7 em modo estrito
- Vite 8
- Tailwind CSS 4 com `@tailwindcss/vite`
- Lucide React
- pnpm 10.34.3
- Node.js 22
- Fonte principal: Outfit, do Google Fonts

Scripts:

```powershell
cd frontend
pnpm install
pnpm dev
pnpm build
pnpm format
```

O preview usa por padrão a porta `8443` e responde em `0.0.0.0`. O servidor
não precisa ser iniciado manualmente dentro do ambiente Figma Make.

Build destinado ao backend:

```powershell
$env:FIGMA_PUBLIC_URL="/app"
pnpm build
```

O resultado deve ficar em `frontend/dist`. O FastAPI monta
`/app/assets` para esse diretório e serve o SPA em `/app`.

---

## 4. Arquitetura frontend atual

O aplicativo usa componentes locais e estado React no próprio `App.tsx`.
Não há arquivo de API, store ou roteador.

Principais estados em `App`:

- `authed`: troca entre autenticação e aplicativo.
- `nav`: `store | home | settings`.
- `storePage`: `browse | favorites | cart`.
- `liked`: conjunto de IDs curtidos.
- `cart`: produtos e quantidades.
- `flyAnim`: animação do produto para o ícone da loja.

Componentes principais:

- `AuthScreen`
- `PageShell`
- `BottomDock`
- `SlidingPillMenu`
- `HomeScreen`
- `NewsFeed`
- `CalendarTab`
- `InformativosTab`
- `StoreBrowse`
- `ProductCard`
- `FavoritesScreen`
- `CartScreen`
- `SettingsScreen`
- `Field`, `PasswordField`, `IconBtn`, `PlaceholderPage`

A responsabilidade desejada na próxima evolução é separar essas áreas em
pastas de componentes, hooks, serviços e tipos, sem alterar o visual existente.

Estrutura recomendada:

```text
frontend/src/
  app/
  components/
  features/
    auth/
    home/
    store/
    settings/
  hooks/
  services/
  types/
```

---

## 5. Identidade visual

### Paleta

| Token | Uso |
|---|---|
| `#030811` / `BG` | Fundo principal |
| `#0a1220` / `CARD` | Cards e campos |
| `#132136` / `PILL` | Dock e seletores |
| `#1c2d4a` / `BORDER` | Bordas |
| `rgb(63,59,202)` / `ACCENT` | Destaques violetas |
| `rgba(44,0,121,0.45)` / `GLOW` | Halo ao redor da logo |
| `#ffffff` | Texto principal, botão primário e indicador ativo |
| `#94A3B8` | Labels de formulário |
| `#475569` | Texto secundário |

Cores adicionais são usadas em estados de informativos e tags.

### Tipografia

- Família: `Outfit`
- Fallback global: `-apple-system, BlinkMacSystemFont, Segoe UI, Roboto`
- Títulos: 18–28 px, peso 700
- Corpo: 12–14 px
- Labels: 10–13 px, com algumas versões em uppercase
- Evitar títulos longos sem quebra no feed e no calendário.

### Formas e espaçamento

- Aplicação ocupa 100% da viewport: `width: 100%; height: 100dvh`.
- Cards principais usam raio de 16–20 px.
- Campos e controles usam raio de 12–14 px.
- Dock inferior usa raio de 28 px.
- Margem lateral predominante: 20 px.
- Padding inferior das listas: pelo menos 120 px para não colidir com o dock.
- Área segura superior e inferior deve permanecer via constantes `SAFE_T` e `SAFE_B`.

### Animações existentes

- `wave-bounce`: título da autenticação.
- `fadeSlideUp`: entrada de páginas.
- `heartPop`: curtida.
- `flyBag`: produto voa até o dock.
- `badgePop`: contador da sacola.
- Indicador branco desliza entre abas em aproximadamente 280–300 ms.

Animação não deve substituir feedback; estados de loading e sucesso precisam
continuar perceptíveis e acessíveis.

---

## 6. Responsividade

O design atual foi pensado para uma tela vertical estreita, semelhante a Android,
com largura máxima de 420 px no login.

Requisitos:

- Conteúdo vertical deve ocupar `100dvh`.
- A navegação inferior deve ser fixa e respeitar a área segura inferior.
- O cabeçalho e o dock não podem perder espaço em telas pequenas.
- `html`, `body` e `#root` não podem ter overflow geral.
- A loja usa grade fixa de duas colunas.
- Listas internas devem rolar separadamente.
- Em desktop, o preview pode permanecer centralizado ou ganhar uma moldura
  mobile, mas não deve transformar o layout em web responsivo horizontal.
- Imagens devem usar `object-fit: cover`/`contain` conforme o contexto.
- Scrollbars estão ocultas por padrão.

---

## 7. Estrutura de informação

### Autenticação

- Alternância Login/Cadastro.
- Campos de nome completo, e-mail e senha no cadastro.
- Confirmação de senha no cadastro.
- Aceite de termos e política de privacidade.
- Recuperação de senha.
- Continuação com Google.

O backend real já oferece registro, login, refresh, confirmação de e-mail e
logout em `/register`, `/login`, `/refresh`, `/confirm`, `/confirmed` e `/logout`.

### Início

Três abas superiores:

1. **News!** — feed de postagens.
2. **Calendário** — mês atual, marcadores e legenda clicável.
3. **Informativos** — avisos por tipo, data e ícone.

Clicar em um evento do calendário deve continuar levando ao post correspondente.

### Loja

- Título e ações de favoritos/sacola.
- Busca por nome ou marca.
- Categorias: Todos, Roupas, Calçados e Acessórios.
- Banner promocional.
- Grade de dois cards.
- Favorito por produto.
- Adicionar à sacola com animação.

Os dados reais serão paginados por cursor em `/products`, não por offset.

### Favoritos

- Lista dos produtos curtidos.
- Estado vazio: “Nenhum favorito”.
- Reuso dos cards da loja.

### Sacola

- Quantidade por item.
- Remoção.
- Subtotal, frete e total.
- Finalizar compra.

O backend recalcula preço, estoque e total no servidor. O frontend nunca deve
enviar o total pronto como autoridade.

### Configurações

- Identidade do usuário.
- Métricas de pedidos, listas e pontos.
- Conta.
- Preferências.
- Loja.
- Suporte.

---

## 8. Dados estáticos atuais

### Produtos

Há 9 produtos mockados em `PRODUCTS`, separados em roupas, calçados e
acessórios. Campos atuais:

- `id`
- `name`
- `brand`
- `price`
- `priceLabel`
- `badge`
- `img`
- `category`

### Feed

Há 4 postagens em `NEWS_POSTS`, com autor, avatar, imagem, data, tag e dia de evento.

### Informativos

Há 6 informativos em `INFORMATIVOS`, com tipos `update`, `system`, `config` e `info`.

### Configurações

Há os grupos Conta, Preferências, Loja e Suporte.

Os dados devem ser substituídos por respostas da API ou por serviços locais
adequados somente para conteúdo que a API ainda não oferece.

---

## 9. Integração planejada com a API

### URL base

O frontend deve consumir caminhos relativos em produção. Isso evita divergência
entre domínio local e Render.

Exemplo:

```ts
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ""
```

Em desenvolvimento cruzado, configure somente quando necessário:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Não colocar segredo, service role ou refresh token em variável `VITE_*`.

### Autenticação

| Tela/ação | Endpoint |
|---|---|
| Cadastro | `POST /auth/register` |
| Login | `POST /auth/login` |
| Refresh | `POST /auth/refresh` |
| Logout | `POST /auth/logout` |
| Confirmação | `GET /auth/confirm` |
| Perfil | `GET /profile/me` |
| Atualizar perfil | `PATCH /profile/me` |

Formato de resposta de login/cadastro/refresh:

- `access_token`
- `refresh_token`
- `token_type`
- `expires_in`
- `user_id`
- `display_name`

Armazenamento recomendado:

- access token em memória.
- refresh token em storage seguro disponível no ambiente.
- nunca logar tokens.
- implementar logout em todas as falhas de refresh inválidas.
- envio Bearer em rotas protegidas.

O CORS aceita Authorization e Idempotency-Key. Cookies não são necessários.

### Marketplace

| Tela/ação | Endpoint |
|---|---|
| Catálogo | `GET /products?cursor=...` |
| Detalhe | `GET /product/{id}` |
| Ler carrinho | `GET /cart` |
| Adicionar item | `POST /cart/items` |
| Ler item | `GET /cart/items/{id}` |
| Alterar quantidade | `PATCH /cart/items/{id}` |
| Remover item | `DELETE /cart/items/{id}` |
| Cotação de frete | `POST /cart/shipping` |
| Validar cupom | `GET /cart/cupom/{codigo}` |
| Checkout | `POST /checkout` |
| Pedidos | `GET /orders` |
| Detalhe do pedido | `GET /order/{id}` |
| Status/retorno | `GET/PATCH /order/{id}/status`, `POST /orders/{id}/return` |

O checkout exige o header:

```text
Idempotency-Key: <chave-unica-da-tentativa>
```

O frontend deve bloquear novo clique durante o request, armazenar a chave por
tentativa e não reenviar uma chave já concluída.

### Auditoria do fluxo de pagamento

O backend atual **não expõe** endpoints separados como `/payments/pix` ou
`/payments/{payment_id}` e **não retorna** QR Code, chave Pix ou status Pix
direto em `POST /checkout`.

O contrato real é:

- `POST /checkout` cria o pedido e uma preferência do Mercado Pago.
- A resposta contém `order_id`, `total`, `payment_checkout_url` e
  `payment_preference_id`.
- `payment_checkout_url` é a URL `init_point` da preferência criada pelo
  Mercado Pago.
- O frontend deve usar `order_id` da resposta para identificar o pedido.
- `payment_checkout_url` deve abrir o checkout hospedado do Mercado Pago.
- O status pode ser consultado pelo cliente em `GET /order/{id}/status`.
- A confirmação final também pode chegar por webhook em
  `POST /checkout/webhook`, assinado pelo Mercado Pago.

Portanto, componentes ou hooks que chamem `/payments/pix` não estão integrados
à API atual e devem ser removidos ou reimplementados contra o fluxo real.
Não envie `total` calculado no frontend: o backend recalcula do carrinho,
frete e cupom no servidor.

### Perfil

Campos disponíveis:

- `name`
- `username`
- `curso`
- `avatar_url`
- `role`

### Regras do frontend

- Validar e-mail, senha forte e confirmação antes da chamada.
- Senha forte: mínimo de 8 caracteres, letras e números.
- Usar UUID real no marketplace.
- Formatar `Decimal` como moeda no render, sem usar `Number` para cálculo.
- CEP será enviado normalizado pela API.
- Quantidade: 1–99.
- Nunca confiar em preço, desconto ou total enviado pelo cliente.
- Tratar 401, 403, 404, 422, 429 e 500 com feedback específico.
- Representar estados vazio, loading, erro e retry.
- Cancelar ou ignorar requests obsoletos ao trocar telas.

---

## 10. Segurança e CSP

A resposta da API inclui:

- `Content-Security-Policy`
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `HSTS` em produção

Fontes externas permitidas:

- Google Fonts
- Google Fonts gstatic

Imagens externas permitidas hoje:

- `images.unsplash.com`
- `i.ibb.co`
- `raw.githubusercontent.com`
- `data:`

Ao adicionar um novo domínio de imagem, script ou fonte, atualizar `_CSP` em
`app/main.py`. Scripts externos não devem ser incluídos sem necessidade.

---

## 11. Assets

Assets locais:

- `frontend/src/logo_branco.png`
- `frontend/src/imports/20250304_153619__1___1_.jpg`
- `frontend/src/imports/20260703_215322__1_-1.jpg`
- `frontend/src/imports/20260703_215322__1_.jpg`
- `frontend/src/imports/IMG_5229__1_-1.png`
- `frontend/src/imports/IMG_5229__1_.png`

Assets externos atuais:

- Logo Alcateia: `i.ibb.co`
- Avatares e capas: Unsplash e `i.ibb.co`

Recomendações:

- Migrar imagens importantes para assets versionados no projeto/CDN estável.
- Sempre usar `alt` em imagens informativas.
- Imagens decorativas podem usar `alt=""`.
- Definir dimensões para evitar deslocamento de layout.

---

## 12. Acessibilidade

Estado atual parcialmente preparado:

- Metaviewport configurada.
- Alguns `alt` presentes.
- Labels visuais em campos.
- Navegação por elementos HTML nativos.
- Bypass links podem ser gerados pela configuração do Vite.

Melhorias necessárias:

- Adicionar `aria-label` a botões compostos apenas por ícone.
- Associar labels e campos via `htmlFor/id`.
- Exibir mensagens de erro com `role="alert"`.
- Informar sucesso e loading via estado de interface.
- Preservar contraste em textos cinzas sobre `#030811`.
- Testar navegação por teclado e foco visível.
- Respeitar `prefers-reduced-motion`.
- Não usar cor como único indicador de status.
- Não permitir que cards inteiros sejam clicáveis sem semântica adequada.

---

## 13. Build e deploy

### Desenvolvimento

```powershell
cd frontend
pnpm dev
```

Vite escuta em `0.0.0.0:8443`.

### Build do preview integrado

```powershell
cd frontend
$env:FIGMA_PUBLIC_URL="/app"
pnpm build
cd ..
uvicorn app.main:app --reload
```

Depois acessar:

- Preview: `http://127.0.0.1:8000/app`
- Docs: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/api/health`

### Deploy no Render

- Gerar `frontend/dist` antes da inicialização da API.
- Configurar `FIGMA_PUBLIC_URL=/app` no processo de build.
- Montar assets somente quando `frontend/dist/assets` existir.
- Iniciar uvicorn sem o header do servidor em produção com
  `--no-server-header`.
- Configurar CORS para o domínio final.
- Não indexar `/app` (`noindex, nofollow`).

O sitemap deve excluir rotas `/app` e endpoints de API.

---

## 14. Qualidade e testes

Validar sempre:

```powershell
cd frontend
pnpm build
pnpm format
```

Cobrir no backend quando houver integração:

- Cadastro/login/logout/refresh.
- Perfil autenticado.
- Catálogo com cursor e cache.
- Carrinho persistente.
- Frete e cupom.
- Checkout com Idempotency-Key.
- Pedidos e devoluções.
- Reembolso tardio.
- Respostas de erro HTML/JSON conforme prefixo da rota.

Testes frontend recomendados:

- Renderização de todas as abas.
- Login real e persistência.
- Recarregamento da sessão.
- Busca e categoria vazia.
- Favoritar/desfavoritar.
- Adicionar/remover/quantidade no carrinho.
- Checkout com sucesso, 401, 422, 429 e erro de rede.
- Navegação por teclado.
- Redução de movimento.

---

## 15. Roadmap recomendado

### Fase 1 — Conectar infraestrutura

- Criar cliente HTTP central.
- Criar tipos TypeScript das respostas.
- Gerenciar access/refresh token.
- Implementar cadastro, login, logout e refresh.
- Proteção de rotas React.
- Estados de loading e erro.

### Fase 2 — Dados reais

- Catálogo em `/products` com cursor.
- Carrinho persistente em `/cart`.
- Quantidades e remoção reais.
- Produto selecionado em `/product/{id}`.
- Perfil em `/profile/me`.
- Notícias e informativos reais, quando houver API.

### Fase 3 — Compra completa

- Cotação de frete.
- Validação de cupom.
- Checkout com Idempotency-Key.
- Redirecionamento Mercado Pago.
- Histórico e detalhes de pedidos.
- Status de rastreamento e devolução.

### Fase 4 — Manutenibilidade

- Separar `App.tsx` em módulos.
- Adicionar React Router apenas se houver rotas reais persistentes.
- Introduzir store somente onde houver estado compartilhado real.
- Criar design system de componentes.
- Adicionar testes unitários e E2E.
- Migrar dados mockados para fixtures ou API.

---

## 16. Critérios de aceite

Antes de considerar o frontend integrado, confirmar:

- Login e cadastro funcionam contra o backend real.
- Sessão sobrevive a refresh da página.
- Logout limpa credenciais e estado.
- Produtos vêm da API, não de `PRODUCTS`.
- Carrinho é persistente por usuário.
- Total é calculado pelo backend.
- Checkout usa Idempotency-Key.
- Favoritos não são perdidos após refresh, se essa persistência estiver definida.
- Todos os estados vazios, loading e erro são visíveis.
- Nenhum segredo é exposto ao bundle.
- O build `/app` funciona após refresh em subrotas.
- O preview não apresenta links ou botões falsos em fluxos críticos.
- CSP permite todos os recursos utilizados e bloqueia novos hosts não revisados.
