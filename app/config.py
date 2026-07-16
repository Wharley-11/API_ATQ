from pydantic_settings import BaseSettings, SettingsConfigDict
import json
from supabase import create_client, Client
import os

env = os.path.abspath(".env")

class Settings(BaseSettings):
    database_url: str
    debug: bool = False
    supabase_key: str
    supabase_secret_key: str
    json_google_key_sheets: str

    # Configuração para carregar automaticamente do .env
    model_config = SettingsConfigDict(env_file=env, env_file_encoding="utf-8")

# Instância global de configuração
settings = Settings()

supabase: Client = create_client(settings.database_url, settings.supabase_key)
supabase_admin = create_client(settings.database_url, settings.supabase_secret_key)
