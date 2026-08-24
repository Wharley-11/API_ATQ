"""
app/utils/deps.py -- Dependencias de autenticacao e autorizacao (FastAPI Depends).

Convencao de papel (coluna `role` em `profiles`, inteiro):
    1 = cliente comum (padrao)
    2 = vendedor (seller) -- pode gerenciar produtos e ver pedidos proprios
    3 = administrador -- alem de tudo do vendedor, pode alterar status de
        qualquer pedido e acessar operacoes administrativas

Cada dependencia abaixo devolve um `AuthenticatedUser` (ver security.py) ou
lanca 401/403. Como o FastAPI cacheia o resultado de uma dependencia por
requisicao, usar `get_current_user` varias vezes na mesma rota nao repete
a validacao nem a consulta ao banco.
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
            detail="Autenticacao necessaria.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await resolve_authenticated_user(credentials.credentials, db)


async def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncClient = Depends(get_db),
) -> AuthenticatedUser | None:
    """Para rotas publicas que mudam de comportamento se o usuario estiver logado."""
    if credentials is None:
        return None
    try:
        return await resolve_authenticated_user(credentials.credentials, db)
    except HTTPException:
        return None


def require_role(minimum_role: int):
    """
    Fabrica de dependencia: `Depends(require_role(2))` exige papel >= 2
    (vendedor ou superior). Centraliza a checagem de autorizacao em vez de
    repetir `if role < 2: raise ...` em cada rota (como no codigo original).
    """

    async def _dependency(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role < minimum_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Voce nao tem permissao para acessar este recurso.",
            )
        return user

    return _dependency


# Atalhos usados nas rotas -- ver convencao de papel no topo do arquivo.
require_seller = require_role(2)
require_admin = require_role(3)
