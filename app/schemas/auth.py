from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator, model_validator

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


class PasswordRecoveryRequest(BaseModel):
    email: EmailStr = Field(max_length=320)


class PasswordResetRequest(BaseModel):
    token_hash: str = Field(min_length=1, max_length=2048)
    new_password: SecretStr = Field(min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def _validate_new_password_strength(cls, value: SecretStr) -> SecretStr:
        if not is_strong_password(value.get_secret_value()):
            raise ValueError("A senha precisa ter ao menos 8 caracteres, com letras e numeros.")
        return value


class PasswordChangeRequest(BaseModel):
    current_password: SecretStr = Field(min_length=1, max_length=72)
    new_password: SecretStr = Field(min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def _validate_new_password_strength(cls, value: SecretStr) -> SecretStr:
        if not is_strong_password(value.get_secret_value()):
            raise ValueError("A senha precisa ter ao menos 8 caracteres, com letras e numeros.")
        return value

    @model_validator(mode="after")
    def _reject_unchanged_password(self) -> "PasswordChangeRequest":
        if self.current_password.get_secret_value() == self.new_password.get_secret_value():
            raise ValueError("A nova senha deve ser diferente da senha atual.")
        return self


class EmailChangeRequest(BaseModel):
    current_password: SecretStr = Field(min_length=1, max_length=72)
    new_email: EmailStr = Field(max_length=320)


class AccountDeletionRequest(BaseModel):
    current_password: SecretStr = Field(min_length=1, max_length=72)
    confirmation: Literal["EXCLUIR_CONTA"]


class AccountMessageResponse(BaseModel):
    message: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: str
    display_name: str
