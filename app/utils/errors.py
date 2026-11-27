"""
app/utils/errors.py -- Tratamento global de erros (404/401/403/422/500).

    Como a API cumpre tanto com algumas páginas do navegar e requisições JSON
    (pelo futuro app flet), se todo erro virasse html, toda chamda de api
    iria falhar, então a solução encontrada foi:

    rotas de superfície recebem html;
    rotas diferentes,  só é devolvido html caso o cliente explicitamente tenta 
    pedir via header, ou seja, digitando o endpoint no navegador
    Logo, um client http programático (como o flet ou httpx) continua recebendo
    o necessário {"detail": .......}

    Dessa forma não quebra com as requisições do app
"""

from __future__ import annotations

import logging

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import templates

logger = logging.getLogger("atq_api.errors")
_unprocessed_status_value = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", status.HTTP_422_UNPROCESSABLE_ENTITY)
UNPROCESSABLE_STATUS: int = int(_unprocessed_status_value) if _unprocessed_status_value is not None else status.HTTP_422_UNPROCESSABLE_ENTITY

# prefixos que são html, são páginas p/ o navegador, nunca chamada de api
_HTML_ROUTE_PREFIXES = ("/app", "/perfil")


def _wants_html(request: Request) -> bool:
    path = request.url.path
    if path == "/" or path.startswith(_HTML_ROUTE_PREFIXES):
        return True
    #Fallback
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
    UNPROCESSABLE_STATUS: (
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

    """
    Detalhe importante: detail só vem de httpexception trazido pelo próprio código,
    nunca da exceção crua de um 500. JAMAIS repassar str(exc) p/ client
    """
    if detail and status_code != status.HTTP_500_INTERNAL_SERVER_ERROR:
        message = detail
    return templates.TemplateResponse(
        request=request,
        name="error.html",
        status_code=status_code,
        context={"status_code": status_code, "title": title, "message": message},
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    # Substitui o handler padrão do FastAPI para toda HTTPException
    status_code: int = int(exc.status_code) if exc.status_code is not None else status.HTTP_500_INTERNAL_SERVER_ERROR
    if _wants_html(request):
        detail = exc.detail if isinstance(exc.detail, str) else None
        return _render_html_error(request, status_code, detail)
    return JSONResponse(
        status_code=status_code,
        content={"detail": exc.detail},
        headers=getattr(exc, "headers", None),
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Pydantic v2 pode incluir objetos nao serializaveis em `ctx` (por
    # exemplo ValueError). Retornamos somente os campos estruturados seguros.
    errors = [
        {
            "type": error.get("type"),
            "loc": error.get("loc"),
            "msg": error.get("msg"),
            "input": error.get("input"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=UNPROCESSABLE_STATUS,
        content={"detail": errors},
    )


async def unhandled_exception_handler(request: Request, exc: Exception):
    """
    Qualquer exceção não tratada (talvez ocorrida por um bug, falha de rede, etc)
    cai aqui, logo o cliente nunca vê "str(exc)", ou nome de tabela, query, 
    path de arquivo, ou qualquer coisa que torne possivel dele mapear a infraestrutura da api
    Só é visível no log do servidor render. Metodo de segurança
    """
    logger.exception("Erro não tratado em %s %s", request.method, request.url.path)
    if _wants_html(request):
        return _render_html_error(request, status.HTTP_500_INTERNAL_SERVER_ERROR)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Erro interno do servidor."},
    )
