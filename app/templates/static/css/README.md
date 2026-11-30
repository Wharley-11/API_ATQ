# CSS do site servido pelo backend

`style.css` define a aparência da página pública, textura de fundo, hero,
rodapé e botão de prévia. É carregado pelos templates HTML a partir de
`/static/css/style.css`.

## Relação com a API

CSS não expõe operações HTTP. Ele é usado por `GET /` e páginas HTML
auxiliares; os contratos JSON e rotas de dados permanecem independentes.
Consulte o [README principal](../../../../README.md#api-http).

