from __future__ import annotations

from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv(override=False)

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import lifespan, settings, templates
from app.routes import auth, marketplace, posts, profile, seo, sheets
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


app.add_exception_handler(StarletteHTTPException, cast(Any, http_exception_handler))
app.add_exception_handler(RequestValidationError, cast(Any, validation_exception_handler))
app.add_exception_handler(Exception, cast(Any, unhandled_exception_handler))

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins or [],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)


_supabase_url = urlsplit(settings.database_url)
_supabase_origin = (
    f"{_supabase_url.scheme}://{_supabase_url.netloc}"
    if _supabase_url.scheme in {"http", "https"} and _supabase_url.netloc
    else ""
)
_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data: https://images.unsplash.com https://i.ibb.co "
    f"https://raw.githubusercontent.com {_supabase_origin}; "
    f"media-src 'self' {_supabase_origin}; "
    f"connect-src 'self' {_supabase_origin}; "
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

    if "X-Powered-By" in response.headers:
        del response.headers["X-Powered-By"]
    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response


app.mount("/static", StaticFiles(directory="app/templates/static"), name="static")


FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

if (FRONTEND_DIST / "assets").is_dir():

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
app.include_router(posts.router)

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
        context={
            "title": "ATQ API",
            "version": "1.0.2-alpha",
            "debug": settings.debug,
            "public_base_url": settings.public_base_url.rstrip("/"),
        },
    )


@app.get("/app", include_in_schema=False)
@app.get("/app/{full_path:path}", include_in_schema=False)
async def serve_react_app(full_path: str = ""):
    index_file = FRONTEND_DIST / "index.html"
    if not index_file.is_file():
        return HTMLResponse(
            "<h1>Preview indisponivel</h1>"
            "<p>O frontend ainda nao foi buildado.</p>",
            status_code=503,
        )
    return FileResponse(index_file)
