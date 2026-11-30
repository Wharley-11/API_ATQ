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
