from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from postgrest.exceptions import APIError
from supabase import AsyncClient

from app.config import get_admin_db, get_db, settings, templates
from app.schemas.auth import (
    AccountMessageResponse,
    AccountDeletionRequest,
    PasswordChangeRequest,
    EmailChangeRequest,
    PasswordRecoveryRequest,
    PasswordResetRequest,
    RefreshTokenSchema,
    TokenResponse,
    UserLoginSchema,
    UserRegisterSchema,
)
from app.services.account import (
    AccountServiceUnavailable,
    EmailChangeNotInitiated,
    InvalidCurrentPassword,
    InvalidRecoveryToken,
    PasswordUpdateRejected,
    request_password_recovery as send_password_recovery,
    change_email as change_account_email,
    change_password as change_account_password,
    delete_account as delete_user_account,
    reset_password as reset_account_password,
)
from app.utils.deps import get_current_user
from app.utils.security import AuthenticatedUser, limiter, make_confirm_page_token, verify_confirm_page_token

router = APIRouter(prefix="/auth", tags=["auth"])

_EMAIL_CHANGE_MESSAGE = (
    "Se a alteração puder ser iniciada, enviaremos instruções para "
    "confirmação. Verifique as caixas de entrada."
)

_INVALID_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail ou senha invalidos."
)
_VALID_OTP_TYPES: dict[str, Literal["email", "signup", "magiclink", "invite", "email_change"]] = {
    "email": "email",
    "signup": "signup",
    "magiclink": "magiclink",
    "invite": "invite",
    "email_change": "email_change",
}


def _is_safe_redirect(url: str) -> bool:

    if not url:
        return False

    parsed = urlparse(url)

    if not parsed.scheme and not parsed.netloc and parsed.path.startswith("/") and not parsed.path.startswith("//"):
        return True

    if parsed.scheme in ("http", "https") and parsed.netloc:
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin in settings.cors_allowed_origins:
            return True

    return False


def _set_auth_cookies(response: Response, session, is_secure: bool) -> None:
    cookie_kwargs = {
        "httponly": True,
        "secure": is_secure,
        "samesite": "lax",
        "path": "/",
    }

    response.set_cookie(
        key="sb-access-token",
        value=session.access_token,
        max_age=session.expires_in,
        **cookie_kwargs,
    )
    response.set_cookie(
        key="sb-refresh-token",
        value=session.refresh_token,
        max_age=60 * 60 * 24 * 30,
        **cookie_kwargs,
    )

    response.set_cookie(
        key="access_token",
        value=session.access_token,
        max_age=session.expires_in,
        **cookie_kwargs,
    )
    response.set_cookie(
        key="refresh_token",
        value=session.refresh_token,
        max_age=60 * 60 * 24 * 30,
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


@router.post(
    "/password/recovery",
    response_model=AccountMessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/minute")
async def request_password_recovery(
    request: Request,
    body: PasswordRecoveryRequest,
) -> AccountMessageResponse:
    await send_password_recovery(str(body.email))
    return AccountMessageResponse(
        message="Se o e-mail estiver cadastrado, enviaremos instruções para redefinir a senha."
    )


@router.post(
    "/password/reset",
    response_model=AccountMessageResponse,
)
@limiter.limit("5/minute")
async def reset_password(
    request: Request,
    body: PasswordResetRequest,
) -> AccountMessageResponse:
    try:
        await reset_account_password(
            body.token_hash,
            body.new_password.get_secret_value(),
        )
    except InvalidRecoveryToken:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de recuperação inválido ou expirado.",
        ) from None
    except PasswordUpdateRejected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não foi possível redefinir a senha.",
        ) from None
    except AccountServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Não foi possível concluir a operação. Tente novamente.",
        ) from None

    return AccountMessageResponse(message="Senha redefinida. Entre novamente.")


@router.post(
    "/password/change",
    response_model=AccountMessageResponse,
)
@limiter.limit("5/minute")
async def change_password(
    request: Request,
    body: PasswordChangeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> AccountMessageResponse:
    if not user.email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não foi possível verificar a senha atual.",
        )

    try:
        await change_account_password(
            user.id,
            user.email,
            body.current_password.get_secret_value(),
            body.new_password.get_secret_value(),
        )
    except InvalidCurrentPassword:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não foi possível verificar a senha atual.",
        ) from None
    except PasswordUpdateRejected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não foi possível alterar a senha.",
        ) from None
    except AccountServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Não foi possível concluir a operação. Tente novamente.",
        ) from None

    return AccountMessageResponse(message="Senha alterada com sucesso.")


@router.post(
    "/email/change",
    response_model=AccountMessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/minute")
async def change_email(
    request: Request,
    body: EmailChangeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> AccountMessageResponse:
    if not user.email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não foi possível verificar a senha atual.",
        )
    if str(body.new_email).casefold() == user.email.casefold():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="O novo e-mail deve ser diferente do atual.",
        )

    try:
        await change_account_email(
            user.id,
            user.email,
            body.current_password.get_secret_value(),
            str(body.new_email),
        )
    except InvalidCurrentPassword:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não foi possível verificar a senha atual.",
        ) from None
    except EmailChangeNotInitiated:
        return AccountMessageResponse(message=_EMAIL_CHANGE_MESSAGE)
    except AccountServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Não foi possível concluir a operação. Tente novamente.",
        ) from None

    return AccountMessageResponse(message=_EMAIL_CHANGE_MESSAGE)


@router.post(
    "/account/delete",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute")
async def delete_account(
    request: Request,
    body: AccountDeletionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    if not user.email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não foi possível verificar a senha atual.",
        )

    try:
        await delete_user_account(
            user.id,
            user.email,
            body.current_password.get_secret_value(),
        )
    except InvalidCurrentPassword:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não foi possível verificar a senha atual.",
        ) from None
    except AccountServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Não foi possível concluir a operação. Tente novamente.",
        ) from None

    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
        "role": "customer",

    }

    try:
        await admin_db.table("profiles").update(profile_row).eq("id", new_user_id).execute()
    except APIError:

        await admin_db.auth.admin.delete_user(new_user_id)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Não foi possivel concluir o cadastro.")

    if not signup.session:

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
    type: str = Query("email", description="Tipo de confirmação OTP (email, signup, magiclink, invite, email_change)"),
    next: str = Query("/auth/confirmed", description="Caminho ou URL para redirecionamento após confirmação"),
    db: AsyncClient = Depends(get_db),
):
    if not token_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parâmetro token_hash e obrigatório.",
        )

    otp_type = _VALID_OTP_TYPES.get(type.lower())
    if otp_type is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tipo de confirmacao invalido: '{type}'.",
        )

    try:
        auth_response = await db.auth.verify_otp(
            {"token_hash": token_hash, "type": otp_type}
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Link de confirmação inválido ou expirado.",
        ) from None

    if not auth_response.user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não foi possivel verificar a conta com o token informado.",
        )

    target_url = next if _is_safe_redirect(next) else "/login"
    is_secure = settings.environment == "production" or request.url.scheme == "https"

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

    if not auth_response.session:
        sep = "&" if "?" in target_url else "?"
        target_url = f"{target_url}{sep}confirmed=true"

    if urlparse(target_url).path == "/auth/confirmed":
        sep = "&" if "?" in target_url else "?"
        target_url = f"{target_url}{sep}t={make_confirm_page_token()}"

    response = RedirectResponse(url=target_url, status_code=status.HTTP_303_SEE_OTHER)
    if auth_response.session:
        _set_auth_cookies(response, auth_response.session, is_secure)

    return response


@router.get("/confirmed", response_class=HTMLResponse, include_in_schema=False)
async def confirmed(request: Request, t: str | None = Query(None)):
    if not verify_confirm_page_token(t):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return templates.TemplateResponse(name="email_confirmed.html", request=request, context={})


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    user: AuthenticatedUser = Depends(get_current_user),
    admin_db: AsyncClient = Depends(get_admin_db),
):

    try:
        await admin_db.auth.admin.sign_out(user.id)
    except Exception:
        pass

    await admin_db.table("profiles").update(
        {"tokens_valid_after": datetime.now(timezone.utc).isoformat()}
    ).eq("id", user.id).execute()
