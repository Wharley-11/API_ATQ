from __future__ import annotations

import base64
import binascii
import json
import logging
import re
import unicodedata
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Iterable
from uuid import UUID, uuid4

import httpx
import nh3
from postgrest.exceptions import APIError
from storage3.exceptions import StorageApiError
from storage3.utils import StorageException
from supabase import AsyncClient, acreate_client
from supabase.lib.client_options import AsyncClientOptions
from supabase_auth.errors import AuthError

from app.config import settings

logger = logging.getLogger("atq_api.posts")

STORAGE_BUCKET = "post-covers"
MAX_PAGE_SIZE = 50
_MIME_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
}
_ALLOWED_HTML_TAGS = {
    "a", "blockquote", "br", "em", "h2", "h3", "li", "ol",
    "p", "strong", "u", "ul",
}
_ALLOWED_HTML_ATTRIBUTES = {"a": {"href", "title"}}
_SLUG_CHARS = re.compile(r"[^a-z0-9]+")


class PostNotFound(Exception):
    pass


class PostConflict(Exception):
    pass


class InvalidPostUpload(Exception):
    pass


class InvalidCommentParent(Exception):
    pass


class InvalidPostCursor(Exception):
    pass


class InvalidPostContent(Exception):
    pass


class PostsServiceUnavailable(Exception):
    pass


@asynccontextmanager
async def user_supabase_client(access_token: str) -> AsyncGenerator[AsyncClient, None]:
    options = AsyncClientOptions(
        headers={"Authorization": f"Bearer {access_token}"},
        auto_refresh_token=False,
        persist_session=False,
    )
    client = await acreate_client(settings.database_url, settings.supabase_key, options)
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


@asynccontextmanager
async def _admin_client() -> AsyncGenerator[AsyncClient, None]:
    options = AsyncClientOptions(auto_refresh_token=False, persist_session=False)
    client = await acreate_client(settings.database_url, settings.supabase_secret_key, options)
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


def sanitize_post_content(content: str) -> str:
    sanitized = nh3.clean(
        content,
        tags=_ALLOWED_HTML_TAGS,
        attributes=_ALLOWED_HTML_ATTRIBUTES,
        url_schemes={"http", "https"},
        url_relative="deny",
        link_rel="noopener noreferrer nofollow",
    )
    if len(sanitized) > settings.post_content_max_length:
        raise InvalidPostContent
    return sanitized


def _clean_content_output(value: object) -> str:
    return sanitize_post_content(value if isinstance(value, str) else "")


def _as_rows(data: object) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [row for row in data if isinstance(row, dict)]
    if isinstance(data, dict):
        return [data]
    return []


def _as_row(data: object) -> dict[str, Any] | None:
    return data if isinstance(data, dict) else None


def _to_slug(title: str) -> str:
    normalized = unicodedata.normalize("NFKD", title)
    ascii_title = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = _SLUG_CHARS.sub("-", ascii_title).strip("-")
    return slug[:120].rstrip("-") or "post"


def _encode_cursor(timestamp: str, item_id: str) -> str:
    raw = json.dumps([timestamp, item_id], separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        if not cursor or len(cursor) > 256:
            raise ValueError
        raw_cursor = cursor.encode("ascii")
        raw = base64.b64decode(
            raw_cursor + b"=" * (-len(raw_cursor) % 4),
            altchars=b"-_",
            validate=True,
        )
        value = json.loads(raw)
        if (
            not isinstance(value, list)
            or len(value) != 2
            or not isinstance(value[0], str)
            or not isinstance(value[1], str)
        ):
            raise ValueError
        timestamp = datetime.fromisoformat(value[0].replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            raise ValueError
        normalized_time = timestamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        return normalized_time, str(UUID(value[1]))
    except (
        binascii.Error,
        UnicodeEncodeError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        TypeError,
    ) as exc:
        raise ValueError("Invalid cursor") from exc


def _mime_category(mime_type: str) -> str:
    if mime_type.startswith("image/") and mime_type != "image/gif":
        return "image"
    if mime_type == "image/gif":
        return "gif"
    return "video"


def _max_upload_bytes(mime_type: str) -> int:
    category = _mime_category(mime_type)
    if category == "image":
        return settings.post_image_max_bytes
    if category == "gif":
        return settings.post_gif_max_bytes
    return settings.post_video_max_bytes


def _cover_path(user_id: str, post_id: UUID, upload_id: UUID, mime_type: str) -> str:
    extension = _MIME_EXTENSIONS[mime_type]
    return f"{user_id}/{post_id}/{upload_id}{extension}"


def _detect_mime_type(header: bytes) -> str | None:
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        return "video/mp4"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    return None


async def create_cover_upload_url(
    client: AsyncClient,
    user_id: str,
    mime_type: str,
    post_id: UUID | None = None,
) -> dict[str, Any]:
    if mime_type not in _MIME_EXTENSIONS:
        raise InvalidPostUpload

    assigned_post_id = post_id or uuid4()
    if post_id is not None:
        existing = await _get_owned_post(client, user_id, post_id)
        if existing is None:
            raise PostNotFound

    upload_id = uuid4()
    path = _cover_path(user_id, assigned_post_id, upload_id, mime_type)
    try:
        signed = await client.storage.from_(STORAGE_BUCKET).create_signed_upload_url(path)
    except (APIError, StorageException, httpx.HTTPError) as exc:
        logger.error("Post cover upload URL creation failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None

    return {
        "post_id": assigned_post_id,
        "upload_id": upload_id,
        "path": path,
        "signed_url": signed["signed_url"],
        "token": signed["token"],
        "max_bytes": _max_upload_bytes(mime_type),
    }


async def _remove_cover(client: AsyncClient, path: str) -> None:
    try:
        await client.storage.from_(STORAGE_BUCKET).remove([path])
    except (APIError, StorageException, httpx.HTTPError) as exc:
        logger.warning("Post cover cleanup failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None


async def _verify_cover_upload(
    client: AsyncClient,
    user_id: str,
    post_id: UUID,
    upload_id: UUID,
    expected_mime_type: str,
) -> tuple[str, str, str]:
    if expected_mime_type not in _MIME_EXTENSIONS:
        raise InvalidPostUpload

    path = _cover_path(user_id, post_id, upload_id, expected_mime_type)
    bucket = client.storage.from_(STORAGE_BUCKET)
    try:
        info = await bucket.info(path)
    except StorageApiError as exc:
        if exc.status == 404 and exc.code in {"NoSuchKey", "NoSuchObject"}:
            raise InvalidPostUpload from None
        logger.error("Post cover metadata lookup failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    except (APIError, StorageException, httpx.HTTPError) as exc:
        logger.error("Post cover metadata lookup failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None

    metadata = info.get("metadata")
    metadata = metadata if isinstance(metadata, dict) else {}
    size_value = info.get("size", metadata.get("size"))
    if size_value is None:
        await _remove_cover(client, path)
        raise InvalidPostUpload
    try:
        size = int(size_value)
    except (TypeError, ValueError):
        raise InvalidPostUpload from None
    if size < 1 or size > _max_upload_bytes(expected_mime_type):
        await _remove_cover(client, path)
        raise InvalidPostUpload

    try:
        signed = await bucket.create_signed_url(path, 60)
        signed_url = signed.get("signedURL") or signed.get("signedUrl")
        if not signed_url:
            raise InvalidPostUpload
        sample = bytearray()
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as http_client:
            async with http_client.stream(
                "GET",
                signed_url,
                headers={"Range": "bytes=0-63"},
            ) as response:
                if response.status_code not in (200, 206):
                    raise InvalidPostUpload
                async for chunk in response.aiter_bytes():
                    sample.extend(chunk[: max(0, 64 - len(sample))])
                    if len(sample) >= 64:
                        break
    except InvalidPostUpload:
        await _remove_cover(client, path)
        raise
    except (APIError, StorageException, httpx.HTTPError) as exc:
        logger.error("Post cover signature validation failed (error_type=%s).", type(exc).__name__)
        await _remove_cover(client, path)
        raise PostsServiceUnavailable from None

    detected_mime_type = _detect_mime_type(bytes(sample))
    if detected_mime_type is None or detected_mime_type != expected_mime_type:
        await _remove_cover(client, path)
        raise InvalidPostUpload
    return path, _mime_category(detected_mime_type), detected_mime_type


async def _get_owned_post(
    client: AsyncClient,
    user_id: str,
    post_id: UUID,
) -> dict[str, Any] | None:
    try:
        result = await (
            client.table("posts")
            .select("*")
            .eq("id", str(post_id))
            .eq("author_id", user_id)
            .is_("deleted_at", "null")
            .maybe_single()
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post ownership lookup failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    return _as_row(result.data if result is not None else None)


async def _sign_cover_paths(paths: Iterable[str]) -> dict[str, str]:
    path_list = list(dict.fromkeys(paths))
    if not path_list:
        return {}
    try:
        async with _admin_client() as admin:
            signed_rows = await admin.storage.from_(STORAGE_BUCKET).create_signed_urls(
                path_list,
                settings.post_cover_signed_url_seconds,
            )
    except (APIError, StorageException, AuthError, httpx.HTTPError) as exc:
        logger.error("Post cover read URL signing failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None

    urls: dict[str, str] = {}
    for row in signed_rows:
        path = row.get("path")
        url = row.get("signedURL") or row.get("signedUrl")
        if isinstance(path, str) and isinstance(url, str) and not row.get("error"):
            urls[path] = url
    if len(urls) != len(path_list):
        raise PostsServiceUnavailable
    return urls


def _author_from_row(row: dict[str, Any], prefix: str = "author") -> dict[str, Any]:
    return {
        "id": row.get(f"{prefix}_id"),
        "name": row.get(f"{prefix}_name") or "Usuário",
        "avatar_url": row.get(f"{prefix}_avatar_url"),
    }


def _feed_item(row: dict[str, Any], signed_urls: dict[str, str]) -> dict[str, Any]:
    cover_path = row["cover_path"]
    return {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "subtitle": row.get("subtitle"),
        "cover": {
            "url": signed_urls[cover_path],
            "media_type": row["cover_media_type"],
            "mime_type": row["cover_mime_type"],
        },
        "author": _author_from_row(row),
        "published_at": row["published_at"],
        "comment_count": int(row.get("comment_count") or 0),
        "like_count": int(row.get("like_count") or 0),
    }


def _decode_post_key(post_key: str) -> tuple[str, str]:
    try:
        return "id", str(UUID(post_key))
    except ValueError:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", post_key) or len(post_key) > 128:
            raise PostNotFound
        return "slug", post_key


async def get_public_post_id(client: AsyncClient, post_key: str) -> UUID:
    field, value = _decode_post_key(post_key)
    try:
        result = await (
            client.table("post_feed")
            .select("id")
            .eq(field, value)
            .maybe_single()
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Public post lookup failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    row = _as_row(result.data if result is not None else None)
    if row is None:
        raise PostNotFound
    return UUID(row["id"])


async def list_feed(
    client: AsyncClient,
    cursor: str | None,
    limit: int,
    author_id: UUID | None,
    query_text: str | None,
) -> dict[str, Any]:
    try:
        cursor_values = _decode_cursor(cursor) if cursor else None
    except ValueError:
        raise InvalidPostCursor from None

    query = (
        client.table("post_feed")
        .select(
            "id,author_id,slug,title,subtitle,cover_path,cover_media_type,"
            "cover_mime_type,published_at,author_name,author_avatar_url,"
            "comment_count,like_count"
        )
        .order("published_at", desc=True)
        .order("id", desc=True)
        .limit(limit + 1)
    )
    if cursor_values:
        cursor_time, cursor_id = cursor_values
        query = query.or_(
            f"published_at.lt.{cursor_time},and(published_at.eq.{cursor_time},id.lt.{cursor_id})"
        )
    if author_id:
        query = query.eq("author_id", str(author_id))
    if query_text:
        query = query.text_search("search_document", query_text.strip(), {"type": "websearch"})

    try:
        result = await query.execute()
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post feed query failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None

    rows = _as_rows(result.data)
    has_more = len(rows) > limit
    rows = rows[:limit]
    signed_urls = await _sign_cover_paths(row["cover_path"] for row in rows)
    items = [_feed_item(row, signed_urls) for row in rows]
    next_cursor = None
    if has_more and rows:
        last = rows[-1]
        next_cursor = _encode_cursor(str(last["published_at"]), str(last["id"]))
    return {"items": items, "next_cursor": next_cursor}


async def _get_public_post(
    client: AsyncClient,
    field: str,
    value: str,
) -> dict[str, Any] | None:
    result = await (
        client.table("post_public_detail")
        .select(
            "id,author_id,slug,title,subtitle,content_html,cover_path,"
            "cover_media_type,cover_mime_type,published_at,author_name,"
            "author_avatar_url,comment_count,like_count"
        )
        .eq(field, value)
        .maybe_single()
        .execute()
    )
    return _as_row(result.data if result is not None else None)


async def _get_profile(client: AsyncClient, user_id: str) -> dict[str, Any]:
    try:
        result = await (
            client.table("profiles")
            .select("id,name,avatar_url")
            .eq("id", user_id)
            .maybe_single()
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post author profile lookup failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    profile = _as_row(result.data if result is not None else None) or {}
    return {
        "author_id": profile.get("id", user_id),
        "author_name": profile.get("name") or "Usuário",
        "author_avatar_url": profile.get("avatar_url"),
    }


async def get_post(
    public_client: AsyncClient,
    post_key: str,
    user_id: str | None,
    user_client: AsyncClient | None,
) -> dict[str, Any]:
    field, value = _decode_post_key(post_key)
    try:
        post = await _get_public_post(public_client, field, value)
        if post is None and user_client is not None and user_id is not None:
            result = await (
                user_client.table("posts")
                .select(
                    "id,author_id,slug,title,subtitle,content_html,cover_path,"
                    "cover_media_type,cover_mime_type,status,created_at,updated_at,published_at"
                )
                .eq(field, value)
                .eq("author_id", user_id)
                .is_("deleted_at", "null")
                .maybe_single()
                .execute()
            )
            post = _as_row(result.data if result is not None else None)
            if post:
                post.update(await _get_profile(user_client, user_id))
                post["comment_count"] = 0
                post["like_count"] = 0
                post.setdefault("created_at", None)
                post.setdefault("updated_at", None)
                post.setdefault("status", "draft")
        if post is None:
            raise PostNotFound
        signed = await _sign_cover_paths([post["cover_path"]])
        post["content"] = _clean_content_output(post.pop("content_html", ""))
        post["cover"] = {
            "url": signed[post["cover_path"]],
            "media_type": post["cover_media_type"],
            "mime_type": post["cover_mime_type"],
        }
        post["author"] = _author_from_row(post)
        post.setdefault("status", "published")
        return post
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post detail query failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None


async def list_my_posts(
    client: AsyncClient,
    user_id: str,
    cursor: str | None,
    limit: int,
) -> dict[str, Any]:
    try:
        cursor_values = _decode_cursor(cursor) if cursor else None
    except ValueError:
        raise InvalidPostCursor from None

    query = (
        client.table("posts")
        .select(
            "id,slug,title,subtitle,status,cover_path,cover_media_type,"
            "cover_mime_type,created_at,updated_at,published_at"
        )
        .eq("author_id", user_id)
        .is_("deleted_at", "null")
        .order("created_at", desc=True)
        .order("id", desc=True)
        .limit(limit + 1)
    )
    if cursor_values:
        cursor_time, cursor_id = cursor_values
        query = query.or_(
            f"created_at.lt.{cursor_time},and(created_at.eq.{cursor_time},id.lt.{cursor_id})"
        )
    try:
        rows = _as_rows((await query.execute()).data)
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Author post query failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None

    has_more = len(rows) > limit
    rows = rows[:limit]
    signed_urls = await _sign_cover_paths(row["cover_path"] for row in rows)
    items = [
        {
            "id": row["id"],
            "slug": row["slug"],
            "title": row["title"],
            "subtitle": row.get("subtitle"),
            "status": row["status"],
            "cover": {
                "url": signed_urls[row["cover_path"]],
                "media_type": row["cover_media_type"],
                "mime_type": row["cover_mime_type"],
            },
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "published_at": row.get("published_at"),
        }
        for row in rows
    ]
    next_cursor = None
    if has_more and rows:
        last = rows[-1]
        next_cursor = _encode_cursor(str(last["created_at"]), str(last["id"]))
    return {"items": items, "next_cursor": next_cursor}


async def _insert_post_row(client: AsyncClient, payload: dict[str, Any]) -> dict[str, Any]:
    base_slug = _to_slug(payload["title"])
    for collision in range(20):
        slug = base_slug if collision == 0 else f"{base_slug}-{collision + 1}"
        payload["slug"] = slug
        try:
            result = await client.table("posts").insert(payload).execute()
            rows = _as_rows(result.data)
            if rows:
                return rows[0]
            raise PostsServiceUnavailable
        except (APIError, httpx.HTTPError) as exc:
            if getattr(exc, "code", None) == "23505" and collision < 19:
                continue
            if getattr(exc, "code", None) == "23505":
                raise PostConflict from None
            logger.error("Post creation failed (error_type=%s).", type(exc).__name__)
            raise PostsServiceUnavailable from None
    raise PostConflict


async def create_post(
    client: AsyncClient,
    user_id: str,
    request_data: dict[str, Any],
) -> dict[str, Any]:
    post_id = request_data["post_id"]
    cover_path, media_type, mime_type = await _verify_cover_upload(
        client,
        user_id,
        post_id,
        request_data["upload_id"],
        request_data["mime_type"],
    )
    status_value = request_data["status"]
    payload = {
        "id": str(post_id),
        "author_id": user_id,
        "title": request_data["title"].strip(),
        "subtitle": request_data.get("subtitle"),
        "content_html": sanitize_post_content(request_data.get("content", "")),
        "status": status_value,
        "published_at": datetime.now(timezone.utc).isoformat() if status_value == "published" else None,
        "cover_path": cover_path,
        "cover_media_type": media_type,
        "cover_mime_type": mime_type,
    }
    try:
        row = await _insert_post_row(client, payload)
    except (PostConflict, PostsServiceUnavailable):
        await _remove_cover(client, cover_path)
        raise
    return await _post_owner_response(client, row, user_id)


async def _post_owner_response(
    client: AsyncClient,
    row: dict[str, Any],
    user_id: str,
) -> dict[str, Any]:
    signed = await _sign_cover_paths([row["cover_path"]])
    row["content"] = _clean_content_output(row.get("content_html", ""))
    row["cover"] = {
        "url": signed[row["cover_path"]],
        "media_type": row["cover_media_type"],
        "mime_type": row["cover_mime_type"],
    }
    row["author"] = await _get_profile(client, user_id)
    row["author"] = {
        "id": row["author"].get("author_id"),
        "name": row["author"].get("author_name"),
        "avatar_url": row["author"].get("author_avatar_url"),
    }
    row.setdefault("comment_count", 0)
    row.setdefault("like_count", 0)
    return row


async def _drain_cover_cleanup_queue() -> None:
    try:
        async with _admin_client() as admin:
            queue_rows = _as_rows(
                (
                    await admin.table("post_cover_cleanup_queue")
                    .select("id,storage_path")
                    .order("id")
                    .limit(100)
                    .execute()
                ).data
            )
            if not queue_rows:
                return
            paths = [row["storage_path"] for row in queue_rows]
            ids = [row["id"] for row in queue_rows]
            await admin.storage.from_(STORAGE_BUCKET).remove(paths)
            await (
                admin.table("post_cover_cleanup_queue")
                .delete()
                .in_("id", ids)
                .execute()
            )
    except (APIError, StorageException, AuthError, httpx.HTTPError) as exc:
        logger.error("Queued post cover cleanup failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None


async def update_post(
    client: AsyncClient,
    user_id: str,
    post_id: UUID,
    request_data: dict[str, Any],
) -> dict[str, Any]:
    existing = await _get_owned_post(client, user_id, post_id)
    if existing is None:
        raise PostNotFound

    changes: dict[str, Any] = {}
    if "title" in request_data and request_data["title"] is not None:
        changes["title"] = request_data["title"].strip()
        changes["slug"] = _to_slug(changes["title"])
    if "subtitle" in request_data:
        changes["subtitle"] = request_data["subtitle"].strip() or None if request_data["subtitle"] else None
    if "content" in request_data and request_data["content"] is not None:
        changes["content_html"] = sanitize_post_content(request_data["content"])
    if request_data.get("status") is not None:
        status_value = request_data["status"]
        changes["status"] = status_value
        changes["published_at"] = (
            datetime.now(timezone.utc).isoformat()
            if status_value == "published" and existing.get("status") != "published"
            else existing.get("published_at") if status_value == "published" else None
        )

    if request_data.get("upload_id") is not None:
        new_path, media_type, mime_type = await _verify_cover_upload(
            client,
            user_id,
            post_id,
            request_data["upload_id"],
            request_data["mime_type"],
        )
        changes.update(
            cover_path=new_path,
            cover_media_type=media_type,
            cover_mime_type=mime_type,
        )

    if not changes:
        return await _post_owner_response(client, existing, user_id)

    base_slug = _to_slug(changes["title"]) if "title" in changes else None
    rows: list[dict[str, Any]] = []
    for collision in range(20):
        if base_slug:
            changes["slug"] = base_slug if collision == 0 else f"{base_slug}-{collision + 1}"
        try:
            result = await (
                client.table("posts")
                .update(changes)
                .eq("id", str(post_id))
                .eq("author_id", user_id)
                .is_("deleted_at", "null")
                .execute()
            )
            rows = _as_rows(result.data)
            break
        except (APIError, httpx.HTTPError) as exc:
            if getattr(exc, "code", None) == "23505" and base_slug and collision < 19:
                continue
            if request_data.get("upload_id") is not None:
                await _remove_cover(client, new_path)
            if getattr(exc, "code", None) == "23505":
                raise PostConflict from None
            logger.error("Post update failed (error_type=%s).", type(exc).__name__)
            raise PostsServiceUnavailable from None
    if not rows:
        if request_data.get("upload_id") is not None:
            await _remove_cover(client, new_path)
        raise PostNotFound

    await _drain_cover_cleanup_queue()
    return await _post_owner_response(client, rows[0], user_id)


async def delete_post(client: AsyncClient, user_id: str, post_id: UUID) -> None:
    existing = await _get_owned_post(client, user_id, post_id)
    if existing is None:
        raise PostNotFound
    try:
        result = await (
            client.table("posts")
            .update({"deleted_at": datetime.now(timezone.utc).isoformat()})
            .eq("id", str(post_id))
            .eq("author_id", user_id)
            .is_("deleted_at", "null")
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post deletion failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    if not _as_rows(result.data):
        raise PostNotFound
    await _drain_cover_cleanup_queue()


async def list_comments(
    client: AsyncClient,
    post_id: UUID,
    cursor: str | None,
    limit: int,
) -> dict[str, Any]:
    try:
        cursor_values = _decode_cursor(cursor) if cursor else None
    except ValueError:
        raise InvalidPostCursor from None
    query = (
        client.table("post_comments_public")
        .select(
            "id,post_id,author_id,parent_id,content,is_deleted,created_at,updated_at,"
            "author_name,author_avatar_url"
        )
        .eq("post_id", str(post_id))
        .order("created_at")
        .order("id")
        .limit(limit + 1)
    )
    if cursor_values:
        cursor_time, cursor_id = cursor_values
        query = query.or_(
            f"created_at.gt.{cursor_time},and(created_at.eq.{cursor_time},id.gt.{cursor_id})"
        )
    try:
        rows = _as_rows((await query.execute()).data)
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post comments query failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None

    has_more = len(rows) > limit
    rows = rows[:limit]
    items = [
        {
            "id": row["id"],
            "post_id": row["post_id"],
            "author_id": row["author_id"],
            "parent_id": row.get("parent_id"),
            "content": row.get("content"),
            "is_deleted": row["is_deleted"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "author": {
                "id": row["author_id"],
                "name": row.get("author_name") or "Usuário",
                "avatar_url": row.get("author_avatar_url"),
            },
        }
        for row in rows
    ]
    next_cursor = None
    if has_more and rows:
        last = rows[-1]
        next_cursor = _encode_cursor(str(last["created_at"]), str(last["id"]))
    return {"items": items, "next_cursor": next_cursor}


async def create_comment(
    client: AsyncClient,
    user_id: str,
    post_id: UUID,
    content: str,
    parent_id: UUID | None,
) -> dict[str, Any]:
    payload = {
        "post_id": str(post_id),
        "author_id": user_id,
        "content": content.strip(),
        "parent_id": str(parent_id) if parent_id else None,
    }
    try:
        result = await client.table("post_comments").insert(payload).execute()
    except (APIError, httpx.HTTPError) as exc:
        code = getattr(exc, "code", None)
        if code in {"23503", "P0001"}:
            raise InvalidCommentParent from None
        logger.error("Post comment creation failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    rows = _as_rows(result.data)
    if not rows:
        raise PostsServiceUnavailable
    comment_id = rows[0].get("id")
    if not comment_id:
        raise PostsServiceUnavailable
    try:
        public_result = await (
            client.table("post_comments_public")
            .select(
                "id,post_id,author_id,parent_id,content,is_deleted,created_at,updated_at,"
                "author_name,author_avatar_url"
            )
            .eq("id", str(comment_id))
            .maybe_single()
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post comment read failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    row = _as_row(public_result.data if public_result is not None else None)
    if row is None:
        raise PostsServiceUnavailable
    return _comment_response(row)


async def update_comment(
    client: AsyncClient,
    user_id: str,
    comment_id: UUID,
    content: str,
) -> dict[str, Any]:
    try:
        result = await (
            client.table("post_comments")
            .update({"content": content.strip()})
            .eq("id", str(comment_id))
            .eq("author_id", user_id)
            .is_("deleted_at", "null")
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post comment update failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    if not _as_rows(result.data):
        raise PostNotFound
    try:
        comment_result = await (
            client.table("post_comments_public")
            .select(
                "id,post_id,author_id,parent_id,content,is_deleted,created_at,updated_at,"
                "author_name,author_avatar_url"
            )
            .eq("id", str(comment_id))
            .maybe_single()
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post comment read failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    row = _as_row(comment_result.data if comment_result is not None else None)
    if row is None:
        raise PostNotFound
    return _comment_response(row)


def _comment_response(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "post_id": row["post_id"],
        "author_id": row["author_id"],
        "parent_id": row.get("parent_id"),
        "content": row.get("content"),
        "is_deleted": row["is_deleted"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "author": {
            "id": row["author_id"],
            "name": row.get("author_name") or "Usuário",
            "avatar_url": row.get("author_avatar_url"),
        },
    }


async def delete_comment(
    client: AsyncClient,
    user_id: str,
    comment_id: UUID,
) -> None:
    try:
        result = await (
            client.table("post_comments")
            .select("id,author_id,post_id,post:posts!inner(author_id)")
            .eq("id", str(comment_id))
            .is_("deleted_at", "null")
            .maybe_single()
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post comment ownership check failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    row = _as_row(result.data if result is not None else None)
    if row is None:
        raise PostNotFound
    post_info = row.get("post")
    post_info = post_info if isinstance(post_info, dict) else {}
    if row.get("author_id") != user_id and post_info.get("author_id") != user_id:
        raise PostNotFound

    try:
        updated = await (
            client.table("post_comments")
            .update({"deleted_at": datetime.now(timezone.utc).isoformat()})
            .eq("id", str(comment_id))
            .is_("deleted_at", "null")
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        logger.error("Post comment deletion failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    if not _as_rows(updated.data):
        raise PostNotFound


async def set_post_like(
    client: AsyncClient,
    user_id: str,
    post_id: UUID,
    liked: bool,
) -> dict[str, Any]:
    try:
        if liked:
            await (
                client.table("post_likes")
                .upsert(
                    {"post_id": str(post_id), "user_id": user_id},
                    on_conflict="post_id,user_id",
                    ignore_duplicates=True,
                )
                .execute()
            )
        else:
            await (
                client.table("post_likes")
                .delete()
                .eq("post_id", str(post_id))
                .eq("user_id", user_id)
                .execute()
            )
        count_response = await (
            client.table("post_feed")
            .select("like_count")
            .eq("id", str(post_id))
            .maybe_single()
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        if getattr(exc, "code", None) == "23503":
            raise PostNotFound from None
        logger.error("Post like operation failed (error_type=%s).", type(exc).__name__)
        raise PostsServiceUnavailable from None
    count_row = _as_row(count_response.data if count_response is not None else None)
    if count_row is None:
        raise PostNotFound
    return {"liked": liked, "like_count": int(count_row.get("like_count") or 0)}
