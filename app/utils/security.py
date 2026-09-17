"""
app/utils/security.py -- Nucleo de seguranca e performance de auth.

GARGALO DE PERFORMANCE CORRIGIDO AQUI:
    O codigo original chamava `supabase.auth.get_user(token)` em TODA
    requisicao autenticada. Esse metodo faz uma chamada de rede para o
    servidor de Auth do Supabase a cada request -- ou seja, toda rota
    protegida do app pagava a latencia extra de uma API externa, e o app
    ficava indisponivel para autenticacao se o Supabase Auth estivesse
    lento ou fora do ar.

    A alternativa (recomendada pela propria Supabase desde a introducao de
    chaves de assinatura assimetricas) e verificar a assinatura do JWT
    LOCALMENTE, sem nenhuma chamada de rede na maioria das requisicoes:
    - Chaves publicas (JWKS) sao buscadas uma vez e cacheadas em memoria
      (PyJWKClient ja faz esse cache, com expiracao de 5 minutos).
    - A verificacao em si (assinatura + expiracao + audience) e so
      matematica, na casa dos microssegundos.

ESTRATEGIA DE JWT ADOTADA (leia antes de mudar isso)
---------------------------------------------------------------------------
Voce apontou os 3 maiores problemas de JWT -- e essa e a resposta a cada um:

1) "Dificuldade de revogacao imediata"
   JWT e stateless por natureza: uma vez assinado, um token e valido ate
   expirar, mesmo que o usuario seja banido um segundo depois. Mitigamos
   com DUAS camadas:
     a) Access tokens de vida curta (configure isso no painel do Supabase,
        Authentication > Settings > JWT expiry -- recomendo 15-30 min em
        vez do padrao de 1h). O refresh token (vida longa) e revogado
        instantaneamente no logout via `supabase.auth.sign_out()`, o que
        impede a renovacao -- mas o access token ja emitido continua valido
        ate expirar.
     b) Para revogacao IMEDIATA de um usuario especifico (ex.: banimento,
        conta comprometida), usamos o padrao "tokens_valid_after": cada
        perfil tem uma coluna `tokens_valid_after` (timestamp). A cada
        request, depois de validar a assinatura do JWT, comparamos o claim
        `iat` (issued-at) do token com essa coluna -- se o token foi emitido
        ANTES do timestamp, ele e rejeitado mesmo com assinatura valida.
        Bastar um UPDATE nessa coluna para derrubar todas as sessoes do
        usuario instantaneamente. Ver `get_current_user` abaixo e o SQL em
        db/schema_additions.sql.

2) "Riscos de seguranca por falhas de implementacao"
   Erros comuns que este modulo evita explicitamente:
     - Nunca aceitar `alg: none` -- a lista de algoritmos permitidos e
       explicita (`ALLOWED_ALGORITHMS`), nunca inferida do header do token.
     - Sempre validar `aud` (audience) e `exp` (expiracao) -- o PyJWT faz
       isso por padrao quando `audience=` e passado, mas checamos de forma
       explicita mesmo assim.
     - Mensagens de erro genericas (nunca dizer "token expirado" vs.
       "assinatura invalida" vs. "usuario nao existe" para quem chama a
       API -- isso e informacao util para um atacante).

3) "Perigo do armazenamento incorreto no cliente"
   Isso e responsabilidade do client (o app Flet), mas o backend ajuda:
     - Nunca logamos o token (nem em `print`, nem em exception messages).
     - O token nunca deve aparecer em query string (evite endpoints tipo
       `?token=...`; use sempre o header Authorization).
     - CORS restrito (ver main.py) evita que um site malicioso consiga
       fazer requests autenticadas via cookie -- mas como este client usa
       Bearer token (nao cookie), CSRF classico ja nao se aplica aqui.
"""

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

# --------------------------------------------------------------------------
# Rate limiting (protecao contra brute force / credential stuffing / abuso)
# --------------------------------------------------------------------------
# Chave por IP. Em produção atrás de um proxy/load balancer, configure
# `X-Forwarded-For` corretamente no proxy para o IP real chegar aqui.
limiter = Limiter(key_func=get_remote_address)


# --------------------------------------------------------------------------
# Verificacao de JWT local (JWKS moderno, com fallback HS256 legado)
# --------------------------------------------------------------------------
ALLOWED_ALGORITHMS = ["RS256", "ES256", "HS256"]
JWT_AUDIENCE = "authenticated"

_jwks_url = f"{settings.database_url}/auth/v1/.well-known/jwks.json"
# cache_jwk_set=True: guarda o JWKS inteiro em memoria por `lifespan`
# segundos, evitando bater na rede a cada request (so refaz o fetch quando
# o cache expira). Ver docstring do modulo para o porque disso importar.
_jwks_client = jwt.PyJWKClient(_jwks_url, cache_jwk_set=True, lifespan=300)


def _decode_jwt(token: str) -> dict:
    """
    Decodifica e valida um access token emitido pelo Supabase Auth,
    inteiramente em memoria (sem chamada de rede na maioria dos casos).
    Lanca jwt.PyJWTError (ou subclasses) em qualquer falha de validacao.
    """
    if settings.supabase_jwt_secret:
        # Projeto legado com segredo simetrico estatico -- nunca precisa
        # de rede, e o caminho mais rapido possivel.
        return jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience=JWT_AUDIENCE,
        )

    # Projeto moderno com chaves assimetricas publicadas via JWKS.
    signing_key = _jwks_client.get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        signing_key.key,
        algorithms=ALLOWED_ALGORITHMS,
        audience=JWT_AUDIENCE,
    )


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Identidade validada de quem fez a requisicao."""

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
    """
    Valida o JWT localmente e carrega o `role` + `tokens_valid_after` do
    perfil em UMA unica query (a mesma query que a autorizacao por papel
    ja precisaria fazer -- nao e uma chamada extra).

    Essa segunda consulta ao Postgres (via PostgREST) e o unico I/O de rede
    que esse fluxo ainda faz -- e e rapida (leitura indexada por PK) e
    necessaria de qualquer forma para autorizacao por papel (seller/admin)
    em varias rotas. Se seu app nao precisar de checagem de revogacao
    imediata nem de papel, pode remover essa consulta e usar so o claim
    `sub` do token -- mas perderia a mitigacao do item (1) acima.
    """
    try:
        payload = _decode_jwt(token)
    except jwt.PyJWTError:
        raise _GENERIC_AUTH_ERROR

    user_id = payload.get("sub")
    issued_at_ts = payload.get("iat")
    if not user_id or issued_at_ts is None:
        raise _GENERIC_AUTH_ERROR
    issued_at = datetime.fromtimestamp(issued_at_ts, tz=timezone.utc)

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

    profile = result.data
    if not profile:
        raise _GENERIC_AUTH_ERROR

    valid_after = profile.get("tokens_valid_after")
    if valid_after:
        valid_after_dt = datetime.fromisoformat(valid_after.replace("Z", "+00:00"))
        if issued_at < valid_after_dt:
            # Token assinado corretamente, mas emitido antes do usuario ter
            # sido deslogado-globalmente/banido -- rejeita mesmo assim.
            raise _GENERIC_AUTH_ERROR

    return AuthenticatedUser(
        id=user_id,
        email=payload.get("email"),
        role=int(profile.get("role") or 1),
        issued_at=issued_at,
    )


# --------------------------------------------------------------------------
# Token de acesso a /auth/confirmed (pagina HTML pos-confirmacao)
# --------------------------------------------------------------------------
# Objetivo: impedir que qualquer um acesse /auth/confirmed digitando a URL
# direto no navegador -- a pagina so deve renderizar para quem acabou de
# vir do link de confirmacao do Supabase (GET /auth/confirm). Nao exigimos
# login (o Supabase pode ter auto-login desativado, ver auth.py), entao a
# protecao e um token HMAC de vida curta anexado na URL de redirecionamento,
# nao uma sessao.
#
# Por que HMAC simples em vez de JWT/itsdangerous: o token nao carrega
# nenhum dado sensivel (so um timestamp), so precisa provar "isso foi
# emitido pelo nosso /auth/confirm ha poucos minutos" -- um HMAC de uma
# linha resolve isso sem dependencia nova.
_CONFIRM_PAGE_KEY = hashlib.sha256(f"confirm-page:{settings.supabase_secret_key}".encode()).digest()
_CONFIRM_PAGE_TOKEN_MAX_AGE = 300  # 5 minutos -- tempo de sobra para o redirect do navegador


def make_confirm_page_token() -> str:
    """Gera o token de uso unico (na pratica, de vida curta) para /auth/confirmed."""
    issued_at = str(int(time.time()))
    signature = hmac.new(_CONFIRM_PAGE_KEY, issued_at.encode(), hashlib.sha256).hexdigest()
    return f"{issued_at}.{signature}"


def verify_confirm_page_token(token: str | None) -> bool:
    """Valida assinatura e expiracao do token de /auth/confirmed."""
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


# --------------------------------------------------------------------------
# Politica de senha (usada nos schemas de auth)
# --------------------------------------------------------------------------
_PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,72}$")


def is_strong_password(password: str) -> bool:
    """
    Minimo 8 caracteres, pelo menos 1 letra e 1 numero. O teto de 72 evita
    o comportamento estranho do bcrypt (usado pelo GoTrue) com senhas
    absurdamente longas -- nao e uma limitacao arbitraria nossa.
    """
    return bool(_PASSWORD_RE.match(password))


# --------------------------------------------------------------------------
# Validadores usados em varios schemas do marketplace
# --------------------------------------------------------------------------
CEP_RE = re.compile(r"^\d{5}-?\d{3}$")
COUPON_CODE_RE = re.compile(r"^[A-Z0-9_-]{3,32}$")


def normalize_cep(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if len(digits) != 8:
        raise ValueError("CEP invalido -- use o formato 00000-000.")
    return digits
