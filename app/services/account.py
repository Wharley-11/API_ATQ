from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx
from postgrest.exceptions import APIError
from supabase import AsyncClient, acreate_client
from supabase_auth.errors import AuthApiError, AuthError
from storage3.utils import StorageException

from app.config import settings

logger = logging.getLogger("atq_api.account")


class InvalidRecoveryToken(Exception):
    pass


class PasswordUpdateRejected(Exception):
    pass


class InvalidCurrentPassword(Exception):
    pass


class EmailChangeNotInitiated(Exception):
    pass


class AccountServiceUnavailable(Exception):
    pass


@asynccontextmanager
async def _supabase_client(api_key: str) -> AsyncGenerator[AsyncClient, None]:
    client = await acreate_client(settings.database_url, api_key)
    try:
        yield client
    finally:
        try:
            await client.auth.close()
        finally:
            try:
                await client.postgrest.aclose()
            finally:
                if client._storage is not None:
                    await client.storage.session.aclose()


async def _delete_user_post_covers(admin_client: AsyncClient, user_id: str) -> None:
    try:
        await (
            admin_client.table("posts")
            .select("id")
            .eq("author_id", user_id)
            .limit(1)
            .execute()
        )
    except APIError as exc:
        if getattr(exc, "code", None) in {"42P01", "PGRST205"}:
            return
        raise

    bucket = admin_client.storage.from_("post-covers")
    folders = [user_id]
    paths: list[str] = []
    while folders:
        folder = folders.pop()
        offset = 0
        while True:
            entries = await bucket.list(folder, {"limit": 1000, "offset": offset})
            for entry in entries:
                name = entry.get("name")
                if not isinstance(name, str) or not name or name in {".", ".."}:
                    continue
                path = f"{folder}/{name}"
                if not path.startswith(f"{user_id}/"):
                    continue
                if entry.get("id") is None and entry.get("metadata") is None:
                    folders.append(path)
                elif not any(part == ".." for part in path.split("/")):
                    paths.append(path)
            if len(entries) < 1000:
                break
            offset += 1000

    for start in range(0, len(paths), 100):
        await bucket.remove(paths[start : start + 100])


async def _clear_user_post_cover_queue(admin_client: AsyncClient, user_id: str) -> None:
    try:
        await (
            admin_client.table("post_cover_cleanup_queue")
            .delete()
            .like("storage_path", f"{user_id}/%")
            .execute()
        )
    except APIError as exc:
        if getattr(exc, "code", None) in {"42P01", "PGRST205"}:
            return
        raise


async def request_password_recovery(email: str) -> None:
    redirect_url = settings.auth_action_redirect_url
    if not redirect_url:
        logger.error("Password recovery redirect URL is not configured.")
        return

    try:
        async with _supabase_client(settings.supabase_key) as client:
            await client.auth.reset_password_for_email(
                email,
                {"redirect_to": redirect_url},
            )
    except Exception as exc:
        logger.warning(
            "Supabase password recovery request failed (error_type=%s).",
            type(exc).__name__,
        )


async def _revoke_all_sessions(user_id: str, access_token: str) -> None:
    try:
        async with _supabase_client(settings.supabase_secret_key) as admin_client:
            await (
                admin_client.table("profiles")
                .update({"tokens_valid_after": datetime.now(timezone.utc).isoformat()})
                .eq("id", user_id)
                .execute()
            )
            await admin_client.auth.admin.sign_out(access_token, scope="global")
    except (AuthError, APIError, httpx.HTTPError) as exc:
        logger.error(
            "Supabase session revocation failed (error_type=%s).",
            type(exc).__name__,
        )
        raise AccountServiceUnavailable from None


async def _revoke_temporary_session(access_token: str) -> None:
    try:
        async with _supabase_client(settings.supabase_secret_key) as admin_client:
            await admin_client.auth.admin.sign_out(access_token, scope="local")
    except (AuthError, APIError, httpx.HTTPError) as exc:
        logger.error(
            "Supabase temporary session revocation failed (error_type=%s).",
            type(exc).__name__,
        )
        raise AccountServiceUnavailable from None


async def reset_password(token_hash: str, new_password: str) -> None:
    async with _supabase_client(settings.supabase_key) as client:
        try:
            auth_response = await client.auth.verify_otp(
                {"token_hash": token_hash, "type": "recovery"}
            )
        except AuthApiError:
            logger.warning("Supabase rejected password recovery credentials.")
            raise InvalidRecoveryToken from None
        except (AuthError, APIError, httpx.HTTPError) as exc:
            logger.error(
                "Supabase password recovery verification failed (error_type=%s).",
                type(exc).__name__,
            )
            raise AccountServiceUnavailable from None

        if not auth_response.user or not auth_response.session:
            raise InvalidRecoveryToken

        user_id = auth_response.user.id
        access_token = auth_response.session.access_token

        try:
            await client.auth.update_user({"password": new_password})
        except AuthApiError as exc:
            logger.warning(
                "Supabase rejected password update (error_type=%s).",
                type(exc).__name__,
            )
            raise PasswordUpdateRejected from None
        except (AuthError, APIError, httpx.HTTPError) as exc:
            logger.error(
                "Supabase password update failed (error_type=%s).",
                type(exc).__name__,
            )
            raise AccountServiceUnavailable from None

    await _revoke_all_sessions(user_id, access_token)


async def _reauthenticate_user(
    client: AsyncClient,
    user_id: str,
    email: str,
    current_password: str,
) -> str:
    try:
        auth_response = await client.auth.sign_in_with_password(
            {"email": email, "password": current_password}
        )
    except AuthApiError as exc:
        logger.warning(
            "Supabase rejected account reauthentication (error_type=%s).",
            type(exc).__name__,
        )
        raise InvalidCurrentPassword from None
    except (AuthError, APIError, httpx.HTTPError) as exc:
        logger.error(
            "Supabase account reauthentication failed (error_type=%s).",
            type(exc).__name__,
        )
        raise AccountServiceUnavailable from None

    if (
        not auth_response.user
        or auth_response.user.id != user_id
        or not auth_response.session
    ):
        raise InvalidCurrentPassword
    return auth_response.session.access_token


async def change_password(
    user_id: str,
    email: str,
    current_password: str,
    new_password: str,
) -> None:
    async with _supabase_client(settings.supabase_key) as client:
        access_token = await _reauthenticate_user(
            client,
            user_id,
            email,
            current_password,
        )
        try:
            await client.auth.update_user({"password": new_password})
        except AuthApiError as exc:
            logger.warning(
                "Supabase rejected password update (error_type=%s).",
                type(exc).__name__,
            )
            raise PasswordUpdateRejected from None
        except (AuthError, APIError, httpx.HTTPError) as exc:
            logger.error(
                "Supabase password update failed (error_type=%s).",
                type(exc).__name__,
            )
            raise AccountServiceUnavailable from None
        finally:
            await _revoke_temporary_session(access_token)


async def change_email(
    user_id: str,
    current_email: str,
    current_password: str,
    new_email: str,
) -> None:
    redirect_url = settings.auth_action_redirect_url
    if not redirect_url:
        logger.error("Account action redirect URL is not configured.")
        raise AccountServiceUnavailable

    async with _supabase_client(settings.supabase_key) as client:
        access_token = await _reauthenticate_user(
            client,
            user_id,
            current_email,
            current_password,
        )

        try:
            await client.auth.update_user(
                {"email": new_email},
                {"email_redirect_to": redirect_url},
            )
        except AuthApiError as exc:
            logger.warning(
                "Supabase did not initiate email change (error_type=%s).",
                type(exc).__name__,
            )
            raise EmailChangeNotInitiated from None
        except (AuthError, APIError, httpx.HTTPError) as exc:
            logger.error(
                "Supabase email change failed (error_type=%s).",
                type(exc).__name__,
            )
            raise AccountServiceUnavailable from None
        finally:
            await _revoke_temporary_session(access_token)


async def delete_account(
    user_id: str,
    email: str,
    current_password: str,
) -> None:
    try:
        async with _supabase_client(settings.supabase_secret_key) as admin_client:
            migration_status = await (
                admin_client.table("account_deletion_migration")
                .select("singleton")
                .eq("singleton", True)
                .maybe_single()
                .execute()
            )
            if migration_status is None or not migration_status.data:
                logger.error("Account deletion migration is not installed.")
                raise AccountServiceUnavailable
    except (AuthError, APIError, httpx.HTTPError) as exc:
        logger.error(
            "Account deletion migration check failed (error_type=%s).",
            type(exc).__name__,
        )
        raise AccountServiceUnavailable from None

    async with _supabase_client(settings.supabase_key) as client:
        access_token = await _reauthenticate_user(
            client,
            user_id,
            email,
            current_password,
        )

    global_sessions_revoked = False
    try:
        async with _supabase_client(settings.supabase_secret_key) as admin_client:
            await _delete_user_post_covers(admin_client, user_id)
            await (
                admin_client.table("profiles")
                .update({"tokens_valid_after": datetime.now(timezone.utc).isoformat()})
                .eq("id", user_id)
                .execute()
            )
            await admin_client.auth.admin.sign_out(access_token, scope="global")
            global_sessions_revoked = True
            await admin_client.auth.admin.delete_user(user_id)
            await _clear_user_post_cover_queue(admin_client, user_id)
    except (AuthError, APIError, StorageException, httpx.HTTPError) as exc:
        if not global_sessions_revoked:
            await _revoke_temporary_session(access_token)
        logger.error(
            "Supabase account deletion failed (error_type=%s).",
            type(exc).__name__,
        )
        raise AccountServiceUnavailable from None
