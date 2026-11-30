from __future__ import annotations

from xml.sax.saxutils import escape

from fastapi import APIRouter, Response

from app.config import settings

router = APIRouter(tags=["seo"], include_in_schema=False)


_DISALLOWED_PREFIXES = (
    "/auth",
    "/profile",
    "/api/",
    "/api-sheets",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/product",
    "/products",
    "/cart",
    "/checkout",
    "/order",
    "/orders",
    "/seller",
    "/app",
)


def _build_robots_txt() -> str:
    public_base_url = settings.public_base_url.rstrip("/")
    lines = ["User-agent: *", "Allow: /"]
    lines += [f"Disallow: {prefix}" for prefix in _DISALLOWED_PREFIXES]
    lines += ["", f"Sitemap: {public_base_url}/sitemap.xml"]
    return "\n".join(lines) + "\n"


def _build_sitemap_xml() -> str:
    public_base_url = escape(settings.public_base_url.rstrip("/"))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        "  <url>\n"
        f"    <loc>{public_base_url}/</loc>\n"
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
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/sitemap.xml")
async def sitemap_xml() -> Response:
    return Response(
        content=_build_sitemap_xml(),
        media_type="application/xml",
        headers={"Cache-Control": "public, max-age=3600"},
    )
