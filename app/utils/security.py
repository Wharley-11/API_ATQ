from __future__ import annotations

import hashlib
import hmac
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone

import jwt
from fastapi import HTTPException, status
from postgrest.exceptions import APIError
from slowapi import Limiter
from slowapi.util import get_remote_address
from supabase import AsyncClient

from app.config import settings


def _as_dict(value: object | None) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=settings.redis_url or "memory://",
    in_memory_fallback_enabled=bool(settings.redis_url),
)


ALLOWED_ALGORITHMS = ["RS256", "ES256", "HS256"]
JWT_AUDIENCE = "authenticated"

_jwks_url = f"{settings.database_url}/auth/v1/.well-known/jwks.json"


_jwks_client = jwt.PyJWKClient(_jwks_url, cache_jwk_set=True, lifespan=300)


def _decode_jwt(token: str) -> dict:
    if settings.supabase_jwt_secret:
        return jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience=JWT_AUDIENCE,
        )

    signing_key = _jwks_client.get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        signing_key.key,
        algorithms=ALLOWED_ALGORITHMS,
        audience=JWT_AUDIENCE,
    )


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:

    id: str
    email: str | None
    role: int
    issued_at: datetime


_GENERIC_AUTH_ERROR = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Token invalido ou expirado.",
    headers={"WWW-Authenticate": "Bearer"},
)


async def resolve_authenticated_user(token: str, db: AsyncClient) -> AuthenticatedUser:
    try:
        payload = _decode_jwt(token)
    except jwt.PyJWTError:
        raise _GENERIC_AUTH_ERROR

    user_id = payload.get("sub")
    issued_at_ts = payload.get("iat")
    if not isinstance(user_id, str) or issued_at_ts is None:
        raise _GENERIC_AUTH_ERROR

    if not isinstance(issued_at_ts, (int, float)):
        raise _GENERIC_AUTH_ERROR
    issued_at = datetime.fromtimestamp(float(issued_at_ts), tz=timezone.utc)

    try:
        result = (
            await db.table("profiles")
            .select("role, tokens_valid_after")
            .eq("id", user_id)
            .single()
            .execute()
        )
    except APIError:
        raise _GENERIC_AUTH_ERROR

    profile = _as_dict(getattr(result, "data", None))
    if not profile:
        raise _GENERIC_AUTH_ERROR

    valid_after = profile.get("tokens_valid_after")
    if isinstance(valid_after, str) and valid_after:
        valid_after_dt = datetime.fromisoformat(valid_after.replace("Z", "+00:00"))
        if issued_at < valid_after_dt:

            raise _GENERIC_AUTH_ERROR

    role_name = profile.get("role")
    if not isinstance(role_name, str):
        raise _GENERIC_AUTH_ERROR

    try:
        role = {"customer": 1, "seller": 2, "admin": 3}[role_name]
    except KeyError:
        raise _GENERIC_AUTH_ERROR

    email = payload.get("email")
    return AuthenticatedUser(
        id=user_id,
        email=email if isinstance(email, str) else None,
        role=role,
        issued_at=issued_at,
    )


"""
    Com a criação da página de email de confirmação, /auth/confirmed/,
    para impedir que qualquer uma acesse digitando a url, a "proteção" vêm
    por meio de um token HMAC de vida curta, anexado junto com a url de redirecionamento
    do email - isso porque o supabase pode não fazer login automático, testar depois
    com login automático, mas por vias das dúvidas, manter dessa forma.

    O HMAC simples serve apenas para esse controle, logo não carrega nenhum dado
    sensível do usuário, tornando ainda um método seguro e eficaz.
"""

_CONFIRM_PAGE_KEY = hashlib.sha256(f"confirm-page:{settings.supabase_secret_key}".encode()).digest()
_CONFIRM_PAGE_TOKEN_MAX_AGE = 300


def make_confirm_page_token() -> str:

    issued_at = str(int(time.time()))
    signature = hmac.new(_CONFIRM_PAGE_KEY, issued_at.encode(), hashlib.sha256).hexdigest()
    return f"{issued_at}.{signature}"


def verify_confirm_page_token(token: str | None) -> bool:

    if not token or "." not in token:
        return False
    issued_at, _, signature = token.partition(".")
    if not issued_at.isdigit():
        return False
    expected = hmac.new(_CONFIRM_PAGE_KEY, issued_at.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return False
    age_seconds = time.time() - int(issued_at)
    return 0 <= age_seconds <= _CONFIRM_PAGE_TOKEN_MAX_AGE


_PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,72}$")


def is_strong_password(password: str) -> bool:

    return bool(_PASSWORD_RE.match(password))


CEP_RE = re.compile(r"^\d{5}-?\d{3}$")
COUPON_CODE_RE = re.compile(r"^[A-Z0-9_-]{3,32}$")


def normalize_cep(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if len(digits) != 8:
        raise ValueError("CEP invalido, utilize o formato 00000-000.")
    return digits
