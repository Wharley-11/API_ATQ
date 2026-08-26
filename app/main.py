"""
app/main.py -- Ponto de entrada da API.

Adicoes de seguranca/performance neste arquivo:
    - `lifespan` (de app.config): cria os clients Supabase assincronos uma
      unica vez no startup, em vez de um client sincrono por import.
    - CORS restrito a `settings.cors_allowed_origins` -- nunca "*".
    - Middleware de headers de seguranca (HSTS, nosniff, no-frame).
    - Rate limiter (slowapi) registrado globalmente -- os limites em si
      sao declarados por rota com `@limiter.limit(...)` (ver routes/auth.py
      e routes/marketplace.py).

Adicoes de frontend (React "Preview"):
    - `FRONTEND_DIST` aponta para o build (Vite) do app React em
      `frontend/dist`, gerado com `FIGMA_PUBLIC_URL=/app pnpm build`.
    - Mount de `/app/assets` -> `frontend/dist/assets`, condicional: so
      monta se a pasta existir, para a API nao quebrar no startup antes
      do primeiro build.
    - Fallback de rota `/app` e `/app/{full_path:path}`: sempre devolve o
      mesmo `index.html` do build, para o React cuidar do roteamento
      interno sem 404 no FastAPI (ex.: refresh numa rota client-side).
"""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=False)  # precisa rodar antes de `from app.config import settings`

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import lifespan, settings, templates
from app.routes import auth, marketplace, profile, sheets
from app.utils.security import limiter

app = FastAPI(
    title="ATQ API",
    description="API ATQ Automation and Comunication",
    version="1.0.2-alpha",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None, 
    openapi_url=None 
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins or [],
    allow_credentials=False,  # Bearer token, nao cookie -- nao precisa de credentials
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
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
        "rode o build do frontend (envie uma mensagem para o suporte: wharley.saraiva@outlook.com) antes de acessar /app."
    )

app.include_router(auth.router)
app.include_router(sheets.router)
app.include_router(profile.router)
app.include_router(marketplace.router)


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
            "<p>O frontend ainda nao foi buildado. Envie um e-mail para o suporte: wharley.saraiva@outlook.com.</p>",
            status_code=503,
        )
    return FileResponse(index_file)