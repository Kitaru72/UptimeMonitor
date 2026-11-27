from datetime import datetime, timezone
from starlette.concurrency import run_in_threadpool

from fastapi import APIRouter, Depends, status, HTTPException

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.database import get_async_db
from app.schemas.user import UserCreate, User
from app.models.user import UserModel
from app.services.passwords import hash_password


router = APIRouter(
    prefix="/users",
    tags=["users"]
)


@router.post(
    "",
    response_model=User,
    status_code=status.HTTP_201_CREATED
)
async def create_user(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_async_db)
):
    stmt =  select(UserModel).where(UserModel.username == user_data.username)
    existing_user = await db.scalar(stmt)
    if existing_user is None:
        hashed_password = await run_in_threadpool(
            hash_password,
            user_data.password
        )

        new_user = UserModel(
            username=user_data.username,
            password_hash=hashed_password,
            created_at=datetime.now(timezone.utc)
        )

        db.add(new_user)

        try:
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()

            pg_error = exc.orig.__cause__

            if (
                getattr(pg_error, "sqlstate", None) == "23505"
                and getattr(pg_error, "constraint_name", None) == "users_username_key"
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This username is already taken"
                ) from exc
            raise

        await db.refresh(new_user)

        return new_user

    else:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This username is already taken"
        )
