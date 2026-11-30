# Testes do backend

Suíte baseada em `unittest`; pode ser executada da raiz do repositório:

```powershell
python -m unittest discover -s tests -v
```

## Cobertura por tema

| Arquivos | Verificações |
|---|---|
| `test_auth_confirm.py` | Cookies e validação segura de redirecionamento de confirmação. |
| `test_cache.py` | Expiração, armazenamento e invalidação do cache em memória. |
| `test_cors.py` | Origins e headers permitidos. |
| `test_route_responses.py` | Saúde, SEO, contrato de rotas, validação e proteção por autenticação/role. |
| `test_marketplace_*.py` | Carrinho, checkout, cursor, pagamentos, status, pedidos de vendedor e worker de reembolso. |
| `test_pdf_service.py` | Parsing e alinhamento de dados extraídos de PDF. |
| `test_checkout_*migration.py` | Invariantes de SQL e casos de reservas concorrentes. |

Os testes de rota usam `TestClient` e mocks/dependency overrides para não
depender de credenciais reais. Os testes de migration leem SQL, mas não aplicam
DDL em um Supabase. Configure variáveis/ambiente de teste quando executar
casos que importem a aplicação.

## API testada

Os contratos verificados incluem `/api/health`, `/robots.txt`,
`/sitemap.xml`, `/auth/*`, `/profile/me`, `/api-sheets/*`, catálogo,
carrinho, checkout, pedidos e rotas de vendedor. Para os payloads e níveis de
acesso completos, consulte o [README principal](../README.md#api-http) e o
[guia de rotas](../app/routes/README.md).

