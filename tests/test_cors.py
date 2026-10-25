import unittest

from app.config import Settings


class TestCors(unittest.TestCase):
    def test_default_origins_are_allowed(self):
        configured_origin = "https://admin.example.com"
        settings = Settings(
            database_url="https://database.example.com",
            supabase_key="test-key",
            supabase_secret_key="test-secret",
            cors_allowed_origins=[configured_origin],
            _env_file=None,
        )

        self.assertIn(configured_origin, settings.cors_allowed_origins)
        self.assertIn(
            "https://atqautomacoes.onrender.com",
            settings.cors_allowed_origins,
        )
        self.assertIn("http://localhost:8443", settings.cors_allowed_origins)


if __name__ == "__main__":
    unittest.main()
