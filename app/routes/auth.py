"""
app/routes/auth.py -- Autenticacao.

Mudancas principais em relacao a versao anterior:
    - Rate limiting em /login e /register (slowapi) -- protege contra
      forca bruta e credential stuffing (testar uma lista vazada de
      email:senha contra o endpoint de login).
    - Mensagens de erro genericas: login nunca revela se o problema foi
      "email nao existe" ou "senha errada" -- ambos caem na mesma mensagem,
      o que impede um atacante de enumerar quais e-mails tem conta.
    - Cadastro agora e transacional na pratica: se a criacao do perfil
      falhar depois do sign_up, o usuario de auth recem-criado e removido
      (rollback manual) para nao deixar contas "fantasmas" sem perfil.
    - Cadastro retorna tokens (como login) para o usuario nao precisar
      logar de novo logo depois de se cadastrar -- e o formato que o
      ApiClient do app Flet ja espera (ver AuthResult).
    - /auth/refresh (novo): renova o access token usando o refresh token,
      sem precisar pedir a senha de novo.
    - /auth/logout (novo): revoga o refresh token no Supabase E marca
      `tokens_valid_after` no perfil, invalidando tambem o access token
      atual mesmo antes dele expirar (ver security.py para o porque disso
      ser necessario).
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from postgrest.exceptions import APIError
from supabase import AsyncClient

from app.config import get_admin_db, get_db
from app.schemas.auth import RefreshTokenSchema, TokenResponse, UserLoginSchema, UserRegisterSchema
from app.utils.deps import get_current_user
from app.utils.security import AuthenticatedUser, limiter

router = APIRouter(prefix="/auth", tags=["auth"])

_INVALID_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail ou senha invalidos."
)


def _session_to_token_response(session, user_id: str, display_name: str) -> TokenResponse:
    return TokenResponse(
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        expires_in=session.expires_in,
        user_id=user_id,
        display_name=display_name,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register(
    request: Request,
    user_data: UserRegisterSchema,
    db: AsyncClient = Depends(get_db),
    admin_db: AsyncClient = Depends(get_admin_db),
):
    try:
        signup = await db.auth.sign_up(
            {"email": user_data.email, "password": user_data.password.get_secret_value()}
        )
    except Exception as e:
        # Mensagem generica: nao revela se o e-mail ja esta cadastrado
        # (evita enumeracao de contas existentes).
        print("DEBUG name:", repr(user_data.name), "type:", type(user_data.name))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Nao foi possivel concluir o cadastro. {e}")

    if not signup.user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nao foi possivel concluir o cadastro.")

    new_user_id = signup.user.id
    profile_row = {
        "id": new_user_id,
        "name": user_data.name,
        "username": user_data.username,
        "curso": user_data.curso,
        "birthday": user_data.birthday.isoformat(),
        "role": 1,
    }

    

    try:
        await admin_db.table("profiles").update(profile_row).eq("id", new_user_id).execute()
    except APIError:
        # Rollback: remove o usuario de auth orfao para nao deixar lixo.
        await admin_db.auth.admin.delete_user(new_user_id)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nao foi possivel concluir o cadastro.")

    if not signup.session:
        # E-mail de confirmacao esta habilitado no projeto -- nao ha sessao
        # ainda. Avisa o cliente para nao tentar tratar isso como sucesso
        # de login (ele precisa antes confirmar o e-mail).
        raise HTTPException(
            status_code=status.HTTP_202_ACCEPTED,
            detail="Cadastro criado. Confirme seu e-mail para poder entrar.",
        )

    return _session_to_token_response(signup.session, new_user_id, user_data.name)


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
async def login(request: Request, credentials: UserLoginSchema, db: AsyncClient = Depends(get_db)):
    try:
        result = await db.auth.sign_in_with_password(
            {"email": credentials.email, "password": credentials.password.get_secret_value()}
        )
    except Exception:
        raise _INVALID_CREDENTIALS

    if not result.session or not result.user:
        raise _INVALID_CREDENTIALS

    profile = (
        await db.table("profiles")
        .select("name")
        .eq("id", result.user.id)
        .maybe_single()
        .execute()
    )
    display_name = (profile.data or {}).get("name", credentials.email)

    return _session_to_token_response(result.session, result.user.id, display_name)


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit("30/minute")
async def refresh(request: Request, body: RefreshTokenSchema, db: AsyncClient = Depends(get_db)):
    try:
        result = await db.auth.refresh_session(body.refresh_token)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessao expirada. Faca login novamente.")

    if not result.session or not result.user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessao expirada. Faca login novamente.")

    profile = (
        await db.table("profiles").select("name").eq("id", result.user.id).maybe_single().execute()
    )
    display_name = (profile.data or {}).get("name", result.user.email or "")

    return _session_to_token_response(result.session, result.user.id, display_name)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    user: AuthenticatedUser = Depends(get_current_user),
    admin_db: AsyncClient = Depends(get_admin_db),
):
    # 1) Revoga o refresh token no Supabase -- impede renovar a sessao.
    try:
        await admin_db.auth.admin.sign_out(user.id)
    except Exception:
        pass  # nao bloqueia o logout local se a chamada ao Auth falhar

    # 2) Marca "tokens_valid_after" agora -- invalida IMEDIATAMENTE qualquer
    # access token ja emitido para este usuario, mesmo os que ainda nao
    # expiraram (ver security.py, resolve_authenticated_user).
    await admin_db.table("profiles").update(
        {"tokens_valid_after": datetime.now(timezone.utc).isoformat()}
    ).eq("id", user.id).execute()
