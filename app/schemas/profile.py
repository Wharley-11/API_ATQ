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

    name: str | None = Field(default=None, min_length=1, max_length=120)
    username: str | None = Field(default=None, min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_.]+$")
    curso: str | None = Field(default=None, max_length=120)
    avatar_url: str | None = None
