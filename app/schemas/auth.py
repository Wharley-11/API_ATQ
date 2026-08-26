"""
app/schemas/auth.py -- Schemas de autenticacao.

Mudancas em relacao a versao anterior:
    - `password` agora e `SecretStr`: o Pydantic mascara o valor em
      `repr()`/logs por padrao (`SecretStr('**********')`), reduzindo o
      risco de a senha vazar acidentalmente em um log de erro. Ainda e
      responsabilidade de quem consome o valor chamar `.get_secret_value()`
      no lugar certo e nao logar esse retorno.
    - Validacao de forca de senha via `field_validator` (usa a mesma regra
      de app/utils/security.py, entao login e cadastro nunca divergem).
    - `TokenResponse` centraliza o formato de retorno de login/registro/
      refresh -- e o mesmo shape que o ApiClient do app Flet ja espera
      (token, user_id, display_name), so que explicito e documentado aqui.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator

from app.utils.security import is_strong_password


class UserRegisterSchema(BaseModel):
    email: EmailStr
    password: SecretStr
    name: str = Field(min_length=1, max_length=300)
    username: str = Field(min_length=4, max_length=32, pattern=r"^[a-zA-Z0-9_.]+$")
    curso: str = Field(min_length=1, max_length=120)
    birthday: date

    @field_validator("password")
    @classmethod
    def _validate_password_strength(cls, value: SecretStr) -> SecretStr:
        if not is_strong_password(value.get_secret_value()):
            raise ValueError("A senha precisa ter ao menos 8 caracteres, com letras e numeros.")
        return value

    @field_validator("name")
    @classmethod
    def _validate_name_strength(cls, value: str) -> str:
        if not value or not str(value).strip():
            raise ValueError("O nome é um campo obrigatório a ser preenchido")
        return value



class UserLoginSchema(BaseModel):
    email: EmailStr
    password: SecretStr


class RefreshTokenSchema(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: str
    display_name: str
