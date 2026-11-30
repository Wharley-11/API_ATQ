from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase import AsyncClient

from app.config import get_db
from app.utils.security import AuthenticatedUser, resolve_authenticated_user

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncClient = Depends(get_db),
) -> AuthenticatedUser:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await resolve_authenticated_user(credentials.credentials, db)


async def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncClient = Depends(get_db),
) -> AuthenticatedUser | None:

    if credentials is None:
        return None
    try:
        return await resolve_authenticated_user(credentials.credentials, db)
    except HTTPException:
        return None


def require_role(minimum_role: int):

    async def _dependency(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role < minimum_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Voce nao tem permissão para acessar este recurso.",
            )
        return user

    return _dependency


require_seller = require_role(2)
require_admin = require_role(3)
