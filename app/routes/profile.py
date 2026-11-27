"""
app/routes/profile.py -- Perfil do usuario logado.

O arquivo original importava `templates` de `app.main` (import circular:
main.py importa este modulo, e este modulo importava de volta de
main.py) e retornava trechos de HTML soltos -- resquicio de uma versao
que talvez tenha servido paginas server-side. Como esta API alimenta o
app Flet (que consome JSON), as rotas abaixo sao JSON puro. Se no futuro
voce quiser paginas HTML server-side (ex.: um painel web), crie um router
separado (`app/routes/web.py`) que importa `templates` de `app.config`
diretamente -- nunca de `app.main`.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from postgrest.exceptions import APIError
from supabase import AsyncClient

from app.config import get_db
from app.schemas.profile import ProfileOut, ProfileUpdateRequest
from app.utils.deps import get_current_user
from app.utils.security import AuthenticatedUser

router = APIRouter(prefix="/profile", tags=["profile"])


def _as_profile_mapping(data: object | None) -> dict[str, Any]:
    return data if isinstance(data, dict) else {}


@router.get("/me", response_model=ProfileOut)
async def get_my_profile(
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    result = (
        await db.table("profiles")
        .select("id, name, username, curso, avatar_url, role")
        .eq("id", user.id)
        .maybe_single()
        .execute()
    )
    profile_data = _as_profile_mapping(getattr(result, "data", None))
    if not profile_data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Perfil nao encontrado.")
    return ProfileOut(**profile_data)


@router.patch("/me", response_model=ProfileOut)
async def update_my_profile(
    changes: ProfileUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    payload = {k: v for k, v in changes.model_dump(exclude_unset=True).items() if v is not None}
    if not payload:
        return await get_my_profile(user=user, db=db)

    try:
        await db.table("profiles").update(payload).eq("id", user.id).execute()
    except APIError as exc:
        # Ex.: username duplicado (UNIQUE constraint) -- mensagem clara
        # em vez de vazar o erro cru do Postgres para o cliente.
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nome de usuario ja esta em uso.") from exc

    return await get_my_profile(user=user, db=db)
