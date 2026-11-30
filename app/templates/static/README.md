# Assets estáticos

Arquivos públicos montados pelo FastAPI sob `/static`. O CSS e JavaScript
suportam a página HTML do backend; não são a aplicação React em `frontend/`.

- [CSS](css/README.md): estilo da página de apresentação e elementos comuns.
- [JavaScript](js/README.md): animações e efeitos do hero.
- `img/`: assets locais; atualmente não há arquivos versionados nesta pasta.

## Relação com a API

Esses recursos são conteúdo estático, não endpoints de dados. As rotas de
página que os consomem são `GET /` e as páginas HTML de confirmação/erro.
Consulte a [referência HTTP](../../../README.md#api-http).

