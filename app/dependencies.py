from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from hashlib import sha256
from datetime import datetime, timezone
from app.models.user import UserModel
from app.models.session import SessionModel
from fastapi import Depends, Cookie, HTTPException, status
from app.database import get_async_db
from app.exceptions import NotAuthenticatedException


async def get_current_user(
    session: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_async_db),
) -> UserModel:
    if session is None:
        raise HTTPException(
            detail="Invalid session",
            status_code=status.HTTP_401_UNAUTHORIZED
        )
    
    token_hash = sha256(session.encode("utf-8")).hexdigest()
    stmt = (
        select(SessionModel)
        .where(SessionModel.token_hash == token_hash)
    )
    login_session = await db.scalar(stmt)
    if login_session is None:
        raise HTTPException(
            detail="Invalid session",
            status_code=status.HTTP_401_UNAUTHORIZED
        )

    if login_session.token_expires_at <= datetime.now(timezone.utc):
        raise HTTPException(
            detail="Invalid session",
            status_code=status.HTTP_401_UNAUTHORIZED
        )

    user = await db.get(UserModel, login_session.user_id)

    if user is None:
        raise HTTPException(
            detail="Invalid session",
            status_code=status.HTTP_401_UNAUTHORIZED
        )

    return user


async def check_auth(
        session: str | None = Cookie(default=None),
        db: AsyncSession = Depends(get_async_db)
):
    try:
        return await get_current_user(session=session, db=db)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            raise NotAuthenticatedException() from exc
        raise


async def get_optional_user(
    session: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_async_db)
) -> UserModel | None:
    try:
        return await get_current_user(session=session, db=db)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            return None
        raise