"""
app/utils/errors.py -- Tratamento global de erros (404/401/403/422/500).

DECISAO DE ARQUITETURA MAIS IMPORTANTE DESTE ARQUIVO -- leia antes de mudar:

    Esta API tem DOIS tipos de consumidor bem diferentes:
      1. Paginas renderizadas para navegador: "/", "/app" (SPA React) e,
         se um dia for religado, "/perfil".
      2. Uma API JSON pura (rotas /auth, /profile, /sheets e as de
         marketplace sem prefixo: /products, /cart, /checkout, /orders,
         /order/{id}, /seller/*), consumida pelo APP FLET (mobile) e por
         eventual fetch() do proprio frontend.

    Se todo erro 404/401/403/500 virasse HTML (como um "redirecionamento
    para pagina de erro" ingenuo faria), TODA CHAMADA DE API DO APP FLET
    QUE FALHASSE RECEBERIA HTML EM VEZ DE JSON -- o cliente mobile espera
    `{"detail": "..."}" e quebraria ao tentar fazer `response.json()` em
    uma pagina HTML. Isso derrubaria login, checkout, tudo.

    A solucao correta (e o que Rails/Django REST/Laravel fazem) e
    negociacao de conteudo:
      - Rotas que sao claramente "superficie de navegador" (`/`, `/app*`,
        `/perfil*`) sempre recebem a pagina HTML.
      - Para qualquer outra rota (a API), so respondemos HTML se o
        cliente explicitamente pedir isso via header `Accept: text/html`
        -- ou seja, alguem digitando a URL de um endpoint de API direto
        no navegador. Um cliente HTTP programatico (Flet, httpx, curl sem
        `-H "Accept: text/html"`) nunca envia isso, entao continua
        recebendo `{"detail": ...}` exatamente como antes desta mudanca.

    Isso satisfaz o pedido original (rota inexistente digitada no
    navegador -> pagina bonita) SEM quebrar o contrato JSON que o app
    mobile e o proprio frontend ja dependem.
"""

from __future__ import annotations

import logging

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import templates

logger = logging.getLogger("atq_api.errors")

# Prefixos que sao sempre HTML, independente do header Accept -- sao
# paginas feitas para navegador, nunca chamadas por um cliente de API.
_HTML_ROUTE_PREFIXES = ("/app", "/perfil")


def _wants_html(request: Request) -> bool:
    path = request.url.path
    if path == "/" or path.startswith(_HTML_ROUTE_PREFIXES):
        return True
    # Fallback por negociacao de conteudo: cobre alguem digitando a URL
    # de um endpoint de API direto no navegador (ex.: /seller/products).
    # Clientes programaticos (Flet, httpx) nao mandam "text/html" no
    # Accept a menos que configurados explicitamente para isso.
    return "text/html" in request.headers.get("accept", "")


_ERROR_COPY: dict[int, tuple[str, str]] = {
    status.HTTP_400_BAD_REQUEST: (
        "Requisição inválida",
        "Não conseguimos entender essa requisição.",
    ),
    status.HTTP_401_UNAUTHORIZED: (
        "Não autorizado",
        "Você precisa entrar na sua conta para acessar isso.",
    ),
    status.HTTP_403_FORBIDDEN: (
        "Acesso negado",
        "Você não tem permissão para acessar este recurso.",
    ),
    status.HTTP_404_NOT_FOUND: (
        "Página não encontrada",
        "O endereço que você tentou acessar não existe.",
    ),
    status.HTTP_422_UNPROCESSABLE_ENTITY: (
        "Dados inválidos",
        "Alguns campos enviados não são válidos.",
    ),
    status.HTTP_429_TOO_MANY_REQUESTS: (
        "Muitas tentativas",
        "Você fez muitas requisições em pouco tempo. Tente novamente em instantes.",
    ),
    status.HTTP_500_INTERNAL_SERVER_ERROR: (
        "Erro interno",
        "Algo deu errado do nosso lado. Já estamos cientes.",
    ),
}
_DEFAULT_COPY = ("Ocorreu um erro", "Algo não saiu como esperado.")


def _render_html_error(request: Request, status_code: int, detail: str | None = None) -> HTMLResponse:
    title, message = _ERROR_COPY.get(status_code, _DEFAULT_COPY)
    # `detail` aqui so vem de HTTPException levantada explicitamente pelo
    # nosso proprio codigo (ex.: "Voce nao tem permissao...") -- nunca da
    # excecao crua de um 500, que tem seu proprio handler abaixo e jamais
    # repassa `str(exc)` para o cliente.
    if detail and status_code != status.HTTP_500_INTERNAL_SERVER_ERROR:
        message = detail
    return templates.TemplateResponse(
        request=request,
        name="error.html",
        status_code=status_code,
        context={"status_code": status_code, "title": title, "message": message},
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """
    Substitui o handler padrao do FastAPI/Starlette para TODA
    HTTPException -- inclui o 404 automatico de rota inexistente e os
    401/403 levantados em app/utils/deps.py (get_current_user,
    require_role) e nas rotas.
    """
    if _wants_html(request):
        detail = exc.detail if isinstance(exc.detail, str) else None
        return _render_html_error(request, exc.status_code, detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=getattr(exc, "headers", None),
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Erros de validacao (422) sao inerentemente estruturados (lista de
    # campos + motivo) -- mantemos sempre JSON. Nenhuma rota HTML deste
    # projeto recebe corpo validado por Pydantic hoje; se isso mudar,
    # revisite esta funcao.
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()},
    )


async def unhandled_exception_handler(request: Request, exc: Exception):
    """
    Rede de seguranca para QUALQUER excecao nao tratada (bug, falha de
    rede com o Supabase nao encapsulada, etc.). Garante duas coisas:
      1. O cliente NUNCA ve `str(exc)`, stack trace, nome de tabela,
         query, path de arquivo -- nada que ajude a mapear a infra.
      2. O time ve o stack trace completo no log do servidor (Render).
    """
    logger.exception("Erro nao tratado em %s %s", request.method, request.url.path)
    if _wants_html(request):
        return _render_html_error(request, status.HTTP_500_INTERNAL_SERVER_ERROR)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Erro interno do servidor."},
    )
