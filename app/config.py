from pydantic_settings import BaseSettings, SettingsConfigDict
from supabase import create_client, Client

class Settings(BaseSettings):
    database_url: str
    secret_key: str
    debug: bool = False
    supabase_url: str
    supabase_key: str
    json_google_key_sheets: str

    # Configuração para carregar automaticamente do .env
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

# Instância global de configuração
settings = Settings()

url = settings.supabase_url.split("/auth")[0]
settings.supabase_key = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im1qcHlsYmF3Y29md2hmdHBnamhnIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODM3MDIxMTQsImV4cCI6MjA5OTI3ODExNH0.UFm-6QFTPv01NAFc7oUHiofTczrcewfCZOHlmTCVy54"
print(url, settings.supabase_key, settings.secret_key)
supabase: Client = create_client(url, settings.supabase_key)
