# Templates e assets servidos pelo backend

Os arquivos desta pasta sustentam páginas HTML de navegador e recursos
estáticos do site público. Eles não representam os componentes React em
`frontend/`. `app.main` monta `static/` em `/static`; o template de entrada é
renderizado em `GET /`.

## Seções

- [HTML](html/README.md): página pública, confirmação e erro.
- [Assets estáticos](static/README.md): CSS e JavaScript usados pelo HTML.

## Relação com a API

`GET /` renderiza `html/index.html`; a confirmação de e-mail renderiza
`html/email_confirmed.html`; handlers de erro podem renderizar
`html/error.html`. As demais rotas de dados continuam respondendo JSON. Veja
[respostas e rotas](../routes/README.md) e a referência completa no
[README principal](../../README.md#api-http).

