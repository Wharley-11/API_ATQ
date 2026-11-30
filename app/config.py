from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncIterator, Callable, List, cast

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from supabase import AsyncClient, acreate_client

from app.utils.cache import CacheStore, create_cache

env = os.path.abspath(".env")

templates = Jinja2Templates(directory="app/templates/html")


class Settings(BaseSettings):

    database_url: str
    supabase_key: str
    supabase_secret_key: str

    supabase_jwt_secret: str = ""

    debug: bool = False
    environment: str = "development"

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

    public_base_url: str = "https://api-atq.onrender.com"

    mp_access_token: str = ""
    mp_webhook_secret: str = ""

    melhor_envio_token: str = ""
    melhor_envio_sandbox: bool = True
    melhor_envio_contact_email: str = "wharley.saraiva@outlook.com"

    support_email: str = "wharley.saraiva@outlook.com"
    resend_api_key: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""

    google_credentials_file: str = "credentials.json"
    GOOGLE_SCOPES: List[str] = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]

    MAX_FILE_SIZE: int = 10 * 1024 * 1024
    ALLOWED_EXTENSIONS: List[str] = ["pdf"]

    CACHE_TTL: int = 3600
    redis_url: str = ""
    public_catalog_cache_ttl_seconds: int = Field(default=30, ge=1, le=300)

    model_config = SettingsConfigDict(env_file=env, env_file_encoding="utf-8")


settings_factory = cast(Callable[[], Settings], Settings)
settings = settings_factory()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.supabase = await acreate_client(settings.database_url, settings.supabase_key)
    app.state.supabase_admin = await acreate_client(settings.database_url, settings.supabase_secret_key)
    app.state.cache = create_cache(settings.redis_url, settings.environment)
    try:
        yield
    finally:
        await app.state.cache.close()


def get_db(request: Request) -> AsyncClient:
    return request.app.state.supabase


def get_admin_db(request: Request) -> AsyncClient:
    return request.app.state.supabase_admin


def get_cache(request: Request) -> CacheStore:
    return request.app.state.cache
