# Aplicação backend (`app/`)

Pacote principal da API FastAPI. A aplicação é montada em `main.py`; a
configuração e o ciclo de vida ficam em `config.py`. Consulte o
[README da raiz](../README.md) para a referência completa de instalação,
configuração e contratos HTTP.

## Mapa de módulos

| Caminho | Responsabilidade |
|---|---|
| `main.py` | Cria `FastAPI`, instala CORS, headers e handlers, registra rotas, monta arquivos e publica health check. |
| `config.py` | Settings via ambiente, templates, clients Supabase assíncronos e cache criados no lifespan. |
| `routes/` | Adaptadores HTTP: validação, dependências de auth/role e chamada aos serviços. |
| `schemas/` | Modelos Pydantic para requests, responses e validação. |
| `services/` | Regras de negócio e integrações Supabase, Mercado Pago, Melhor Envio, Google e e-mail. |
| `utils/` | Autenticação JWT, dependências de autorização, cache e tratamento de erros. |
| `templates/` | HTML, CSS e JavaScript servidos pelo FastAPI. |
| `models/` | Diretório reservado; atualmente não contém modelos ORM. |

## Inicialização e dependências

`uvicorn app.main:app --reload` carrega as variáveis do `.env`, instancia a
aplicação e executa `lifespan`. No startup são criados:

- `app.state.supabase`: cliente assíncrono com `SUPABASE_KEY`, respeitando as
  políticas RLS;
- `app.state.supabase_admin`: cliente com `SUPABASE_SECRET_KEY`, privilegiado
  e de uso restrito;
- `app.state.cache`: Redis, cache em memória (fora de produção) ou cache
  desabilitado em produção sem Redis.

As dependências `get_db`, `get_admin_db` e `get_cache` injetam esses recursos
nas rotas. A aplicação não usa ORM: queries são feitas por Supabase/PostgREST.
Consulte [utils](utils/README.md) para autenticação, autorização, cache e
respostas de erro.

## API exposta

| Grupo | Prefixo / caminhos principais | Guia |
|---|---|---|
| Autenticação | `/auth/*` | [Rotas](routes/README.md#autenticação) |
| Perfil | `/profile/*` | [Rotas](routes/README.md#perfil) |
| Marketplace | `/products`, `/cart`, `/checkout`, `/orders`, `/seller/*` | [Rotas](routes/README.md#marketplace) |
| Planilhas | `/api-sheets/*` | [Rotas](routes/README.md#pdf-e-google-sheets) |
| Saúde e páginas | `/api/health`, `/`, `/app/*`, `/robots.txt`, `/sitemap.xml` | [README da raiz](../README.md#api-http) |

Contrato OpenAPI: `/openapi.json`; interfaces interativas: `/docs` e `/redoc`.
O endpoint do webhook do Mercado Pago e algumas páginas auxiliares não são
incluídos no OpenAPI.

## Segurança e fluxo

1. FastAPI valida parâmetros pelo schema Pydantic.
2. `Depends` resolve Bearer token e role em rotas protegidas.
3. Rota encaminha a operação ao serviço apropriado.
4. Serviço valida propriedade/dados e acessa Supabase ou provedor externo.
5. Handlers globais preservam JSON para clientes HTTP e HTML para páginas
   navegadas, sem revelar exceções internas.

Em produção, defina CORS apenas para origens esperadas, configure Redis para
limites compartilhados e mantenha chaves de serviço no servidor. Os headers de
segurança e CSP estão em `main.py`; ao introduzir recursos externos, revise a
política junto ao respectivo deploy.

