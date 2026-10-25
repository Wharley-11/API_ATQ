"""
app/schemas/profile.py -- Schemas de perfil.

O `Profile_Content` original sobrescrevia `__init__` de um `BaseModel` do
Pydantic sem chamar `super().__init__()`, o que quebra a inicializacao
interna do Pydantic v2 (o modelo nunca fica de fato validado). Como esta
API serve o app Flet (que manda JSON, nao multipart form), a forma correta
e um `BaseModel` comum -- sem truques de `Form(...)` no `__init__`.
"""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Union


class ProfileOut(BaseModel):
    id: str
    name: str
    username: str
    curso: str | None = None
    avatar_url: str | None = None
    role: Union[str, int]


class ProfileUpdateRequest(BaseModel):
    """Todos os campos opcionais -- PATCH parcial."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    username: str | None = Field(default=None, min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_.]+$")
    curso: str | None = Field(default=None, max_length=120)
    avatar_url: str | None = None
