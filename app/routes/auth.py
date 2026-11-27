"""
app/routes/auth.py -- Autenticação.

O que esse código está estruturado a fazer:
    1. Rate limiting; protege contra força bruta e credential stuffing
    2. Mensagens de erro genericas
    3. Cadastro é transacional, ou seja, caso a criação do perfil falhe depois
    de um sign up, o usuário recem criado é deletado (rollback manual), evitando
    contas fantasmas sem perfil
    4. Cadastro retorna tokens (Formato que APIClient do app flet deve esperar... - AuthResult)
    5. /auth/refresh: revoga o access token usando o refresh token, sem pedir senha
    6. /auth/logout: revoga o refresh token no supabase e marca tokens_valid_after no perfil,
    invalidando também o access token atual mesmo antes dele expirar (analisar security.py p/ mais info)
    7. /auth/confirm: lê token_hash e type gerados pelo link de confirmação do supabase, executa verify_otp,
    cria cookies de sessão (access_token, refresh_token, sb-access-token, sb-refresh-token) e por fim,
    redireciona com segurança para /auth/confirmed
    8. /auth/confirmed: pagina html de destino padrão após confirmação, com CTA para reabrir o app via
    deep link. Detalhe, só vai renderizar caso o token 't' é valido e recente (p/ mais detalhes: make_confirm_page_token
    verify_confirm_page_token em security.py), acessando direto pela url, cai em 404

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
from app.utils.security import AuthenticatedUser, limiter, make_confirm_page_token, verify_confirm_page_token

router = APIRouter(prefix="/auth", tags=["auth"])

_INVALID_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail ou senha invalidos."
)


def _is_safe_redirect(url: str) -> bool:
    # Valida se uma URL é segura para redirecionamento (evita Open Redirect).
    if not url:
        return False

    parsed = urlparse(url)
    # URLs relativas seguras (ex: "/login", "/app").
    if not parsed.scheme and not parsed.netloc and parsed.path.startswith("/") and not parsed.path.startswith("//"):
        return True

    # URLs absolutas so entram como seguras se forem da mesma origem autorizada.
    if parsed.scheme in ("http", "https") and parsed.netloc:
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin in settings.cors_allowed_origins:
            return True

    return False

# Não sei mexer com cookies, fique a vontade IA, eu me rendo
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


def _profile_name(profile_data: object | None, fallback: str) -> str:
    if isinstance(profile_data, dict):
        name = profile_data.get("name")
        if isinstance(name, str) and name.strip():
            return name
    return fallback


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
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Não foi possivel concluir o cadastro.")

    if not signup.user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Não foi possivel concluir o cadastro.")

    new_user_id = signup.user.id
    profile_row = {
        "id": new_user_id,
        "name": user_data.name,
        "username": user_data.username,
        "curso": user_data.curso,
        "birthday": user_data.birthday.isoformat(),
        "role": "customer", # role está dando problema com o trigger no supabase ao colocar "role": 0; o que era para ser o normal
        # Solução mais rápida: trocar role para "customer", mas verificar se o problema propaga em outras validações de role
    }

    

    try:
        await admin_db.table("profiles").update(profile_row).eq("id", new_user_id).execute()
    except APIError:
        # Rollback: remove o usuario de auth para evitar contas fantasmas
        await admin_db.auth.admin.delete_user(new_user_id)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Não foi possivel concluir o cadastro.")

    if not signup.session:
        # Aviso para o cliente confirmar email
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
    profile_data = profile.data if isinstance(profile, object) and getattr(profile, "data", None) is not None else None
    display_name = _profile_name(profile_data, credentials.email)

    return _session_to_token_response(result.session, result.user.id, display_name)


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit("30/minute")
async def refresh(request: Request, body: RefreshTokenSchema, db: AsyncClient = Depends(get_db)):
    try:
        result = await db.auth.refresh_session(body.refresh_token)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão expirada. Faça login novamente.")

    if not result.session or not result.user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão expirada. Faça login novamente.")

    profile = (
        await db.table("profiles").select("name").eq("id", result.user.id).maybe_single().execute()
    )
    profile_data = getattr(profile, "data", None)
    display_name = _profile_name(profile_data, result.user.email or "")

    return _session_to_token_response(result.session, result.user.id, display_name)


@router.get("/confirm")
@limiter.limit("20/minute")
async def confirm(
    request: Request,
    token_hash: str = Query(..., description="Hash do token OTP enviado pelo Supabase"),
    type: str = Query("email", description="Tipo de confirmação OTP (email, signup, recovery, magiclink, etc)"),
    next: str = Query("/auth/confirmed", description="Caminho ou URL para redirecionamento após confirmação"),
    db: AsyncClient = Depends(get_db),
):
    """
    Confirma o e-mail ou sessão via OTP gerado pelo Supabase.
    Lê 'token_hash' e 'type' gerados pelo GET /auth/confirm?token_hash=...&type=email&next=/auth/confirmed,
    executa o `verify_otp`, cria os cookies/sessao e redireciona com segurança para o 'next'.
    Ainda repensar a necessidade dos cookies visto que API não vai fazer aproveito disso.
    Talvez um dashboard da API?
    """
    if not token_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parâmetro token_hash e obrigatório.",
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
            detail=f"Link de confirmação inválido ou expirado. {exc}" if settings.debug else "Link de confirmação inválido ou expirado.",
        )

    if not auth_response.user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não foi possivel verificar a conta com o token informado.",
        )

    target_url = next if _is_safe_redirect(next) else "/login"
    is_secure = settings.environment == "production" or request.url.scheme == "https"

    # Se a requisicao solicitar explicitamente JSON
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
            display_name = _profile_name(getattr(profile, "data", None), auth_response.user.email or "")

        data = (
            _session_to_token_response(auth_response.session, auth_response.user.id, display_name).model_dump()
            if auth_response.session
            else {"message": "Confirmação concluída com sucesso."}
        )
        json_resp = JSONResponse(content=data, status_code=status.HTTP_200_OK)
        if auth_response.session:
            _set_auth_cookies(json_resp, auth_response.session, is_secure)
        return json_resp

    # Se o Supabase confirmou o e-mail mas nãp gerou sessão automática
    if not auth_response.session:
        sep = "&" if "?" in target_url else "?"
        target_url = f"{target_url}{sep}confirmed=true"

    # /auth/confirmed exige um token de vida curta na URL (ver verify_confirm_page_token)
    if urlparse(target_url).path == "/auth/confirmed":
        sep = "&" if "?" in target_url else "?"
        target_url = f"{target_url}{sep}t={make_confirm_page_token()}"

    # Padrão (navegador / clique no link do e-mail): redireciona para a URL de destino com os cookies
    response = RedirectResponse(url=target_url, status_code=status.HTTP_303_SEE_OTHER)
    if auth_response.session:
        _set_auth_cookies(response, auth_response.session, is_secure)

    return response


@router.get("/confirmed", response_class=HTMLResponse, include_in_schema=False)
async def confirmed(request: Request, t: str | None = Query(None)):
    """
    Problema documentado em utils, mas: para bloquear qualquer usuário acessar /confirmed,
    foi criado um token HMAC em deps e um leitor. O token é redirecionado para /confirmed
    carregando o token, e assim cai na página correta, caso contrário, 404
    """
    if not verify_confirm_page_token(t):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return templates.TemplateResponse(name="email_confirmed.html", request=request, context={})


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    user: AuthenticatedUser = Depends(get_current_user),
    admin_db: AsyncClient = Depends(get_admin_db),
):
    # 1. Revoga o refresh token no Supabase
    try:
        await admin_db.auth.admin.sign_out(user.id)
    except Exception:
        pass  # nao bloqueia o logout local se a chamada ao Auth falhar

    # 2. Marca "tokens_valid_after" agora. Invalida IMEDIATAMENTE qualquer
    # access token já emitido para este usuário, mesmo os que ainda não
    # expiraram (ver security.py, resolve_authenticated_user).
    await admin_db.table("profiles").update(
        {"tokens_valid_after": datetime.now(timezone.utc).isoformat()}
    ).eq("id", user.id).execute()
