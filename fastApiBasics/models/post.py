from pydantic import BaseModel


class UserPostIn(BaseModel):
    body: str


class UserPost(UserPostIn):
    id: int
    user_id: int
    image_url: str | None = None

    # Pydantic deals with converting ORM objects to Python objects
    # import ConfigDict from pydantic if using the new style
    # model_config = ConfigDict(from_attributes=True)
    class DictConfig:
        from_attributes = True


class PostLikeIn(BaseModel):
    post_id: int


class PostLike(PostLikeIn):
    id: int
    user_id: int

    # Pydantic deals with converting ORM objects to Python objects
    class DictConfig:
        from_attributes = True


class UserPostWithLikes(UserPost):
    likes: int

    # Pydantic deals with converting ORM objects to Python objects
    class DictConfig:
        from_attributes = True


class CommentIn(BaseModel):
    body: str
    post_id: int


class Comment(CommentIn):
    id: int
    user_id: int

    # Pydantic deals with converting ORM objects to Python objects
    class DictConfig:
        from_attributes = True


class UserPostWithComments(BaseModel):
    post: UserPostWithLikes
    comments: list[Comment]
