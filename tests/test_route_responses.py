import re
import unittest
from xml.etree import ElementTree
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient

from app.config import get_admin_db, get_cache, get_db
from app.main import FRONTEND_DIST, app
from app.utils.cache import MemoryCache


_PRODUCT_ID = "cc896f27-235d-40f4-b96c-a36f86e7a1d8"


class TestRouteResponses(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_db] = lambda: object()
        app.dependency_overrides[get_admin_db] = lambda: object()
        app.dependency_overrides[get_cache] = lambda: MemoryCache()
        self.client = TestClient(app, follow_redirects=False)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()

    def assert_response(self, response, expected_status, method, path):
        self.assertEqual(
            response.status_code,
            expected_status,
            f"{method} {path}: received {response.status_code}, body={response.text}",
        )

    def test_public_application_routes(self):
        response = self.client.get("/api/health")
        self.assert_response(response, 200, "GET", "/api/health")
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["service"], "API // ATQ")

        response = self.client.get("/")
        self.assert_response(response, 200, "GET", "/")
        self.assertIn("text/html", response.headers["content-type"])

        response = self.client.get("/app")
        expected_status = 200 if (FRONTEND_DIST / "index.html").is_file() else 503
        self.assert_response(response, expected_status, "GET", "/app")
        self.assertIn(
            '<div id="root"></div>' if expected_status == 200 else "Preview indisponivel",
            response.text,
        )

        response = self.client.get("/app/dashboard")
        self.assert_response(response, expected_status, "GET", "/app/dashboard")
        self.assertIn(
            '<div id="root"></div>' if expected_status == 200 else "Preview indisponivel",
            response.text,
        )

    def test_preview_assets_are_served_under_app_prefix(self):
        if not (FRONTEND_DIST / "assets").is_dir():
            self.skipTest("frontend build is not present")

        response = self.client.get("/app")
        self.assert_response(response, 200, "GET", "/app")
        asset_urls = re.findall(r'(?:src|href)="(/app/assets/[^"]+)"', response.text)
        self.assertTrue(asset_urls, "the preview HTML should reference built assets")

        for asset_url in asset_urls:
            with self.subTest(asset_url=asset_url):
                asset_response = self.client.get(asset_url)
                self.assert_response(asset_response, 200, "GET", asset_url)

    def test_seo_routes_return_public_crawler_files(self):
        response = self.client.get("/robots.txt")
        self.assert_response(response, 200, "GET", "/robots.txt")
        self.assertIn("text/plain", response.headers["content-type"])
        self.assertIn("Disallow: /auth", response.text)
        for path in (
            "/api/",
            "/api-sheets",
            "/docs",
            "/redoc",
            "/product",
            "/products",
            "/order",
            "/orders",
            "/app",
        ):
            with self.subTest(disallowed_path=path):
                self.assertIn(f"Disallow: {path}", response.text)
        self.assertIn("Sitemap: https://api-atq.onrender.com/sitemap.xml", response.text)

        response = self.client.get("/sitemap.xml")
        self.assert_response(response, 200, "GET", "/sitemap.xml")
        self.assertIn("application/xml", response.headers["content-type"])
        self.assertIn("<urlset", response.text)
        self.assertIn("<loc>https://api-atq.onrender.com/</loc>", response.text)
        sitemap = ElementTree.fromstring(response.content)
        namespace = {"sitemap": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        self.assertEqual(
            sitemap.findtext("sitemap:url/sitemap:loc", namespaces=namespace),
            "https://api-atq.onrender.com/",
        )

    def test_homepage_has_indexable_metadata(self):
        response = self.client.get("/")
        self.assert_response(response, 200, "GET", "/")
        self.assertIn('<meta name="robots" content="index, follow">', response.text)
        self.assertIn(
            '<link rel="canonical" href="https://api-atq.onrender.com/">',
            response.text,
        )
        self.assertIn('<meta property="og:type" content="website">', response.text)
        self.assertIn('<meta name="description"', response.text)

    def test_auth_routes_validate_requests_and_protect_session_endpoints(self):
        invalid_requests = (
            ("POST", "/auth/register", {}),
            ("POST", "/auth/login", {}),
            ("POST", "/auth/refresh", {}),
        )
        for method, path, body in invalid_requests:
            with self.subTest(path=path):
                response = self.client.request(method, path, json=body)
                self.assert_response(response, 422, method, path)
                self.assertIsInstance(response.json()["detail"], list)

        response = self.client.get("/auth/confirmed")
        self.assert_response(response, 404, "GET", "/auth/confirmed")
        self.assertEqual(response.json()["detail"], "Not Found")

        response = self.client.post("/auth/logout")
        self.assert_response(response, 401, "POST", "/auth/logout")
        self.assertEqual(response.json()["detail"], "Autenticação necessária.")

    def test_sheets_routes_return_expected_responses(self):
        response = self.client.post("/api-sheets/presets")
        self.assert_response(response, 201, "POST", "/api-sheets/presets")
        self.assertIsInstance(response.json(), list)

        response = self.client.get("/api-sheets/pdf-types")
        self.assert_response(response, 200, "GET", "/api-sheets/pdf-types")
        self.assertEqual(
            response.json(),
            [
                {"id": 1, "label": "Extrato bancário Infinite Pay"},
                {"id": 2, "label": "Relatório de Vendas Infinite Pay"},
            ],
        )

        response = self.client.get("/api-sheets/api/transactions")
        self.assert_response(response, 200, "GET", "/api-sheets/api/transactions")
        self.assertEqual(
            response.json(),
            {"transactions": [], "total": 0, "limit": 50, "offset": 0},
        )

        response = self.client.get("/api-sheets/api/transactions?limit=0")
        self.assert_response(response, 422, "GET", "/api-sheets/api/transactions?limit=0")
        self.assertIsInstance(response.json()["detail"], list)

    def test_sheets_processing_routes_require_admin(self):
        response = self.client.post(
            "/api-sheets/process-preset?preset_name=missing&pdf_type=1",
            files={"file": ("sample.pdf", b"pdf", "application/pdf")},
        )
        self.assert_response(response, 401, "POST", "/api-sheets/process-preset")
        self.assertEqual(response.json()["detail"], "Autenticação necessária.")

        response = self.client.post(
            "/api-sheets/process-advanced?sheet_id=sheet&worksheet_name=Sheet1&pdf_type=1",
            data={"column_configs": '[{"column":"A","category":"income","field":"amount"}]'},
            files={"file": ("sample.pdf", b"pdf", "application/pdf")},
        )
        self.assert_response(response, 401, "POST", "/api-sheets/process-advanced")
        self.assertEqual(response.json()["detail"], "Autenticação necessária.")

    def test_profile_routes_require_authentication(self):
        response = self.client.get("/profile/me")
        self.assert_response(response, 401, "GET", "/profile/me")
        self.assertEqual(response.json()["detail"], "Autenticação necessária.")

        response = self.client.patch("/profile/me", json={"name": "Novo nome"})
        self.assert_response(response, 401, "PATCH", "/profile/me")
        self.assertEqual(response.json()["detail"], "Autenticação necessária.")

    def test_public_marketplace_product_routes_return_contract_shapes(self):
        product = {
            "id": UUID(_PRODUCT_ID),
            "seller_id": UUID("cfa8bdb8-356d-4632-9b26-2e88c36a7265"),
            "name": "Produto de teste",
            "price": "19.90",
            "stock": 4,
            "active": True,
        }
        with (
            patch(
                "app.routes.marketplace.marketplace.list_products",
                return_value={"items": [product], "next_cursor": None},
            ),
            patch(
                "app.routes.marketplace.marketplace.get_product",
                return_value=product,
            ),
        ):
            response = self.client.get("/products")
            self.assert_response(response, 200, "GET", "/products")
            self.assertEqual(response.json()["items"][0]["id"], _PRODUCT_ID)
            self.assertIsNone(response.json()["next_cursor"])

            response = self.client.get(f"/product/{_PRODUCT_ID}")
            self.assert_response(response, 200, "GET", f"/product/{_PRODUCT_ID}")
            self.assertEqual(response.json()["name"], "Produto de teste")

        response = self.client.get("/product/not-a-uuid")
        self.assert_response(response, 422, "GET", "/product/not-a-uuid")
        self.assertIsInstance(response.json()["detail"], list)

    def test_marketplace_webhook_reports_missing_and_invalid_signatures(self):
        response = self.client.post("/checkout/webhook")
        self.assert_response(response, 400, "POST", "/checkout/webhook")
        self.assertEqual(
            response.json()["detail"],
            "Identificador do pagamento ausente.",
        )

        response = self.client.post("/checkout/webhook?data.id=payment-123")
        self.assert_response(response, 401, "POST", "/checkout/webhook")
        self.assertEqual(response.json()["detail"], "Assinatura invalida.")

    def test_all_authenticated_marketplace_routes_reject_anonymous_requests(self):
        requests = (
            ("GET", "/cart", None, None),
            ("POST", "/cart/items", {"product_id": _PRODUCT_ID, "quantity": 2}, None),
            ("GET", f"/cart/items/{_PRODUCT_ID}", None, None),
            ("PATCH", f"/cart/items/{_PRODUCT_ID}", {"quantity": 3}, None),
            ("DELETE", f"/cart/items/{_PRODUCT_ID}", None, None),
            ("POST", "/cart/shipping", {"destination_cep": "01001-000"}, None),
            ("GET", "/cart/cupom/teste", None, None),
            (
                "POST",
                "/checkout",
                {
                    "destination_cep": "01001-000",
                    "shipping_service": "PAC",
                    "payment": {"method": "pix"},
                    "payer": {"email": "buyer@example.com"},
                },
                {"Idempotency-Key": "route-test"},
            ),
            ("GET", "/orders", None, None),
            ("GET", f"/order/{_PRODUCT_ID}", None, None),
            ("GET", f"/order/{_PRODUCT_ID}/status", None, None),
            ("GET", f"/order/{_PRODUCT_ID}/payment", None, None),
            (
                "PATCH",
                f"/order/{_PRODUCT_ID}/status",
                {"status": "processing"},
                None,
            ),
            (
                "POST",
                f"/orders/{_PRODUCT_ID}/return",
                {"reason": "Solicito devolucao deste produto.", "kind": "devolucao"},
                None,
            ),
            ("GET", "/seller/products", None, None),
            (
                "POST",
                "/seller/products",
                {
                    "name": "Produto",
                    "price": "10.00",
                    "stock": 1,
                    "weight_kg": "0.100",
                    "height_cm": "10.0",
                    "width_cm": "10.0",
                    "length_cm": "10.0",
                },
                None,
            ),
            (
                "PATCH",
                f"/seller/product/{_PRODUCT_ID}",
                {"name": "Produto atualizado"},
                None,
            ),
            ("DELETE", f"/seller/products/{_PRODUCT_ID}", None, None),
            ("GET", "/seller/orders", None, None),
        )

        for method, path, body, headers in requests:
            with self.subTest(method=method, path=path):
                response = self.client.request(
                    method,
                    path,
                    json=body,
                    headers=headers,
                )
                self.assert_response(response, 401, method, path)
                self.assertEqual(
                    response.json()["detail"],
                    "Autenticação necessária.",
                )


if __name__ == "__main__":
    unittest.main()
