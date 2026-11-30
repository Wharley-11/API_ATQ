# Utilitários transversais

Funções compartilhadas por rotas e serviços: autenticação e autorização,
clients/cache via dependências e padronização de respostas de erro.

| Arquivo | Função |
|---|---|
| `security.py` | Valida JWT Supabase via JWKS (ou HS256 legado), resolve role e `tokens_valid_after`, define força da senha, valida CEP/cupom e assina token temporário de confirmação. |
| `deps.py` | `get_current_user`, `get_current_user_optional`, `require_role`, `require_seller` e `require_admin`. |
| `cache.py` | Protocolo e implementações memória, Redis e disabled; cache JSON com TTL e invalidação por tag. |
| `errors.py` | Handlers globais para HTTP, validação e exceções inesperadas; escolhe HTML ou JSON segundo rota/`Accept`. |

## Efeito na API

Rotas protegidas exigem Bearer token. As roles de perfil são mapeadas para
níveis `customer=1`, `seller=2`, `admin=3`; dependências retornam `401` para
identidade inválida e `403` para nível insuficiente. Após logout, a comparação
do `iat` do JWT com `tokens_valid_after` pode invalidar access tokens antes da
expiração.

O JWKS é armazenado em cache por cinco minutos para evitar buscar chaves na
rede em cada request, sem deixar a validação dependente de uma chamada remota
por requisição. `REDIS_URL` compartilha storage do rate limiter e cache de
catálogo entre workers; o fallback em memória é por processo.

Handlers JSON retornam `{"detail": ...}` ou lista estruturada de validações.
Páginas HTML elegíveis usam templates; erros 500 não expõem texto interno da
exceção. Veja a referência integral em
[README principal](../../README.md#autenticação-e-autorização).

