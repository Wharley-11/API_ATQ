import unittest
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from app.config import get_db
from app.main import app


class TestAuthConfirm(unittest.TestCase):
    def setUp(self):
        self.mock_db = MagicMock()
        self.mock_db.auth = AsyncMock()
        app.dependency_overrides[get_db] = lambda: self.mock_db
        self.client = TestClient(app, follow_redirects=False)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_missing_token_hash(self):
        resp = self.client.get("/auth/confirm")
        self.assertIn(resp.status_code, [400, 422])

    def test_invalid_type(self):
        resp = self.client.get("/auth/confirm?token_hash=abc&type=invalid")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("invalido", resp.text.lower())

    def test_password_recovery_hash_is_not_accepted_in_query_string(self):
        resp = self.client.get("/auth/confirm?token_hash=private-hash&type=recovery")

        self.assertEqual(resp.status_code, 400)
        self.assertNotIn("private-hash", resp.text)
        self.mock_db.auth.verify_otp.assert_not_called()

    def test_verify_otp_error(self):
        self.mock_db.auth.verify_otp.side_effect = Exception("Token expired")
        resp = self.client.get("/auth/confirm?token_hash=abc&type=email")
        self.assertEqual(resp.status_code, 400)

    def test_successful_confirm_redirect_and_cookies(self):
        mock_user = MagicMock(id="user-123", email="user@test.com")
        mock_session = MagicMock(
            access_token="access.token.123",
            refresh_token="refresh.token.456",
            expires_in=3600,
        )
        mock_auth_resp = MagicMock(user=mock_user, session=mock_session)
        self.mock_db.auth.verify_otp.return_value = mock_auth_resp

        resp = self.client.get("/auth/confirm?token_hash=valid_hash&type=email&next=/login")
        self.assertEqual(resp.status_code, 303)
        self.assertEqual(resp.headers.get("location"), "/login")


        cookies = resp.cookies
        self.assertIn("sb-access-token", cookies)
        self.assertIn("sb-refresh-token", cookies)
        self.assertIn("access_token", cookies)
        self.assertIn("refresh_token", cookies)
        self.assertEqual(cookies["sb-access-token"], "access.token.123")
        self.assertEqual(cookies["sb-refresh-token"], "refresh.token.456")

    def test_open_redirect_prevention(self):
        mock_user = MagicMock(id="user-123", email="user@test.com")
        mock_session = MagicMock(
            access_token="access.token.123",
            refresh_token="refresh.token.456",
            expires_in=3600,
        )
        mock_auth_resp = MagicMock(user=mock_user, session=mock_session)
        self.mock_db.auth.verify_otp.return_value = mock_auth_resp


        resp = self.client.get(
            "/auth/confirm?token_hash=valid_hash&type=email&next=https://evil.com/steal"
        )
        self.assertEqual(resp.status_code, 303)
        self.assertEqual(resp.headers.get("location"), "/login")


        resp2 = self.client.get(
            "/auth/confirm?token_hash=valid_hash&type=email&next=//evil.com"
        )
        self.assertEqual(resp2.status_code, 303)
        self.assertEqual(resp2.headers.get("location"), "/login")

    def test_json_accept_header(self):
        mock_user = MagicMock(id="user-123", email="user@test.com")
        mock_session = MagicMock(
            access_token="access.token.123",
            refresh_token="refresh.token.456",
            expires_in=3600,
        )
        mock_auth_resp = MagicMock(user=mock_user, session=mock_session)
        self.mock_db.auth.verify_otp.return_value = mock_auth_resp

        mock_table = MagicMock()
        self.mock_db.table.return_value = mock_table
        mock_select = MagicMock()
        mock_table.select.return_value = mock_select
        mock_eq = MagicMock()
        mock_select.eq.return_value = mock_eq
        mock_single = MagicMock()
        mock_eq.maybe_single.return_value = mock_single
        mock_single.execute = AsyncMock(return_value=MagicMock(data={"name": "Usuario Teste"}))

        resp = self.client.get(
            "/auth/confirm?token_hash=valid_hash&type=email",
            headers={"Accept": "application/json"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["access_token"], "access.token.123")
        self.assertEqual(data["user_id"], "user-123")
        self.assertEqual(data["display_name"], "Usuario Teste")
        self.assertIn("sb-access-token", resp.cookies)


if __name__ == "__main__":
    unittest.main()
