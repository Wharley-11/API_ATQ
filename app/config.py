from pydantic_settings import BaseSettings, SettingsConfigDict
from supabase import create_client, Client
from fastapi.templating import Jinja2Templates
import os

env = os.path.abspath(".env")

templates = Jinja2Templates(directory="app/templates/html")

class Settings(BaseSettings):
    database_url: str
    debug: bool = False
    supabase_key: str
    supabase_secret_key: str

    # Configuração para carregar automaticamente do .env
    model_config = SettingsConfigDict(env_file=env, env_file_encoding="utf-8")

# Instância global de configuração
settings = Settings()

supabase: Client = create_client(settings.database_url, settings.supabase_key)
supabase_admin = create_client(settings.database_url, settings.supabase_secret_key)
