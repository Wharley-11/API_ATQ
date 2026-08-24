# ATQ API — Hero (versão vanilla HTML/CSS/JS)

Mesmo design da versão Next.js, reescrito sem framework: três módulos ES
puros (`static/js/text-morph.js`, `typewriter.js`, `mesh-text.js`) + um
`main.js` que os inicializa. Sem build step — encaixa direto num
`StaticFiles` do FastAPI.

## Arquivos

```
index.html
static/
  css/style.css
  js/
    text-morph.js     # título "ATQ" ↔ "API"
    typewriter.js      # "Focado em: Automação / Comunicação / ..."
    mesh-text.js        # WebGL2 — efeito de hover na palavra "Alcateia."
    main.js              # inicializa os três acima
```

## Servindo no FastAPI

Se seu projeto já tem uma pasta `static/` do jeito que você mostrou
(`static/css/style.css`), o mais direto é montar essa pasta e servir o
`index.html` como raiz:

```python
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def root():
    return FileResponse("index.html")
```

Isso serve `GET /` → `index.html`, e o HTML carrega
`static/css/style.css` e `static/js/main.js` normalmente (o `<script
type="module" src="static/js/main.js">` já resolve os imports relativos
para os outros três arquivos `.js` na mesma pasta — nenhum bundler
necessário).

Se sua estrutura de pastas for outra (ex.: `app/static/`, ou o
`index.html` dentro de um `templates/`), só ajuste os caminhos no
`StaticFiles(directory=...)` e no `FileResponse(...)`; os `<link>`/`<script
src="static/...">` no HTML continuam funcionando desde que `/static`
aponte pra pasta certa.

## O que muda em relação à versão Next.js

- **Sem JSX/React** — cada efeito é uma função `init*(elemento, opções)`
  que monta o DOM na mão (`document.createElement`) e devolve, quando faz
  sentido, um `{ destroy() }` para limpeza (usado no `mesh-text.js`, que
  tem listeners de pointer + `requestAnimationFrame` + `ResizeObserver`
  pra desligar).
- **Física WebGL do MeshText** — grid, shaders, drag/spring — está
  **idêntica** à versão React, só troquei os `useEffect`/`useRef` por
  variáveis de closure comuns dentro de `initMeshText`.
- **Cursor piscando do Typewriter** — não depende mais de framer-motion;
  vira uma animação CSS simples (`@keyframes atq-cursor-blink` em
  `style.css`).
- **Fontes** — carregadas via Google Fonts (`<link>` no `<head>`) já que
  não há `next/font`. Se preferir não depender de rede externa, troque o
  `<link href="https://fonts.googleapis.com/...">` por fontes
  self-hosted em `static/fonts/` e um `@font-face` no `style.css`.

## Nota sobre "Alcateia." no MeshText

Igual na versão Next: o canvas do `MeshText` desenha uma única linha sem
quebra automática, então o efeito de hover fica só na palavra
**"Alcateia."** (o nome do produto) — a frase de contexto ao redor é
texto estático simples. `main.js` ajusta o tamanho da fonte por
breakpoint via `matchMedia`, reconstruindo o WebGL só quando cruza um
breakpoint (não a cada pixel de resize).
