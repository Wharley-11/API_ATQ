"""
app/config.py — Configuracao central da aplicacao.

MUDANCA DE PERFORMANCE MAIS IMPORTANTE DESTE ARQUIVO:
    O client Supabase deixou de ser criado de forma sincrona no import do
    modulo (`create_client`) e passou a ser um AsyncClient (`acreate_client`),
    criado uma unica vez no startup da aplicacao (lifespan) e reaproveitado
    em todas as requisicoes via injecao de dependencia.

    Por que isso importa: com o client sincrono, toda chamada ao Supabase
    dentro de uma rota `async def` ou bloqueia o event loop, ou (no caso de
    rotas `def` sincronas) precisa ser despachada para a threadpool do
    Starlette -- que tem um numero limitado de workers (40 por padrao) e vira
    gargalo sob carga concorrente. Com o client assincrono, os requests HTTP
    para o Supabase usam I/O nao bloqueante de verdade.

Duas instancias:
    - `supabase`: client anonimo/publishable key -- respeita Row Level
      Security (RLS). E o client que a maioria das rotas deve usar.
    - `supabase_admin`: client com a service_role key -- ignora RLS. So deve
      ser usado onde e estritamente necessario (ex.: criar perfil logo apos
      o cadastro, operacoes administrativas). Nunca repasse esse client, nem
      dados obtidos por ele, diretamente para fora sem revisao.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncIterator, List

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from supabase import AsyncClient, acreate_client

from app.utils.cache import CacheStore, create_cache

env = os.path.abspath(".env")

templates = Jinja2Templates(directory="app/templates/html")


class Settings(BaseSettings):
    # --- Supabase -----------------------------------------------------
    database_url: str
    supabase_key: str  # anon/publishable key
    supabase_secret_key: str  # service_role key -- nunca expor

    # Segredo estatico (HS256) usado apenas em projetos Supabase legados
    # que ainda nao migraram para chaves assimetricas (JWKS). Se vazio,
    # o app usa JWKS automaticamente (ver app/utils/security.py).
    supabase_jwt_secret: str = ""

    debug: bool = False
    environment: str = "development" # development | production

    # --- CORS -----------------------------------------------------------
    # Nunca use "*" em producao com credenciais -- liste os dominios reais
    # do app (ex.: o dominio do seu backend admin, se houver um painel web).
    cors_allowed_origins: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def include_atq_automacoes_origin(self) -> "Settings":
        for origin in (
            "https://atqautomacoes.onrender.com",
            "http://localhost:8443",
        ):
            if origin not in self.cors_allowed_origins:
                self.cors_allowed_origins.append(origin)
        return self

    # --- SEO / URL publica --------------------------------------------
    # Usada para montar a tag <Sitemap:> do robots.txt e o <loc> do
    # sitemap.xml (ver app/routes/seo.py). Troque no .env quando o
    # dominio final (custom domain) estiver configurado no Render.
    public_base_url: str = "https://api-atq.onrender.com"

    # --- Mercado Pago (checkout) ----------------------------------------
    mp_access_token: str = ""
    mp_webhook_secret: str = ""

    # --- Melhor Envio (frete) --------------------------------------------
    melhor_envio_token: str = ""
    melhor_envio_sandbox: bool = True
    melhor_envio_contact_email: str = "wharley.saraiva@outlook.com"

    # --- E-mail (tickets de troca/devolucao) -----------------------------
    support_email: str = "wharley.saraiva@outlook.com"
    resend_api_key: str = ""  # se vazio, cai no fallback SMTP
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""

    # --- Google Sheets & Drive ------------------------------------------
    google_credentials_file: str = "credentials.json"
    GOOGLE_SCOPES: List[str] = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]

    # --- Propriedades de segurança - File ------------------------------
    MAX_FILE_SIZE: int = 10 * 1024 * 1024 # 10MB
    ALLOWED_EXTENSIONS: List[str] = ["pdf"]

    # --- Cache ---------------------------------------------------------
    CACHE_TTL: int = 3600 # 1 hora
    redis_url: str = ""
    public_catalog_cache_ttl_seconds: int = Field(default=30, ge=1, le=300)

    model_config = SettingsConfigDict(env_file=env, env_file_encoding="utf-8")


settings = Settings()  # type: ignore[call-arg]


# --------------------------------------------------------------------------
# Clients assincronos -- criados no lifespan, guardados em app.state.
# --------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.supabase = await acreate_client(settings.database_url, settings.supabase_key)
    app.state.supabase_admin = await acreate_client(settings.database_url, settings.supabase_secret_key)
    app.state.cache = create_cache(settings.redis_url, settings.environment)
    try:
        yield
    finally:
        await app.state.cache.close()
    # Nada a fechar explicitamente: o AsyncClient do supabase-py usa httpx
    # internamente e nao expoe um close() publico estavel na versao atual;
    # as conexoes sao recicladas pelo pool do processo ao encerrar.


def get_db(request: Request) -> AsyncClient:
    """Client Supabase com a anon key (respeita RLS). Uso padrao."""
    return request.app.state.supabase


def get_admin_db(request: Request) -> AsyncClient:
    """Client Supabase com a service_role key (ignora RLS). Uso restrito."""
    return request.app.state.supabase_admin


def get_cache(request: Request) -> CacheStore:
    return request.app.state.cache
