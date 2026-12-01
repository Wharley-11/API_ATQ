from pathlib import Path
import unittest


POSTS_MIGRATION = Path(__file__).resolve().parents[1] / "db" / "001_posts.sql"


class TestPostsMigration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = POSTS_MIGRATION.read_text(encoding="utf-8").lower()

    def test_tables_have_rls_and_ownership_policies(self):
        for table in ("posts", "post_comments", "post_likes"):
            with self.subTest(table=table):
                self.assertIn(f"alter table public.{table} enable row level security", self.sql)
        self.assertIn("author_id = (select auth.uid())", self.sql)
        self.assertIn("user_id = (select auth.uid())", self.sql)
        self.assertIn("posts_select_published_or_own", self.sql)
        self.assertNotIn(
            "grant select on public.posts, public.post_comments, public.post_likes",
            self.sql,
        )

    def test_deleted_comment_content_is_hidden_from_direct_table_reads(self):
        policy_start = self.sql.index("create policy post_comments_select_published")
        policy_end = self.sql.index(");", policy_start)
        policy = self.sql[policy_start:policy_end]
        self.assertIn("and deleted_at is null", policy)

    def test_feed_views_exclude_unpublished_and_deleted_posts(self):
        self.assertIn("create or replace view public.post_feed", self.sql)
        self.assertIn("create or replace view public.post_public_detail", self.sql)
        self.assertGreaterEqual(
            self.sql.count("where post.status = 'published'"),
            2,
        )
        self.assertIn("post.deleted_at is null", self.sql)

    def test_reply_depth_and_storage_cleanup_are_enforced(self):
        self.assertIn("post_comments_parent_same_post", self.sql)
        self.assertIn("validate_post_comment_parent", self.sql)
        self.assertIn("posts_enqueue_cover_cleanup", self.sql)
        self.assertIn("post_cover_cleanup_queue", self.sql)
        self.assertIn("on delete cascade", self.sql)

    def test_cover_bucket_is_private_and_user_scoped(self):
        self.assertIn("'post-covers',", self.sql)
        self.assertIn("false,", self.sql)
        self.assertIn("post_covers_insert_own", self.sql)
        self.assertIn("post_covers_delete_own", self.sql)
        self.assertIn("(storage.foldername(name))[1] = (select auth.uid())::text", self.sql)
        self.assertIn("104857600", self.sql)


if __name__ == "__main__":
    unittest.main()
