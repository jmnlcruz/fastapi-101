import logging
from enum import Enum
from typing import Annotated

import sqlalchemy
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi import HTTPException as HttpErrorException

from fastApiBasics.database import comment_table, database, like_table, post_table
from fastApiBasics.models.post import (
    Comment,
    CommentIn,
    PostLike,
    PostLikeIn,
    UserPost,
    UserPostIn,
    UserPostWithComments,
    UserPostWithLikes,
)
from fastApiBasics.models.user import User
from fastApiBasics.security import get_current_user
from fastApiBasics.tasks import generate_and_add_to_post

router = APIRouter()

logger = logging.getLogger(__name__)

# post_table = {}

# comment_table = {}

select_post_and_likes = (
    sqlalchemy.select(post_table, sqlalchemy.func.count(like_table.c.id).label("likes"))
    .outerjoin(like_table, like_table.c.post_id == post_table.c.id)
    .group_by(post_table.c.id)
)


async def find_post_with_likes_by_id(post_id: int):
    logger.info(f"Finding post with likes by id: {post_id}")
    query = select_post_and_likes.where(post_table.c.id == post_id)
    logger.debug(f"Executing query to find post with likes by id:{query}")
    return await database.fetch_one(query)


async def find_post_by_id(post_id: int) -> UserPost | None:
    logger.info(f"Finding post by id: {post_id}")
    query = post_table.select().where(post_table.c.id == post_id)
    # return post_table.get(post_id)
    logger.debug(f"Executing query to find post by id:{query}")
    return await database.fetch_one(query)


@router.post("/post", response_model=UserPost, status_code=201)
async def create_post(
    post: UserPostIn,
    current_user: Annotated[User, Depends(get_current_user)],
    background_tasks: BackgroundTasks,
    request: Request,
    prompt: str | None = None,
):
    logger.info(f"Creating post with data: {post.model_dump()}")
    # Previous to dependency injection, we had to manually fetch the current user using the token.
    # current_user: User = await get_current_user(token)
    data = post.model_dump()
    data["user_id"] = current_user.id
    query = post_table.insert().values(**data)
    logger.debug(f"Executing query to create post: {query}")
    last_record_id = await database.execute(query)
    user_post = UserPost(id=last_record_id, **data)
    # post_table[user_post.id] = user_post

    if prompt:
        background_tasks.add_task(
            generate_and_add_to_post,
            current_user["email"],
            last_record_id,
            request.url_for("get_post_with_comments", post_id=last_record_id),
            database,
            prompt,
        )
    return user_post


class PostSorting(str, Enum):
    LIKES_DESC = "likes_desc"
    NEWEST_DESC = "newest_desc"
    OLDEST_ASC = "oldest_asc"


@router.get("/post", response_model=list[UserPostWithLikes])
async def get_posts(sorting: PostSorting = PostSorting.NEWEST_DESC):
    logger.info("Fetching all posts")

    if sorting == PostSorting.LIKES_DESC:
        query = select_post_and_likes.order_by(sqlalchemy.desc("likes"))
    elif sorting == PostSorting.NEWEST_DESC:
        query = select_post_and_likes.order_by(post_table.c.id.desc())
    elif sorting == PostSorting.OLDEST_ASC:
        query = select_post_and_likes.order_by(post_table.c.id.asc())
    else:
        query = select_post_and_likes

    logger.debug("Executing query to fetch all posts with likes: %s", query)

    return await database.fetch_all(query)


@router.post("/comment", response_model=Comment, status_code=201)
async def create_comment(
    comment: CommentIn, current_user: Annotated[User, Depends(get_current_user)]
):
    logger.info(f"Creating comment with data: {comment.model_dump()}")

    post = await find_post_by_id(comment.post_id)
    if not post:
        raise HttpErrorException(status_code=404, detail="Post not found")

    # last_record_id = len(comment_table) if comment_table else 0
    data = comment.model_dump()
    data["user_id"] = current_user.id
    query = comment_table.insert().values(**data)
    logger.debug(f"Executing query to create comment: {query}")
    last_record_id = await database.execute(query)
    user_comment = Comment(id=last_record_id, **data)
    # comment_table[user_comment.id] = user_comment
    return user_comment


@router.get("/post/{post_id}/comment", response_model=list[Comment])
async def get_comments_on_post(post_id: int):
    logger.info(f"Fetching comments for post with id: {post_id}")
    post = await find_post_by_id(post_id)
    if not post:
        raise HttpErrorException(status_code=404, detail="Post not found")

    query = comment_table.select().where(comment_table.c.post_id == post_id)
    logger.debug(f"Executing query to fetch comments for post with id:{query}")
    comments = await database.fetch_all(query)

    # comments = [comment for comment in comment_table.values() if comment.post_id == post_id]
    return comments


@router.get("/post/{post_id}", response_model=UserPostWithComments)
async def get_post_with_comments(post_id: int):
    logger.info(f"Fetching post with id: {post_id}")
    post = await find_post_with_likes_by_id(post_id)
    if not post:
        raise HttpErrorException(status_code=404, detail="Post not found")

    # return UserPostWithComments(**post.dict(), comments=comments)
    return {
        "post": post,
        "comments": await get_comments_on_post(post_id),
    }


@router.post("/like", response_model=PostLike, status_code=201)
async def like_post(like: PostLikeIn, current_user: Annotated[User, Depends(get_current_user)]):
    logger.info(f"Liking post with data: {like.model_dump()}")

    post = await find_post_by_id(like.post_id)
    if not post:
        raise HttpErrorException(status_code=404, detail="Post not found")

    data = like.model_dump()
    data["user_id"] = current_user.id
    query = like_table.insert().values(**data)
    logger.debug(f"Executing query to like post: {query}")

    last_record_id = await database.execute(query)
    user_like = PostLike(id=last_record_id, **data)
    return user_like
