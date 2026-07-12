from pydantic_settings import BaseSettings, SettingsConfigDict
from supabase import create_client, Client


class Settings(BaseSettings):
    database_url: str
    secret_key: str
    debug: bool = False
    supabase_url: str
    supabase_key: str

    # Configuração para carregar automaticamente do .env
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

# Instância global de configuração
settings = Settings()
url = settings.supabase_url.split("/auth")[0]
print(url, settings.supabase_key, settings.secret_key)
supabase: Client = create_client(url, settings.supabase_key)
