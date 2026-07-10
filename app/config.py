from pydantic_settings import BaseSettings, SettingsConfigDict
from supabase import create_client, Client


class Settings(BaseSettings):
    database_url: str
    secret_key: str
    debug: bool = False
    supabase_url: str
    supabase_key: str

    # Configuração para carregar automaticamente do .env
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

# Instância global de configuração
settings = Settings()

supabase: Client = create_client(settings.supabase_url, settings.supabase_key)

"""
Para usar as configurações no projeto, necessita:
from config import settings


"""