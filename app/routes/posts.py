from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase import AsyncClient

from app.config import get_db
from app.schemas.posts import (
    CommentCreateRequest,
    CommentPage,
    CommentUpdateRequest,
    MyPostPage,
    PostComment,
    PostCreateRequest,
    PostDetail,
    PostFeedPage,
    PostLikeResponse,
    PostMediaUploadRequest,
    PostMediaUploadResponse,
    PostUpdateRequest,
)
from app.services.posts import (
    InvalidCommentParent,
    InvalidPostContent,
    InvalidPostCursor,
    InvalidPostUpload,
    PostConflict,
    PostNotFound,
    PostsServiceUnavailable,
    create_comment as create_post_comment,
    create_cover_upload_url,
    create_post as create_post_record,
    delete_comment as delete_post_comment,
    delete_post as soft_delete_post,
    get_post,
    get_public_post_id,
    list_comments,
    list_feed,
    list_my_posts,
    set_post_like,
    update_comment as update_post_comment,
    update_post as update_post_record,
    user_supabase_client,
)
from app.utils.deps import get_current_user, get_current_user_optional
from app.utils.security import AuthenticatedUser, limiter

router = APIRouter(prefix="/posts", tags=["posts"])
_bearer = HTTPBearer(auto_error=True)
_optional_bearer = HTTPBearer(auto_error=False)


async def get_posts_user_client(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    user: AuthenticatedUser = Depends(get_current_user),
) -> AsyncIterator[AsyncClient]:
    async with user_supabase_client(credentials.credentials) as client:
        yield client


async def get_optional_posts_user_client(
    credentials: HTTPAuthorizationCredentials | None = Depends(_optional_bearer),
    user: AuthenticatedUser | None = Depends(get_current_user_optional),
) -> AsyncIterator[AsyncClient | None]:
    if credentials is None or user is None:
        yield None
        return
    async with user_supabase_client(credentials.credentials) as client:
        yield client


def _raise_http_error(exc: Exception) -> None:
    if isinstance(exc, PostNotFound):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post ou comentário não encontrado.",
        ) from None
    if isinstance(exc, PostConflict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Não foi possível salvar o post com esses dados.",
        ) from None
    if isinstance(exc, (InvalidPostUpload, InvalidCommentParent)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Arquivo ou referência inválida.",
        ) from None
    if isinstance(exc, InvalidPostCursor):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cursor inválido.",
        ) from None
    if isinstance(exc, InvalidPostContent):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="O conteúdo sanitizado excede o limite permitido.",
        ) from None
    if isinstance(exc, PostsServiceUnavailable):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Não foi possível concluir a operação. Tente novamente.",
        ) from None
    raise exc


@router.post(
    "/media/upload-url",
    response_model=PostMediaUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/hour")
async def create_post_media_upload_url(
    request: Request,
    body: PostMediaUploadRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> PostMediaUploadResponse:
    try:
        result = await create_cover_upload_url(client, user.id, body.mime_type)
    except (InvalidPostUpload, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return PostMediaUploadResponse(**result)


@router.post(
    "/{post_id}/cover/upload-url",
    response_model=PostMediaUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/hour")
async def create_post_cover_upload_url(
    request: Request,
    post_id: UUID,
    body: PostMediaUploadRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> PostMediaUploadResponse:
    try:
        result = await create_cover_upload_url(
            client,
            user.id,
            body.mime_type,
            post_id=post_id,
        )
    except (PostNotFound, InvalidPostUpload, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return PostMediaUploadResponse(**result)


@router.post("", response_model=PostDetail, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/hour")
async def create_post(
    request: Request,
    body: PostCreateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> PostDetail:
    try:
        row = await create_post_record(
            client,
            user.id,
            body.model_dump(mode="json"),
        )
    except (
        InvalidPostUpload,
        InvalidPostContent,
        PostConflict,
        PostsServiceUnavailable,
    ) as exc:
        _raise_http_error(exc)
    return PostDetail(**row)


@router.get("", response_model=PostFeedPage)
@limiter.limit("60/minute")
async def get_posts_feed(
    request: Request,
    cursor: str | None = Query(default=None, max_length=256),
    limit: int = Query(default=20, ge=1, le=50),
    author_id: UUID | None = Query(default=None),
    q: str | None = Query(default=None, max_length=150),
    client: AsyncClient = Depends(get_db),
) -> PostFeedPage:
    try:
        result = await list_feed(client, cursor, limit, author_id, q)
    except (InvalidPostCursor, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return PostFeedPage(**result)


@router.get("/me", response_model=MyPostPage)
@limiter.limit("60/minute")
async def get_my_posts(
    request: Request,
    cursor: str | None = Query(default=None, max_length=256),
    limit: int = Query(default=20, ge=1, le=50),
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> MyPostPage:
    try:
        result = await list_my_posts(client, user.id, cursor, limit)
    except (InvalidPostCursor, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return MyPostPage(**result)


@router.get("/{post_key}", response_model=PostDetail)
@limiter.limit("120/minute")
async def get_post_detail(
    request: Request,
    post_key: str,
    public_client: AsyncClient = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_current_user_optional),
    user_client: AsyncClient | None = Depends(get_optional_posts_user_client),
) -> PostDetail:
    try:
        row = await get_post(
            public_client,
            post_key,
            user.id if user else None,
            user_client,
        )
    except (PostNotFound, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return PostDetail(**row)


@router.get("/me/{post_key}", response_model=PostDetail)
@limiter.limit("60/minute")
async def get_my_post_detail(
    request: Request,
    post_key: str,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> PostDetail:
    try:
        row = await get_post(client, post_key, user.id, client)
    except (PostNotFound, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return PostDetail(**row)


@router.patch("/{post_id}", response_model=PostDetail)
@limiter.limit("30/minute")
async def update_post(
    request: Request,
    post_id: UUID,
    body: PostUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> PostDetail:
    try:
        row = await update_post_record(
            client,
            user.id,
            post_id,
            body.model_dump(exclude_unset=True, mode="json"),
        )
    except (
        PostNotFound,
        PostConflict,
        InvalidPostUpload,
        InvalidPostContent,
        PostsServiceUnavailable,
    ) as exc:
        _raise_http_error(exc)
    return PostDetail(**row)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute")
async def delete_post(
    request: Request,
    post_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> Response:
    try:
        await soft_delete_post(client, user.id, post_id)
    except (PostNotFound, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{post_key}/comments", response_model=CommentPage)
@limiter.limit("60/minute")
async def get_post_comments(
    request: Request,
    post_key: str,
    cursor: str | None = Query(default=None, max_length=256),
    limit: int = Query(default=20, ge=1, le=50),
    client: AsyncClient = Depends(get_db),
) -> CommentPage:
    try:
        post_id = await get_public_post_id(client, post_key)
        result = await list_comments(client, post_id, cursor, limit)
    except (PostNotFound, InvalidPostCursor, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return CommentPage(**result)


@router.post(
    "/{post_key}/comments",
    response_model=PostComment,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
async def create_comment(
    request: Request,
    post_key: str,
    body: CommentCreateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> PostComment:
    try:
        post_id = await get_public_post_id(client, post_key)
        row = await create_post_comment(
            client,
            user.id,
            post_id,
            body.content,
            body.parent_id,
        )
    except (
        PostNotFound,
        InvalidCommentParent,
        PostsServiceUnavailable,
    ) as exc:
        _raise_http_error(exc)
    return PostComment(**row)


@router.patch("/comments/{comment_id}", response_model=PostComment)
@limiter.limit("30/minute")
async def update_comment(
    request: Request,
    comment_id: UUID,
    body: CommentUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> PostComment:
    try:
        row = await update_post_comment(client, user.id, comment_id, body.content)
    except (PostNotFound, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return PostComment(**row)


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("30/minute")
async def delete_comment(
    request: Request,
    comment_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> Response:
    try:
        await delete_post_comment(client, user.id, comment_id)
    except (PostNotFound, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{post_key}/like", response_model=PostLikeResponse)
@limiter.limit("60/minute")
async def like_post(
    request: Request,
    post_key: str,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> PostLikeResponse:
    try:
        post_id = await get_public_post_id(client, post_key)
        result = await set_post_like(client, user.id, post_id, True)
    except (PostNotFound, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return PostLikeResponse(**result)


@router.delete("/{post_key}/like", response_model=PostLikeResponse)
@limiter.limit("60/minute")
async def unlike_post(
    request: Request,
    post_key: str,
    user: AuthenticatedUser = Depends(get_current_user),
    client: AsyncClient = Depends(get_posts_user_client),
) -> PostLikeResponse:
    try:
        post_id = await get_public_post_id(client, post_key)
        result = await set_post_like(client, user.id, post_id, False)
    except (PostNotFound, PostsServiceUnavailable) as exc:
        _raise_http_error(exc)
    return PostLikeResponse(**result)
