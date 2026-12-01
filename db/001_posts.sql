-- User-generated posts, comments, likes, and private cover uploads.
-- Public reads are exposed through the restricted views below.

CREATE TABLE public.posts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    author_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    title text NOT NULL,
    subtitle text,
    content_html text NOT NULL DEFAULT '',
    slug text NOT NULL UNIQUE,
    status text NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'published')),
    cover_path text NOT NULL UNIQUE,
    cover_media_type text NOT NULL
        CHECK (cover_media_type IN ('image', 'gif', 'video')),
    cover_mime_type text NOT NULL
        CHECK (cover_mime_type IN (
            'image/jpeg', 'image/png', 'image/webp', 'image/gif',
            'video/mp4', 'video/webm'
        )),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz,
    deleted_at timestamptz,
    search_document tsvector GENERATED ALWAYS AS (
        to_tsvector(
            'simple',
            coalesce(title, '') || ' ' || coalesce(subtitle, '')
        )
    ) STORED,
    CONSTRAINT posts_title_length CHECK (char_length(title) BETWEEN 1 AND 1000),
    CONSTRAINT posts_subtitle_length CHECK (
        subtitle IS NULL OR char_length(subtitle) <= 2000
    ),
    CONSTRAINT posts_content_length CHECK (char_length(content_html) <= 200000),
    CONSTRAINT posts_slug_format CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    CONSTRAINT posts_publish_timestamp CHECK (
        (status = 'draft' AND published_at IS NULL)
        OR (status = 'published' AND published_at IS NOT NULL)
    ),
    CONSTRAINT posts_cover_path_owned CHECK (
        split_part(cover_path, '/', 1) = author_id::text
        AND split_part(cover_path, '/', 2) = id::text
        AND split_part(cover_path, '/', 3)
            ~ '^[0-9a-f-]{36}\.(jpg|png|webp|gif|mp4|webm)$'
        AND split_part(cover_path, '/', 4) = ''
    )
);

CREATE INDEX posts_public_feed_idx
    ON public.posts (published_at DESC, id DESC)
    WHERE status = 'published' AND deleted_at IS NULL;
CREATE INDEX posts_author_created_idx
    ON public.posts (author_id, created_at DESC, id DESC)
    WHERE deleted_at IS NULL;
CREATE INDEX posts_search_document_idx
    ON public.posts USING gin (search_document);

CREATE TABLE public.post_comments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    post_id uuid NOT NULL REFERENCES public.posts(id) ON DELETE CASCADE,
    author_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    parent_id uuid,
    content text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz,
    CONSTRAINT post_comments_content_length
        CHECK (char_length(content) BETWEEN 1 AND 2000),
    CONSTRAINT post_comments_parent_not_self CHECK (parent_id IS NULL OR parent_id <> id),
    CONSTRAINT post_comments_id_post_unique UNIQUE (id, post_id),
    CONSTRAINT post_comments_parent_same_post
        FOREIGN KEY (parent_id, post_id)
        REFERENCES public.post_comments(id, post_id)
        ON DELETE CASCADE
);

CREATE INDEX post_comments_post_cursor_idx
    ON public.post_comments (post_id, created_at, id)
    WHERE deleted_at IS NULL;
CREATE INDEX post_comments_author_idx ON public.post_comments (author_id);

CREATE TABLE public.post_likes (
    post_id uuid NOT NULL REFERENCES public.posts(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, user_id)
);

CREATE INDEX post_likes_user_idx ON public.post_likes (user_id);

CREATE TABLE public.post_cover_cleanup_queue (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    storage_path text NOT NULL UNIQUE,
    enqueued_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.post_cover_cleanup_queue ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.post_cover_cleanup_queue FROM PUBLIC, anon, authenticated;
GRANT SELECT, DELETE ON public.post_cover_cleanup_queue TO service_role;

CREATE OR REPLACE FUNCTION public.set_posts_updated_at()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $function$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$function$;

CREATE TRIGGER posts_set_updated_at
BEFORE UPDATE ON public.posts
FOR EACH ROW EXECUTE FUNCTION public.set_posts_updated_at();

CREATE OR REPLACE FUNCTION public.enqueue_post_cover_cleanup()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
    IF TG_OP = 'DELETE' THEN
        INSERT INTO public.post_cover_cleanup_queue (storage_path)
        VALUES (OLD.cover_path)
        ON CONFLICT (storage_path) DO NOTHING;
        RETURN OLD;
    END IF;

    IF OLD.cover_path IS DISTINCT FROM NEW.cover_path
       OR (OLD.deleted_at IS NULL AND NEW.deleted_at IS NOT NULL)
    THEN
        INSERT INTO public.post_cover_cleanup_queue (storage_path)
        VALUES (OLD.cover_path)
        ON CONFLICT (storage_path) DO NOTHING;
    END IF;
    RETURN NEW;
END;
$function$;

CREATE TRIGGER posts_enqueue_cover_cleanup
AFTER UPDATE OF cover_path, deleted_at OR DELETE ON public.posts
FOR EACH ROW EXECUTE FUNCTION public.enqueue_post_cover_cleanup();

CREATE TRIGGER post_comments_set_updated_at
BEFORE UPDATE ON public.post_comments
FOR EACH ROW EXECUTE FUNCTION public.set_posts_updated_at();

CREATE OR REPLACE FUNCTION public.validate_post_comment_parent()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $function$
DECLARE
    parent_depth integer;
BEGIN
    IF NEW.parent_id IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT CASE WHEN parent.parent_id IS NULL THEN 0 ELSE 1 END
      INTO parent_depth
      FROM public.post_comments AS parent
     WHERE parent.id = NEW.parent_id
       AND parent.post_id = NEW.post_id;

    IF parent_depth IS NULL OR parent_depth <> 0 THEN
        RAISE EXCEPTION 'Comment replies may only be one level deep';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER post_comments_validate_parent
BEFORE INSERT OR UPDATE OF parent_id, post_id ON public.post_comments
FOR EACH ROW EXECUTE FUNCTION public.validate_post_comment_parent();

CREATE OR REPLACE FUNCTION public.protect_post_comment_edits()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $function$
BEGIN
    IF OLD.author_id <> auth.uid()
       AND (
           NEW.id IS DISTINCT FROM OLD.id
           OR NEW.post_id IS DISTINCT FROM OLD.post_id
           OR NEW.author_id IS DISTINCT FROM OLD.author_id
           OR NEW.parent_id IS DISTINCT FROM OLD.parent_id
           OR NEW.content IS DISTINCT FROM OLD.content
           OR NEW.created_at IS DISTINCT FROM OLD.created_at
       )
    THEN
        RAISE EXCEPTION 'Only the comment author may edit comment content';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER post_comments_protect_edits
BEFORE UPDATE ON public.post_comments
FOR EACH ROW EXECUTE FUNCTION public.protect_post_comment_edits();

REVOKE ALL ON FUNCTION public.set_posts_updated_at()
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.enqueue_post_cover_cleanup()
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.validate_post_comment_parent()
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.protect_post_comment_edits()
    FROM PUBLIC, anon, authenticated;

ALTER TABLE public.posts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.post_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.post_likes ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.posts, public.post_comments, public.post_likes
    FROM PUBLIC, anon, authenticated;
GRANT SELECT ON public.posts, public.post_comments
    TO anon, authenticated;
GRANT INSERT (
    id, author_id, title, subtitle, content_html, slug, status,
    cover_path, cover_media_type, cover_mime_type, published_at
) ON public.posts TO authenticated;
GRANT UPDATE (
    title, subtitle, content_html, slug, status,
    cover_path, cover_media_type, cover_mime_type, published_at, deleted_at
) ON public.posts TO authenticated;
GRANT INSERT (post_id, author_id, parent_id, content)
    ON public.post_comments TO authenticated;
GRANT UPDATE (content, deleted_at)
    ON public.post_comments TO authenticated;
GRANT INSERT (post_id, user_id) ON public.post_likes TO authenticated;
GRANT DELETE ON public.post_likes TO authenticated;

CREATE POLICY posts_select_published_or_own
    ON public.posts FOR SELECT TO anon, authenticated
    USING (
        (status = 'published' AND deleted_at IS NULL)
        OR author_id = (SELECT auth.uid())
    );
CREATE POLICY posts_insert_own
    ON public.posts FOR INSERT TO authenticated
    WITH CHECK (author_id = (SELECT auth.uid()) AND deleted_at IS NULL);
CREATE POLICY posts_update_own
    ON public.posts FOR UPDATE TO authenticated
    USING (author_id = (SELECT auth.uid()) AND deleted_at IS NULL)
    WITH CHECK (author_id = (SELECT auth.uid()));

CREATE POLICY post_comments_select_published
    ON public.post_comments FOR SELECT TO anon, authenticated
    USING (
        EXISTS (
            SELECT 1
              FROM public.posts AS post
             WHERE post.id = post_id
               AND post.status = 'published'
               AND post.deleted_at IS NULL
        )
        AND deleted_at IS NULL
    );
CREATE POLICY post_comments_insert_own
    ON public.post_comments FOR INSERT TO authenticated
    WITH CHECK (
        author_id = (SELECT auth.uid())
        AND EXISTS (
            SELECT 1
              FROM public.posts AS post
             WHERE post.id = post_id
               AND post.status = 'published'
               AND post.deleted_at IS NULL
        )
    );
CREATE POLICY post_comments_update_author_or_post_author
    ON public.post_comments FOR UPDATE TO authenticated
    USING (
        author_id = (SELECT auth.uid())
        OR EXISTS (
            SELECT 1
              FROM public.posts AS post
             WHERE post.id = post_id
               AND post.author_id = (SELECT auth.uid())
               AND post.deleted_at IS NULL
        )
    )
    WITH CHECK (
        author_id = (SELECT auth.uid())
        OR EXISTS (
            SELECT 1
              FROM public.posts AS post
             WHERE post.id = post_comments.post_id
               AND post.author_id = (SELECT auth.uid())
               AND post.deleted_at IS NULL
        )
    );

CREATE POLICY post_likes_select_published
    ON public.post_likes FOR SELECT TO anon, authenticated
    USING (
        EXISTS (
            SELECT 1
              FROM public.posts AS post
             WHERE post.id = post_id
               AND post.status = 'published'
               AND post.deleted_at IS NULL
        )
    );
CREATE POLICY post_likes_insert_own
    ON public.post_likes FOR INSERT TO authenticated
    WITH CHECK (
        user_id = (SELECT auth.uid())
        AND EXISTS (
            SELECT 1
              FROM public.posts AS post
             WHERE post.id = post_id
               AND post.status = 'published'
               AND post.deleted_at IS NULL
        )
    );
CREATE POLICY post_likes_delete_own
    ON public.post_likes FOR DELETE TO authenticated
    USING (user_id = (SELECT auth.uid()));

CREATE OR REPLACE VIEW public.post_feed
WITH (security_barrier = true)
AS
SELECT
    post.id,
    post.author_id,
    post.slug,
    post.title,
    post.subtitle,
    post.cover_path,
    post.cover_media_type,
    post.cover_mime_type,
    post.published_at,
    post.search_document,
    profile.name AS author_name,
    profile.avatar_url AS author_avatar_url,
    (
        SELECT count(*)::integer
          FROM public.post_comments AS comment
         WHERE comment.post_id = post.id
           AND comment.deleted_at IS NULL
    ) AS comment_count,
    (
        SELECT count(*)::integer
          FROM public.post_likes AS like_row
         WHERE like_row.post_id = post.id
    ) AS like_count
FROM public.posts AS post
JOIN public.profiles AS profile ON profile.id = post.author_id
WHERE post.status = 'published'
  AND post.deleted_at IS NULL;

CREATE OR REPLACE VIEW public.post_public_detail
WITH (security_barrier = true)
AS
SELECT
    post.id,
    post.author_id,
    post.slug,
    post.title,
    post.subtitle,
    post.content_html,
    post.cover_path,
    post.cover_media_type,
    post.cover_mime_type,
    post.published_at,
    profile.name AS author_name,
    profile.avatar_url AS author_avatar_url,
    (
        SELECT count(*)::integer
          FROM public.post_comments AS comment
         WHERE comment.post_id = post.id
           AND comment.deleted_at IS NULL
    ) AS comment_count,
    (
        SELECT count(*)::integer
          FROM public.post_likes AS like_row
         WHERE like_row.post_id = post.id
    ) AS like_count
FROM public.posts AS post
JOIN public.profiles AS profile ON profile.id = post.author_id
WHERE post.status = 'published'
  AND post.deleted_at IS NULL;

CREATE OR REPLACE VIEW public.post_comments_public
WITH (security_barrier = true)
AS
SELECT
    comment.id,
    comment.post_id,
    comment.author_id,
    comment.parent_id,
    CASE
        WHEN comment.deleted_at IS NULL THEN comment.content
        ELSE NULL
    END AS content,
    (comment.deleted_at IS NOT NULL) AS is_deleted,
    comment.created_at,
    comment.updated_at,
    profile.name AS author_name,
    profile.avatar_url AS author_avatar_url
FROM public.post_comments AS comment
JOIN public.posts AS post ON post.id = comment.post_id
JOIN public.profiles AS profile ON profile.id = comment.author_id
WHERE post.status = 'published'
  AND post.deleted_at IS NULL;

REVOKE ALL ON public.post_feed, public.post_public_detail, public.post_comments_public
    FROM PUBLIC, anon, authenticated;
GRANT SELECT ON public.post_feed, public.post_public_detail, public.post_comments_public
    TO anon, authenticated;

INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'post-covers',
    'post-covers',
    false,
    104857600,
    ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif', 'video/mp4', 'video/webm']
)
ON CONFLICT (id) DO UPDATE
SET public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

CREATE POLICY post_covers_select_own
    ON storage.objects FOR SELECT TO authenticated
    USING (
        bucket_id = 'post-covers'
        AND (storage.foldername(name))[1] = (SELECT auth.uid())::text
    );
CREATE POLICY post_covers_insert_own
    ON storage.objects FOR INSERT TO authenticated
    WITH CHECK (
        bucket_id = 'post-covers'
        AND (storage.foldername(name))[1] = (SELECT auth.uid())::text
    );
CREATE POLICY post_covers_delete_own
    ON storage.objects FOR DELETE TO authenticated
    USING (
        bucket_id = 'post-covers'
        AND (storage.foldername(name))[1] = (SELECT auth.uid())::text
    );
