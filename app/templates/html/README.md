# Templates HTML

| Arquivo | Uso |
|---|---|
| `index.html` | Página pública servida em `GET /`; carrega os assets de `/static`. |
| `email_confirmed.html` | Destino de navegador após confirmação de e-mail Supabase. |
| `email_supabase.html` | Template de e-mail Supabase para confirmação. |
| `error.html` | Erros HTML para navegação em navegador. |

## Rotas relacionadas

- `GET /` usa `index.html`.
- `GET /auth/confirm` verifica OTP e redireciona para `GET /auth/confirmed`;
  essa página auxiliar exige token temporário e usa `email_confirmed.html`.
- Handlers HTTP podem renderizar `error.html` para rotas de página ou requests
  que aceitam HTML; clientes da API continuam recebendo JSON.

`email_supabase.html` é um template de integração e não é uma rota pública
FastAPI. O OpenAPI de endpoints JSON está em `/docs`; caminhos e exemplos
estão no [README da raiz](../../../README.md#api-http).

