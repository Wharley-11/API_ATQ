from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.config import settings

CoverMimeType = Literal[
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
    "video/mp4",
    "video/webm",
]
PostStatus = Literal["draft", "published"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PostMediaUploadRequest(StrictModel):
    mime_type: CoverMimeType


class PostMediaUploadResponse(BaseModel):
    post_id: UUID
    upload_id: UUID
    path: str
    signed_url: str
    token: str
    max_bytes: int


class PostCreateRequest(StrictModel):
    post_id: UUID
    upload_id: UUID
    mime_type: CoverMimeType
    title: str = Field(min_length=1, max_length=settings.post_title_max_length)
    subtitle: str | None = Field(default=None, max_length=settings.post_subtitle_max_length)
    content: str = Field(default="", max_length=settings.post_content_max_length)
    status: PostStatus = "draft"

    @model_validator(mode="after")
    def validate_title_and_subtitle(self) -> "PostCreateRequest":
        if not self.title.strip():
            raise ValueError("O título não pode ficar vazio.")
        if self.subtitle is not None and not self.subtitle.strip():
            self.subtitle = None
        return self


class PostUpdateRequest(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=settings.post_title_max_length)
    subtitle: str | None = Field(default=None, max_length=settings.post_subtitle_max_length)
    content: str | None = Field(default=None, max_length=settings.post_content_max_length)
    status: PostStatus | None = None
    upload_id: UUID | None = None
    mime_type: CoverMimeType | None = None

    @model_validator(mode="after")
    def validate_changes(self) -> "PostUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("Informe ao menos um campo para atualizar.")
        for field_name in ("title", "content", "status"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"O campo {field_name} não pode ser nulo.")
        if self.title is not None and not self.title.strip():
            raise ValueError("O título não pode ficar vazio.")
        if (self.upload_id is None) != (self.mime_type is None):
            raise ValueError("Informe upload_id e mime_type juntos para trocar a capa.")
        return self


class PostAuthor(BaseModel):
    id: UUID
    name: str
    avatar_url: str | None = None


class PostCover(BaseModel):
    url: str
    media_type: Literal["image", "gif", "video"]
    mime_type: CoverMimeType


class PostFeedItem(BaseModel):
    id: UUID
    slug: str
    title: str
    subtitle: str | None = None
    cover: PostCover
    author: PostAuthor
    published_at: datetime
    comment_count: int
    like_count: int


class PostFeedPage(BaseModel):
    items: list[PostFeedItem]
    next_cursor: str | None = None


class PostDetail(BaseModel):
    id: UUID
    slug: str
    title: str
    subtitle: str | None = None
    cover: PostCover
    author: PostAuthor
    published_at: datetime | None = None
    comment_count: int
    like_count: int
    content: str
    status: PostStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None


class MyPostItem(BaseModel):
    id: UUID
    slug: str
    title: str
    subtitle: str | None = None
    status: PostStatus
    cover: PostCover
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None = None


class MyPostPage(BaseModel):
    items: list[MyPostItem]
    next_cursor: str | None = None


class CommentCreateRequest(StrictModel):
    content: str = Field(min_length=1, max_length=2000)
    parent_id: UUID | None = None

    @model_validator(mode="after")
    def validate_content(self) -> "CommentCreateRequest":
        if not self.content.strip():
            raise ValueError("O comentário não pode ficar vazio.")
        return self


class CommentUpdateRequest(StrictModel):
    content: str = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def validate_content(self) -> "CommentUpdateRequest":
        if not self.content.strip():
            raise ValueError("O comentário não pode ficar vazio.")
        return self


class PostComment(BaseModel):
    id: UUID
    post_id: UUID
    author_id: UUID
    parent_id: UUID | None = None
    content: str | None = None
    is_deleted: bool
    created_at: datetime
    updated_at: datetime
    author: PostAuthor


class CommentPage(BaseModel):
    items: list[PostComment]
    next_cursor: str | None = None


class PostLikeResponse(BaseModel):
    liked: bool
    like_count: int
