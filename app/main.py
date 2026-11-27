"""
app/main.py -- Ponto de entrada da API.

Adicoes de seguranca/performance neste arquivo:
    - `lifespan` (de app.config): cria os clients Supabase assincronos uma
      unica vez no startup, em vez de um client sincrono por import.
    - CORS restrito a `settings.cors_allowed_origins` -- nunca "*".
    - Middleware de headers de seguranca (HSTS, nosniff, no-frame, CSP).
    - Rate limiter (slowapi) registrado globalmente -- os limites em si
      sao declarados por rota com `@limiter.limit(...)` (ver routes/auth.py
      e routes/marketplace.py).
    - Handlers globais de erro (404/401/403/422/500) com negociacao de
      conteudo HTML vs JSON -- ver docstring de app/utils/errors.py para
      o motivo disso ser mais delicado do que parece: a API e consumida
      pelo app Flet via JSON, entao nao dava para simplesmente devolver
      HTML pra todo erro sem quebrar o cliente mobile.

Adicoes de frontend (React "Preview"):
    - `FRONTEND_DIST` aponta para o build (Vite) do app React em
      `frontend/dist`, gerado com `FIGMA_PUBLIC_URL=/app pnpm build`.
    - Mount de `/app/assets` -> `frontend/dist/assets`, condicional: so
      monta se a pasta existir, para a API nao quebrar no startup antes
      do primeiro build.
    - Fallback de rota `/app` e `/app/{full_path:path}`: sempre devolve o
      mesmo `index.html` do build, para o React cuidar do roteamento
      interno sem 404 no FastAPI (ex.: refresh numa rota client-side).

NOTA SOBRE O HEADER "Server" (fingerprinting):
    FastAPI/Starlette nunca adicionam "X-Powered-By" (isso e coisa de
    Express/PHP, nao existe nesse stack -- nada a remover). Ja o header
    "Server: uvicorn" e adicionado pelo PROPRIO uvicorn, na camada de
    protocolo HTTP, DEPOIS que a resposta do app ja foi montada -- ou
    seja, NENHUM middleware Starlette/FastAPI consegue removê-lo de
    forma confiavel (o uvicorn concatena seu header por cima do que a
    app mandar; testado e documentado no proprio projeto uvicorn). A
    forma correta de desativar isso e uma flag no comando de start, nao
    codigo: adicione `--no-server-header` ao Start Command do Render.
    Veja o comentario ao lado do middleware abaixo.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from dotenv import load_dotenv

load_dotenv(override=False)  # precisa rodar antes de `from app.config import settings`

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import lifespan, settings, templates
from app.routes import auth, marketplace, profile, seo, sheets
from app.utils.errors import (
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.utils.security import limiter

app = FastAPI(
    title="ATQ API",
    description="API ATQ Automation and Comunication",
    version="1.0.2-alpha",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, cast(Any, _rate_limit_exceeded_handler))

# ── Handlers globais de erro ──────────────────────────────────────────
# Ordem de registro nao importa (Starlette resolve pelo tipo mais
# especifico da excecao, nao pela ordem de `add_exception_handler`).
app.add_exception_handler(StarletteHTTPException, cast(Any, http_exception_handler))
app.add_exception_handler(RequestValidationError, cast(Any, validation_exception_handler))
app.add_exception_handler(Exception, cast(Any, unhandled_exception_handler))

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins or [],
    allow_credentials=False,  # Bearer token, nao cookie -- nao precisa de credentials
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)

# CSP construida a partir do que este projeto realmente carrega hoje:
#   - style-src precisa de 'unsafe-inline': o hero (TextMorph) injeta
#     <style> dinamico via JS para as keyframes, e o React usa style={{}}
#     inline em quase todo componente. Trocar isso por nonce/hash exigiria
#     reescrever ambos -- fora do escopo deste patch.
#   - fonts.googleapis.com/fonts.gstatic.com: Google Fonts, usado no
#     index.html do hero e do /app.
#   - img-src inclui images.unsplash.com e i.ibb.co: e de onde vem hoje
#     as imagens de produto/post em frontend/src/App.tsx. Tambem inclui
#     raw.githubusercontent.com, usado pelo icone da Alcateia em
#     email_confirmed.html (mesmo host ja referenciado no e-mail de
#     confirmacao, email_supabase.html). Adicione novos dominios aqui se
#     o app passar a usar outro host de imagem.
#   - a documentacao Swagger do FastAPI usa assets do jsdelivr e um pequeno
#     script inline gerado pelo proprio FastAPI para inicializar a UI.
_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data: https://images.unsplash.com https://i.ibb.co https://raw.githubusercontent.com; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = _CSP
    # Defensivo: remove esses headers SE algum codigo/dependencia algum
    # dia vier a setá-los. Nao remove o "Server: uvicorn" que o proprio
    # uvicorn injeta depois da resposta sair daqui -- isso so se resolve
    # com `--no-server-header` no comando de start (ver docstring do
    # modulo, topo do arquivo).
    if "X-Powered-By" in response.headers:
        del response.headers["X-Powered-By"]
    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response


app.mount("/static", StaticFiles(directory="app/templates/static"), name="static")

# ── React app ("Preview") ────────────────────────────────────────────
# Build gerado em frontend/dist (ver README-preview.md / FIGMA_PUBLIC_URL=/app).
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

if (FRONTEND_DIST / "assets").is_dir():
    # Registrado antes do fallback abaixo: requests para
    # /app/assets/index-abc123.js resolvem aqui primeiro.
    app.mount(
        "/app/assets",
        StaticFiles(directory=FRONTEND_DIST / "assets"),
        name="react-assets",
    )
else:
    print(
        f"[atq-api] Aviso: {FRONTEND_DIST / 'assets'} nao encontrado -- "
        "rode o build do frontend antes de acessar /app."
    )

app.include_router(seo.router)
app.include_router(auth.router)
app.include_router(sheets.router)
app.include_router(profile.router)
app.include_router(marketplace.router)

@app.get("/api/health")
async def health_check():
    return{
        "status": "ok",
        "service": "API // ATQ",
        "version": "1.0.2-alpha",
        "debug": settings.debug
    }


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return templates.TemplateResponse(
        name="index.html",
        request=request,
        context={"title": "ATQ API", "version": "1.0.2-alpha", "debug": settings.debug},
    )


@app.get("/app", include_in_schema=False)
@app.get("/app/{full_path:path}", include_in_schema=False)
async def serve_react_app(full_path: str = ""):
    """
    Serve o SPA React para /app e qualquer rota client-side sob ele
    (ex.: /app/dashboard). Sempre devolve o mesmo index.html
    independente de `full_path`, entao dar refresh numa rota interna
    do React nao gera 404 do FastAPI.
    """
    index_file = FRONTEND_DIST / "index.html"
    if not index_file.is_file():
        return HTMLResponse(
            "<h1>Preview indisponivel</h1>"
            "<p>O frontend ainda nao foi buildado.</p>",
            status_code=503,
        )
    return FileResponse(index_file)
