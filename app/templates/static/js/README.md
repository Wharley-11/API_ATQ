# JavaScript do site servido pelo backend

Scripts sem framework usados pela página pública:

| Arquivo | Responsabilidade |
|---|---|
| `main.js` | Inicializa efeitos do título, typewriter e assinatura visual. |
| `text-morph.js` | Transição SVG entre palavras do título. |
| `typewriter.js` | Efeito de digitação e remoção de textos. |
| `mesh-text.js` | Efeito WebGL de malha/assinatura, com ciclo de inicialização e destruição. |

Os scripts são assets de apresentação, não o cliente HTTP da API. A API de
backend está documentada no [README da raiz](../../../../README.md#api-http).
Não coloque segredos ou credenciais em assets públicos.

