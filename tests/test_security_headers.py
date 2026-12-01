import unittest
from urllib.parse import urlsplit

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


class TestSecurityHeaders(unittest.TestCase):
    def test_supabase_origin_is_allowed_for_post_media_only(self):
        response = TestClient(app).get("/openapi.json")
        supabase_url = urlsplit(settings.database_url)
        supabase_origin = f"{supabase_url.scheme}://{supabase_url.netloc}"
        csp = response.headers["Content-Security-Policy"]

        self.assertIn("X-Content-Type-Options", response.headers)
        self.assertIn("nosniff", response.headers["X-Content-Type-Options"])
        for directive in ("img-src", "media-src", "connect-src"):
            with self.subTest(directive=directive):
                directive_value = next(
                    part for part in csp.split(";") if part.strip().startswith(directive)
                )
                self.assertIn(supabase_origin, directive_value)
        connect_src = next(
            part for part in csp.split(";") if part.strip().startswith("connect-src")
        ).strip()
        self.assertEqual(connect_src, f"connect-src 'self' {supabase_origin}")


if __name__ == "__main__":
    unittest.main()
