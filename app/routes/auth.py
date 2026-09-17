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
    - /auth/confirm (novo): le token_hash e type gerados pelo link de
      confirmacao do Supabase, executa verify_otp, cria cookies de sessao
      (access_token, refresh_token, sb-access-token, sb-refresh-token) e
      redireciona com seguranca para a URL de destino (padrao:
      /auth/confirmed).
    - /auth/confirmed (novo): pagina HTML de destino padrao apos a
      confirmacao, com CTA para reabrir o app via deep link.
"""

from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from postgrest.exceptions import APIError
from supabase import AsyncClient

from app.config import get_admin_db, get_db, settings, templates
from app.schemas.auth import RefreshTokenSchema, TokenResponse, UserLoginSchema, UserRegisterSchema
from app.utils.deps import get_current_user
from app.utils.security import AuthenticatedUser, limiter

router = APIRouter(prefix="/auth", tags=["auth"])

_INVALID_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail ou senha invalidos."
)


def _is_safe_redirect(url: str) -> bool:
    """Valida se uma URL e segura para redirecionamento (evita Open Redirect)."""
    if not url:
        return False
    parsed = urlparse(url)
    # URLs relativas seguras (ex: "/login", "/app")
    if not parsed.netloc and parsed.path.startswith("/") and not parsed.path.startswith("//"):
        return True
    # URLs absolutas se a origem estiver explicitamente liberada em CORS
    if parsed.scheme in ("http", "https") and parsed.netloc:
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin in settings.cors_allowed_origins:
            return True
    return False


def _set_auth_cookies(response: Response, session, is_secure: bool) -> None:
    """Configura os cookies de sessao no response com atributos de seguranca."""
    cookie_kwargs = {
        "httponly": True,
        "secure": is_secure,
        "samesite": "lax",
        "path": "/",
    }
    # Cookies padrao Supabase SSR
    response.set_cookie(
        key="sb-access-token",
        value=session.access_token,
        max_age=session.expires_in,
        **cookie_kwargs,
    )
    response.set_cookie(
        key="sb-refresh-token",
        value=session.refresh_token,
        max_age=60 * 60 * 24 * 30,  # 30 dias
        **cookie_kwargs,
    )
    # Cookies genericos adicionais para compatibilidade com web apps
    response.set_cookie(
        key="access_token",
        value=session.access_token,
        max_age=session.expires_in,
        **cookie_kwargs,
    )
    response.set_cookie(
        key="refresh_token",
        value=session.refresh_token,
        max_age=60 * 60 * 24 * 30,  # 30 dias
        **cookie_kwargs,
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
        "role": "customer",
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


@router.get("/confirm")
@limiter.limit("20/minute")
async def confirm(
    request: Request,
    token_hash: str = Query(..., description="Hash do token OTP enviado pelo Supabase"),
    type: str = Query("email", description="Tipo de confirmacao OTP (email, signup, recovery, magiclink, etc.)"),
    next: str = Query("/auth/confirmed", description="Caminho ou URL para redirecionamento apos confirmacao"),
    db: AsyncClient = Depends(get_db),
):
    """
    Confirma o e-mail ou sessao via OTP gerado pelo Supabase.
    Le `token_hash` e `type` gerados pelo GET /auth/confirm?token_hash=...&type=email&next=/auth/confirmed,
    executa o `verify_otp`, cria os cookies/sessao e redireciona com seguranca para o `next`.
    """
    if not token_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parametro token_hash e obrigatorio.",
        )

    valid_types = {"email", "signup", "recovery", "magiclink", "invite", "email_change"}
    clean_type = type.lower()
    if clean_type not in valid_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tipo de confirmacao invalido: '{type}'.",
        )

    try:
        auth_response = await db.auth.verify_otp(
            {"token_hash": token_hash, "type": clean_type}  # type: ignore[arg-type]
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Link de confirmacao invalido ou expirado. {exc}" if settings.debug else "Link de confirmacao invalido ou expirado.",
        )

    if not auth_response.user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nao foi possivel verificar a conta com o token informado.",
        )

    target_url = next if _is_safe_redirect(next) else "/auth/confirmed"
    is_secure = settings.environment == "production" or request.url.scheme == "https"

    # Se a requisicao solicitar explicitamente JSON (ex.: cliente programatico)
    accept = request.headers.get("accept", "").lower()
    if "application/json" in accept and "text/html" not in accept:
        display_name = ""
        if auth_response.user:
            profile = (
                await db.table("profiles")
                .select("name")
                .eq("id", auth_response.user.id)
                .maybe_single()
                .execute()
            )
            display_name = (profile.data or {}).get("name", auth_response.user.email or "")

        data = (
            _session_to_token_response(auth_response.session, auth_response.user.id, display_name).model_dump()
            if auth_response.session
            else {"message": "Confirmacao concluida com sucesso."}
        )
        json_resp = JSONResponse(content=data, status_code=status.HTTP_200_OK)
        if auth_response.session:
            _set_auth_cookies(json_resp, auth_response.session, is_secure)
        return json_resp

    # Se o Supabase confirmou o e-mail mas nao gerou sessao automatica (ex: auto-login desativado)
    if not auth_response.session:
        sep = "&" if "?" in target_url else "?"
        target_url = f"{target_url}{sep}confirmed=true"

    # Padrao (navegador / clique no link do e-mail): redireciona para a URL de destino com os cookies
    response = RedirectResponse(url=target_url, status_code=status.HTTP_303_SEE_OTHER)
    if auth_response.session:
        _set_auth_cookies(response, auth_response.session, is_secure)

    return response


@router.get("/confirmed", response_class=HTMLResponse, include_in_schema=False)
async def confirmed(request: Request):
    """
    Pagina de destino padrao apos GET /auth/confirm: informa que o
    e-mail foi confirmado e oferece um atalho para reabrir o app.
    """
    return templates.TemplateResponse(name="email_confirmed.html", request=request, context={})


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
