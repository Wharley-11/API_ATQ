import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from pydantic import ValidationError

from app.schemas.posts import PostCreateRequest
from app.services.posts import (
    InvalidPostUpload,
    PostNotFound,
    _verify_cover_upload,
    create_post,
    get_post,
    sanitize_post_content,
    set_post_like,
    update_post,
)


class TestPosts(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_upload_magic_bytes_are_rejected_and_removed(self):
        user_id = str(uuid4())
        post_id = uuid4()
        upload_id = uuid4()
        bucket = MagicMock()
        bucket.info = AsyncMock(return_value={"metadata": {"size": "12"}})
        bucket.create_signed_url = AsyncMock(
            return_value={"signedURL": "https://storage.example/signed?token=redacted"}
        )
        bucket.remove = AsyncMock(return_value=[])
        client = MagicMock()
        client.storage.from_.return_value = bucket

        class InvalidResponse:
            status_code = 206

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_args):
                return None

            async def aiter_bytes(self):
                yield b"<html>not an image</html>"

        class InvalidHTTPClient:
            def __init__(self, **_kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_args):
                return None

            def stream(self, *_args, **_kwargs):
                return InvalidResponse()

        with patch("app.services.posts.httpx.AsyncClient", InvalidHTTPClient):
            with self.assertRaises(InvalidPostUpload):
                await _verify_cover_upload(
                    client,
                    user_id,
                    post_id,
                    upload_id,
                    "image/png",
                )

        bucket.remove.assert_awaited_once_with(
            [f"{user_id}/{post_id}/{upload_id}.png"]
        )

    async def test_post_content_is_sanitized_before_storage(self):
        post_id = uuid4()
        upload_id = uuid4()
        user_id = str(uuid4())
        client = MagicMock()
        inserted = {"id": str(post_id), "content_html": ""}
        client.table.return_value.insert.return_value.execute = AsyncMock(
            return_value=MagicMock(data=[inserted])
        )
        raw_content = (
            '<h2 onclick="run()">Título</h2>'
            '<script>alert(1)</script>'
            '<a href="javascript:alert(1)">link</a>'
            '<a href="https://example.com" onclick="run()">ok</a>'
            '<img src="data:image/png;base64,abc">'
        )

        with (
            patch(
                "app.services.posts._verify_cover_upload",
                new=AsyncMock(
                    return_value=(
                        f"{user_id}/{post_id}/{upload_id}.png",
                        "image",
                        "image/png",
                    )
                ),
            ),
            patch(
                "app.services.posts._post_owner_response",
                new=AsyncMock(return_value={"id": str(post_id)}),
            ),
        ):
            await create_post(
                client,
                user_id,
                {
                    "post_id": str(post_id),
                    "upload_id": str(upload_id),
                    "mime_type": "image/png",
                    "title": "Post",
                    "subtitle": None,
                    "content": raw_content,
                    "status": "draft",
                },
            )

        payload = client.table.return_value.insert.call_args.args[0]
        self.assertNotIn("<script", payload["content_html"])
        self.assertNotIn("onclick", payload["content_html"])
        self.assertNotIn("javascript:", payload["content_html"])
        self.assertNotIn("<img", payload["content_html"])
        self.assertIn('rel="noopener noreferrer nofollow"', payload["content_html"])
        self.assertIn('href="https://example.com"', payload["content_html"])

    async def test_only_the_post_owner_can_update_it(self):
        client = MagicMock()
        query = MagicMock()
        query.eq.return_value = query
        query.is_.return_value = query
        query.maybe_single.return_value = query
        query.execute = AsyncMock(return_value=MagicMock(data=None))
        client.table.return_value.select.return_value = query
        user_id = str(uuid4())
        post_id = uuid4()

        with self.assertRaises(PostNotFound):
            await update_post(
                client,
                user_id,
                post_id,
                {"title": "Alteração indevida"},
            )

        self.assertEqual(
            query.eq.call_args_list[1].args,
            ("author_id", user_id),
        )
        client.table.return_value.update.assert_not_called()

    async def test_another_users_draft_is_not_returned(self):
        public_client = MagicMock()
        public_query = MagicMock()
        public_query.eq.return_value = public_query
        public_query.maybe_single.return_value = public_query
        public_query.execute = AsyncMock(return_value=MagicMock(data=None))
        public_client.table.return_value.select.return_value = public_query

        user_client = MagicMock()
        draft_query = MagicMock()
        draft_query.eq.return_value = draft_query
        draft_query.is_.return_value = draft_query
        draft_query.maybe_single.return_value = draft_query
        draft_query.execute = AsyncMock(return_value=MagicMock(data=None))
        user_client.table.return_value.select.return_value = draft_query

        with self.assertRaises(PostNotFound):
            await get_post(
                public_client,
                "private-draft",
                str(uuid4()),
                user_client,
            )

        self.assertEqual(draft_query.eq.call_args_list[1].args[0], "author_id")

    def test_create_schema_rejects_mass_assignment_fields(self):
        with self.assertRaises(ValidationError):
            PostCreateRequest.model_validate(
                {
                    "post_id": uuid4(),
                    "upload_id": uuid4(),
                    "mime_type": "image/png",
                    "title": "Post",
                    "author_id": str(uuid4()),
                }
            )

    def test_sanitizer_removes_non_http_links_and_embedded_media(self):
        sanitized = sanitize_post_content(
            '<a href="/relative">relativo</a>'
            '<a href="data:text/html,x">data</a>'
            '<iframe src="https://example.com"></iframe>'
            '<video src="https://example.com/video.mp4"></video>'
        )
        self.assertNotIn('href="/relative"', sanitized)
        self.assertNotIn("data:text/html", sanitized)
        self.assertNotIn("<iframe", sanitized)
        self.assertNotIn("<video", sanitized)

    async def test_like_count_uses_public_feed_without_exposing_liker_ids(self):
        likes_table = MagicMock()
        likes_insert = MagicMock()
        likes_insert.execute = AsyncMock(return_value=MagicMock(data=[]))
        likes_table.upsert.return_value = likes_insert

        feed_table = MagicMock()
        feed_query = MagicMock()
        feed_query.select.return_value = feed_query
        feed_query.eq.return_value = feed_query
        feed_query.maybe_single.return_value = feed_query
        feed_query.execute = AsyncMock(
            return_value=MagicMock(data={"like_count": 3})
        )
        feed_table.select.return_value = feed_query

        client = MagicMock()
        client.table.side_effect = {
            "post_likes": likes_table,
            "post_feed": feed_table,
        }.get
        result = await set_post_like(client, str(uuid4()), uuid4(), True)

        self.assertEqual(result, {"liked": True, "like_count": 3})
        likes_insert.execute.assert_awaited_once()
        likes_table.select.assert_not_called()
        likes_table.upsert.assert_called_once()


if __name__ == "__main__":
    unittest.main()
