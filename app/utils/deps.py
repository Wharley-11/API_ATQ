"""
app/utils/deps.py -- Dependencias de autenticação e autorização (FastAPI Depends).

    Como o app e o banco de dados trata os clients com uma hierarquia de funções, dadas por:
    role em profiles, há uma convenção de papel: cliente (padrão); vendedor (seller) e admin
    1. Vendedor: pode gerenciar produtos e ver os pedidos PRÓPRIOS
    2. Admin: além das funções do vendedor, pode alterar status de qualquer pedido e acessar tudo 

    Cada dependência, devolve "AuthenticatedUser" (ver security.py) ou lança 401/403.
    (deixou de ser usado o get_current_user na primeira versão)
"""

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
    # Para rotas publicas que mudam de comportamento se o usuario estiver logado -- Recomendação da IA
    if credentials is None:
        return None
    try:
        return await resolve_authenticated_user(credentials.credentials, db)
    except HTTPException:
        return None


def require_role(minimum_role: int):
    """
    Agora, basta usar "Depends(require_role(2))" para exigir papel >= 2;
    Não é mais feito com if role < 2: raise .....
    """

    async def _dependency(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role < minimum_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Voce nao tem permissão para acessar este recurso.",
            )
        return user

    return _dependency


# Atalhos usados nas rotas
require_seller = require_role(2)
require_admin = require_role(3)
