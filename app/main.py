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
"""

from __future__ import annotations

from dotenv import load_dotenv

load_dotenv(override=False)  # precisa rodar antes de `from app.config import settings`

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import lifespan, settings, templates
from app.routes import auth, marketplace, profile, sheets
from app.utils.security import limiter

app = FastAPI(
    title="ATQ API",
    description="API ATQ Automation and Comunication",
    version="1.0.1-alpha",
    lifespan=lifespan,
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


app.mount("/static", StaticFiles(directory="app/templates/html/static"), name="static")

app.include_router(auth.router)
app.include_router(sheets.router)
app.include_router(profile.router)
app.include_router(marketplace.router)


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return templates.TemplateResponse(
        name="index.html",
        request=request,
        context={"title": "ATQ API", "version": "0.0.1-alpha", "debug": settings.debug},
    )
