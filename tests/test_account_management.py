import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
from supabase_auth.errors import AuthApiError

from app.main import app
from app.utils.deps import get_current_user
from app.utils.security import AuthenticatedUser
from datetime import datetime, timezone


class TestPasswordRecovery(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, follow_redirects=False)
        self.supabase_client = MagicMock()
        self.supabase_client.auth = MagicMock()
        self.supabase_client.auth.reset_password_for_email = AsyncMock()
        self.supabase_client.auth.verify_otp = AsyncMock()
        self.supabase_client.auth.update_user = AsyncMock()
        self.supabase_client.auth.sign_in_with_password = AsyncMock()
        self.supabase_client.auth.close = AsyncMock()
        self.supabase_client.postgrest = MagicMock()
        self.supabase_client.postgrest.aclose = AsyncMock()
        self.supabase_client._storage = None
        self.create_client_mock = AsyncMock(return_value=self.supabase_client)
        self.client_factory = patch(
            "app.services.account.acreate_client",
            new=self.create_client_mock,
        )
        self.client_factory.start()
        self.redirect_setting = patch(
            "app.services.account.settings.auth_action_redirect_url",
            "https://app.example.com/account/recovery",
        )
        self.redirect_setting.start()

    def _make_admin_client(self):
        admin_client = MagicMock()
        admin_client.auth = MagicMock()
        admin_client.auth.close = AsyncMock()
        admin_client.auth.admin = MagicMock()
        admin_client.auth.admin.sign_out = AsyncMock()
        admin_client.auth.admin.delete_user = AsyncMock()
        admin_client.postgrest = MagicMock()
        admin_client.postgrest.aclose = AsyncMock()
        admin_client._storage = None
        admin_query = admin_client.table.return_value.update.return_value.eq.return_value
        admin_query.execute = AsyncMock(return_value=MagicMock(data=[]))
        post_check = (
            admin_client.table.return_value.select.return_value.eq.return_value
            .limit.return_value
        )
        post_check.execute = AsyncMock(return_value=MagicMock(data=[]))
        admin_client.storage.from_.return_value.list = AsyncMock(return_value=[])
        admin_client.storage.from_.return_value.remove = AsyncMock(return_value=[])
        cleanup_query = (
            admin_client.table.return_value.delete.return_value.like.return_value
        )
        cleanup_query.execute = AsyncMock(return_value=MagicMock(data=[]))
        migration_query = (
            admin_client.table.return_value.select.return_value.eq.return_value
            .maybe_single.return_value
        )
        migration_query.execute = AsyncMock(return_value=MagicMock(data={"singleton": True}))
        return admin_client

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.pop(get_current_user, None)
        self.client_factory.stop()
        self.redirect_setting.stop()

    def test_recovery_response_does_not_disclose_email(self):
        response = self.client.post(
            "/auth/password/recovery",
            json={"email": "person@example.com"},
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(
            response.json(),
            {
                "message": (
                    "Se o e-mail estiver cadastrado, enviaremos instruções "
                    "para redefinir a senha."
                )
            },
        )
        self.assertNotIn("person@example.com", response.text)
        self.supabase_client.auth.reset_password_for_email.assert_awaited_once_with(
            "person@example.com",
            {"redirect_to": "https://app.example.com/account/recovery"},
        )

    def test_supabase_error_keeps_the_same_generic_response(self):
        self.supabase_client.auth.reset_password_for_email.side_effect = RuntimeError(
            "person@example.com token_hash=private-value"
        )

        response = self.client.post(
            "/auth/password/recovery",
            json={"email": "person@example.com"},
        )

        self.assertEqual(response.status_code, 202)
        self.assertNotIn("person@example.com", response.text)
        self.assertNotIn("private-value", response.text)

    def test_invalid_email_does_not_echo_input(self):
        response = self.client.post(
            "/auth/password/recovery",
            json={"email": "not-an-email"},
        )

        self.assertEqual(response.status_code, 422)
        self.assertNotIn("not-an-email", response.text)

    def test_reset_uses_recovery_token_hash_and_revokes_sessions(self):
        recovery_access_token = "temporary-recovery-access-token"
        auth_response = MagicMock(
            user=MagicMock(id="user-123"),
            session=MagicMock(access_token=recovery_access_token),
        )
        self.supabase_client.auth.verify_otp = AsyncMock(return_value=auth_response)
        self.supabase_client.auth.update_user = AsyncMock()

        admin_client = self._make_admin_client()
        self.create_client_mock.side_effect = [self.supabase_client, admin_client]

        response = self.client.post(
            "/auth/password/reset",
            json={
                "token_hash": "recovery-token-hash",
                "new_password": "NewPassword123",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"message": "Senha redefinida. Entre novamente."})
        self.assertNotIn("recovery-token-hash", response.text)
        self.assertNotIn(recovery_access_token, response.text)
        self.supabase_client.auth.verify_otp.assert_awaited_once_with(
            {"token_hash": "recovery-token-hash", "type": "recovery"}
        )
        self.supabase_client.auth.update_user.assert_awaited_once_with(
            {"password": "NewPassword123"}
        )
        admin_client.auth.admin.sign_out.assert_awaited_once_with(
            recovery_access_token,
            scope="global",
        )

    def test_invalid_recovery_token_returns_generic_error(self):
        self.supabase_client.auth.verify_otp = AsyncMock(
            return_value=MagicMock(user=None, session=None)
        )

        response = self.client.post(
            "/auth/password/reset",
            json={
                "token_hash": "expired-recovery-token",
                "new_password": "NewPassword123",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "Token de recuperação inválido ou expirado.")
        self.assertNotIn("expired-recovery-token", response.text)
        self.supabase_client.auth.update_user.assert_not_awaited()

    def test_reset_validation_does_not_echo_password_or_token(self):
        response = self.client.post(
            "/auth/password/reset",
            json={
                "token_hash": "sensitive-recovery-token",
                "new_password": "weak",
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertNotIn("sensitive-recovery-token", response.text)
        self.assertNotIn("weak", response.text)

    def test_change_password_reauthenticates_and_uses_request_scoped_client(self):
        user = AuthenticatedUser(
            id="user-123",
            email="person@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_current_user] = lambda: user
        access_token = "temporary-login-token"
        self.supabase_client.auth.sign_in_with_password.return_value = MagicMock(
            user=MagicMock(id="user-123"),
            session=MagicMock(access_token=access_token),
        )
        admin_client = self._make_admin_client()
        self.create_client_mock.side_effect = [self.supabase_client, admin_client]

        response = self.client.post(
            "/auth/password/change",
            json={
                "current_password": "CurrentPass123",
                "new_password": "NewPassword123",
            },
            headers={"Authorization": "Bearer validated-user-token"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"message": "Senha alterada com sucesso."})
        self.assertNotIn("temporary-login-token", response.text)
        self.supabase_client.auth.sign_in_with_password.assert_awaited_once_with(
            {"email": "person@example.com", "password": "CurrentPass123"}
        )
        self.supabase_client.auth.update_user.assert_awaited_once_with(
            {"password": "NewPassword123"}
        )
        self.assertEqual(self.create_client_mock.await_count, 2)
        admin_client.auth.admin.sign_out.assert_awaited_once_with(
            access_token,
            scope="local",
        )

    def test_change_password_rejects_wrong_current_password_generically(self):
        user = AuthenticatedUser(
            id="user-123",
            email="person@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_current_user] = lambda: user
        self.supabase_client.auth.sign_in_with_password.return_value = MagicMock(
            user=MagicMock(id="another-user"),
            session=MagicMock(access_token="temporary-login-token"),
        )

        response = self.client.post(
            "/auth/password/change",
            json={
                "current_password": "WrongPassword123",
                "new_password": "NewPassword123",
            },
            headers={"Authorization": "Bearer validated-user-token"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json()["detail"],
            "Não foi possível verificar a senha atual.",
        )
        self.assertNotIn("WrongPassword123", response.text)
        self.supabase_client.auth.update_user.assert_not_awaited()

    def test_change_password_rejects_unchanged_password_without_echoing_input(self):
        user = AuthenticatedUser(
            id="user-123",
            email="person@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_current_user] = lambda: user

        response = self.client.post(
            "/auth/password/change",
            json={
                "current_password": "SamePassword123",
                "new_password": "SamePassword123",
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertNotIn("SamePassword123", response.text)

    def test_change_email_reauthenticates_and_uses_configured_redirect(self):
        user = AuthenticatedUser(
            id="user-123",
            email="person@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_current_user] = lambda: user
        access_token = "temporary-login-token"
        self.supabase_client.auth.sign_in_with_password.return_value = MagicMock(
            user=MagicMock(id="user-123"),
            session=MagicMock(access_token=access_token),
        )
        admin_client = self._make_admin_client()
        self.create_client_mock.side_effect = [self.supabase_client, admin_client]

        response = self.client.post(
            "/auth/email/change",
            json={
                "current_password": "CurrentPass123",
                "new_email": "new@example.com",
            },
            headers={"Authorization": "Bearer validated-user-token"},
        )

        self.assertEqual(response.status_code, 202)
        self.assertNotIn("new@example.com", response.text)
        self.supabase_client.auth.sign_in_with_password.assert_awaited_once_with(
            {"email": "person@example.com", "password": "CurrentPass123"}
        )
        self.supabase_client.auth.update_user.assert_awaited_once_with(
            {"email": "new@example.com"},
            {"email_redirect_to": "https://app.example.com/account/recovery"},
        )
        admin_client.auth.admin.sign_out.assert_awaited_once_with(
            access_token,
            scope="local",
        )

    def test_change_email_does_not_disclose_email_exists_error(self):
        user = AuthenticatedUser(
            id="user-123",
            email="person@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_current_user] = lambda: user
        access_token = "temporary-login-token"
        self.supabase_client.auth.sign_in_with_password.return_value = MagicMock(
            user=MagicMock(id="user-123"),
            session=MagicMock(access_token=access_token),
        )
        self.supabase_client.auth.update_user.side_effect = AuthApiError(
            "Email already registered",
            409,
            "email_exists",
        )
        admin_client = self._make_admin_client()
        self.create_client_mock.side_effect = [self.supabase_client, admin_client]

        response = self.client.post(
            "/auth/email/change",
            json={
                "current_password": "CurrentPass123",
                "new_email": "already-used@example.com",
            },
            headers={"Authorization": "Bearer validated-user-token"},
        )

        self.assertEqual(response.status_code, 202)
        self.assertNotIn("already-used@example.com", response.text)
        self.assertNotIn("registered", response.text.lower())
        admin_client.auth.admin.sign_out.assert_awaited_once_with(
            access_token,
            scope="local",
        )

    def test_change_email_rejects_current_email(self):
        user = AuthenticatedUser(
            id="user-123",
            email="person@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_current_user] = lambda: user

        response = self.client.post(
            "/auth/email/change",
            json={
                "current_password": "CurrentPass123",
                "new_email": "PERSON@example.com",
            },
            headers={"Authorization": "Bearer validated-user-token"},
        )

        self.assertEqual(response.status_code, 422)
        self.assertNotIn("PERSON@example.com", response.text)
        self.supabase_client.auth.update_user.assert_not_awaited()

    def test_account_delete_uses_validated_user_id_and_revokes_sessions(self):
        user = AuthenticatedUser(
            id="user-123",
            email="person@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_current_user] = lambda: user
        access_token = "temporary-delete-session-token"
        self.supabase_client.auth.sign_in_with_password.return_value = MagicMock(
            user=MagicMock(id="user-123"),
            session=MagicMock(access_token=access_token),
        )

        admin_client = self._make_admin_client()
        migration_client = self._make_admin_client()
        self.create_client_mock.side_effect = [
            migration_client,
            self.supabase_client,
            admin_client,
        ]

        response = self.client.post(
            "/auth/account/delete",
            json={
                "current_password": "CurrentPass123",
                "confirmation": "EXCLUIR_CONTA",
                "user_id": "victim-user-id",
            },
            headers={"Authorization": "Bearer validated-user-token"},
        )

        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.text, "")
        self.assertNotIn(access_token, response.text)
        admin_client.auth.admin.sign_out.assert_awaited_once_with(
            access_token,
            scope="global",
        )
        admin_client.auth.admin.delete_user.assert_awaited_once_with("user-123")

    def test_account_delete_fails_closed_without_sql_migration(self):
        user = AuthenticatedUser(
            id="user-123",
            email="person@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_current_user] = lambda: user
        self.supabase_client.auth.sign_in_with_password.return_value = MagicMock(
            user=MagicMock(id="user-123"),
            session=MagicMock(access_token="temporary-delete-session-token"),
        )

        migration_client = self._make_admin_client()
        migration_query = (
            migration_client.table.return_value.select.return_value.eq.return_value
            .maybe_single.return_value
        )
        migration_query.execute.return_value = MagicMock(data=None)
        self.create_client_mock.side_effect = [migration_client]

        response = self.client.post(
            "/auth/account/delete",
            json={
                "current_password": "CurrentPass123",
                "confirmation": "EXCLUIR_CONTA",
            },
            headers={"Authorization": "Bearer validated-user-token"},
        )

        self.assertEqual(response.status_code, 503)
        migration_client.auth.admin.sign_out.assert_not_awaited()
        migration_client.auth.admin.delete_user.assert_not_awaited()

    def test_account_delete_rejects_invalid_password_without_admin_actions(self):
        user = AuthenticatedUser(
            id="user-123",
            email="person@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_current_user] = lambda: user
        self.supabase_client.auth.sign_in_with_password.return_value = MagicMock(
            user=MagicMock(id="another-user"),
            session=MagicMock(access_token="temporary-delete-session-token"),
        )
        migration_client = self._make_admin_client()
        self.create_client_mock.side_effect = [migration_client, self.supabase_client]

        response = self.client.post(
            "/auth/account/delete",
            json={
                "current_password": "WrongPassword123",
                "confirmation": "EXCLUIR_CONTA",
            },
            headers={"Authorization": "Bearer validated-user-token"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertNotIn("WrongPassword123", response.text)
        migration_client.auth.admin.sign_out.assert_not_awaited()
        migration_client.auth.admin.delete_user.assert_not_awaited()

    def test_account_delete_requires_explicit_confirmation(self):
        user = AuthenticatedUser(
            id="user-123",
            email="person@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_current_user] = lambda: user

        response = self.client.post(
            "/auth/account/delete",
            json={
                "current_password": "CurrentPass123",
                "confirmation": "DELETE",
            },
            headers={"Authorization": "Bearer validated-user-token"},
        )

        self.assertEqual(response.status_code, 422)
        self.assertNotIn("CurrentPass123", response.text)
        self.assertNotIn("DELETE", response.text)
        self.create_client_mock.assert_not_awaited()
