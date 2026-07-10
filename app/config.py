from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str
    secret_key: str
    debug: bool = False

    # Configuração para carregar automaticamente do .env
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

# Instância global de configuração
settings = Settings()


"""
Para usar as configurações no projeto, necessita:
from config import settings


"""