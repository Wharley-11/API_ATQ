"""
app/routes/seo.py -- robots.txt e sitemap.xml.

POR QUE ESSES DOIS FICAM PUBLICOS (sem autenticacao), de proposito:

    robots.txt e sitemap.xml so cumprem a funcao para a qual existem
    (orientar o Googlebot e outros crawlers) se forem acessiveis SEM
    login -- nenhum crawler de busca envia credenciais. Colocar esses
    arquivos atras de 401/403, como a diretriz de "SaaS fechado" pediria
    ao pe da letra, apagaria a indexacao no Google por completo -- o
    oposto do que foi pedido na tarefa anterior (aparecer na busca).

    A protecao real aqui e de CONTEUDO, nao de ACESSO:
      - robots.txt bloqueia (Disallow) todo prefixo de API/dado privado,
        nunca expondo a lista de rotas administrativas para quem le o
        arquivo (crawler ou pessoa curiosa).
      - sitemap.xml lista SOMENTE paginas publicas de marketing (hoje,
        so "/") -- nunca um endpoint de API, nunca a area /app (que alem
        disso ja tem <meta name="robots" content="noindex,nofollow"> no
        proprio HTML, gerado pelo build do frontend -- ver
        frontend/dist/index.html).

    Se um dia esta API deixar de ter QUALQUER pagina publica (virar
    100% painel autenticado), a resposta correta nao e proteger
    robots.txt -- e servir `Disallow: /` para todo o site (equivalente
    ao que o build padrao do Figma ja gerava antes desta mudanca) e
    parar de expor sitemap.xml.
"""

from __future__ import annotations

from fastapi import APIRouter, Response

from app.config import settings

router = APIRouter(tags=["seo"], include_in_schema=False)

# Prefixos de API/dados privados -- nunca devem ser rastreados. robots.txt
# casa por PREFIXO da URL, entao uma linha so ja cobre variantes: "/order"
# bloqueia tanto "/orders" (lista) quanto "/order/{id}" (detalhe/status).
_DISALLOWED_PREFIXES = (
    "/auth",
    "/profile",
    "/sheets",
    "/product",  # cobre /products e /product/{id}
    "/cart",
    "/checkout",
    "/order",  # cobre /orders e /order/{id}
    "/seller",
    "/app",  # preview do React -- ja tem noindex,nofollow no proprio HTML
)


def _build_robots_txt() -> str:
    lines = ["User-agent: *", "Allow: /"]
    lines += [f"Disallow: {prefix}" for prefix in _DISALLOWED_PREFIXES]
    lines += ["", f"Sitemap: {settings.public_base_url}/sitemap.xml"]
    return "\n".join(lines) + "\n"


def _build_sitemap_xml() -> str:
    # Unica pagina publica de marketing hoje e "/". Adicione novas <url>
    # aqui SOMENTE para paginas que devem aparecer no Google -- nunca
    # para rotas de API ou para /app.
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        "  <url>\n"
        f"    <loc>{settings.public_base_url}/</loc>\n"
        "    <changefreq>weekly</changefreq>\n"
        "    <priority>1.0</priority>\n"
        "  </url>\n"
        "</urlset>\n"
    )


@router.get("/robots.txt")
async def robots_txt() -> Response:
    return Response(
        content=_build_robots_txt(),
        media_type="text/plain",
        # Cache-Control em vez de rate limit: crawlers batem com
        # frequencia nesses dois arquivos por design, e limitar a taxa
        # deles prejudica o proprio rastreamento/indexacao.
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/sitemap.xml")
async def sitemap_xml() -> Response:
    return Response(
        content=_build_sitemap_xml(),
        media_type="application/xml",
        headers={"Cache-Control": "public, max-age=3600"},
    )
