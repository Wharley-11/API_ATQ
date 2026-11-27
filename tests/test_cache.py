import asyncio
import unittest

from app.utils.cache import MemoryCache


class TestMemoryCache(unittest.IsolatedAsyncioTestCase):
    async def test_tag_invalidation_removes_only_matching_entries(self):
        cache = MemoryCache()
        await cache.set_json("public:product:a", {"id": "a"}, 30, tags=("catalog",))
        await cache.set_json("user:1:profile", {"id": "1"}, 30, tags=("profile:1",))

        await cache.invalidate_tag("catalog")

        self.assertIsNone(await cache.get_json("public:product:a"))
        self.assertEqual(await cache.get_json("user:1:profile"), {"id": "1"})

    async def test_expired_value_is_not_returned(self):
        cache = MemoryCache()
        await cache.set_json("short-lived", {"value": 1}, 1)
        await asyncio.sleep(1.05)

        self.assertIsNone(await cache.get_json("short-lived"))


if __name__ == "__main__":
    unittest.main()
