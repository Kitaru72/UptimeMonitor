from starlette.concurrency import run_in_threadpool
import secrets
import os
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from fastapi import APIRouter, status, Depends, HTTPException, Response, Cookie

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError

from app.schemas.user import UserLogin, User
from app.models.user import UserModel
from app.models.session import SessionModel
from app.database import get_async_db
from app.services.passwords import verify_password
from app.dependencies import get_current_user


raw_cookie_secure_value = os.getenv("SESSION_COOKIE_SECURE", "true")
normalize_cookie_secure_value = raw_cookie_secure_value.strip().lower()

if normalize_cookie_secure_value not in {"true", "false"}:
    raise ValueError("SESSION_COOKIE_SECURE должен быть true или false")

SESSION_COOKIE_SECURE = normalize_cookie_secure_value == "true"


HOURS = int(os.getenv("TOKEN_EXPIRE_HOURS", 48))
if HOURS <=0:
        raise ValueError("TOKEN_EXPIRE_HOURS должен быть положительным целым числом")
TOKEN_EXPIRE_DELTA = timedelta(hours=HOURS)


router = APIRouter(
    prefix="/auth",
    tags=["auth"]
)


@router.post(
    "/login",
    status_code=status.HTTP_200_OK
)
async def user_auth(
    user_data: UserLogin,
    response: Response,
    db: AsyncSession = Depends(get_async_db)
):  
    stmt = (
        select(UserModel)
        .where(UserModel.username == user_data.username)
    )

    existing_user = await db.scalar(stmt)
    if existing_user is None:
        raise HTTPException(
            detail="Invalid credentials",
            status_code=status.HTTP_401_UNAUTHORIZED
        )

    is_valid_password = await run_in_threadpool(
        verify_password,
        user_data.password,
        existing_user.password_hash
    )
    if is_valid_password:
        token = secrets.token_urlsafe(32)
        token_hash = sha256(token.encode("utf-8")).hexdigest()

        login_session = SessionModel(
            user_id=existing_user.id,
            token_hash=token_hash,
            token_expires_at=datetime.now(timezone.utc) + TOKEN_EXPIRE_DELTA
        )

        db.add(login_session)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise

        response.set_cookie(
            key="session",
            value=token,
            httponly=True,
            samesite="lax",
            path="/",
            max_age=int(TOKEN_EXPIRE_DELTA.total_seconds()),
            secure=SESSION_COOKIE_SECURE
        )
        return {"message": "Credentials verified"}
    
    raise HTTPException(
        detail="Invalid credentials",
        status_code=status.HTTP_401_UNAUTHORIZED
    )


@router.get(
    "/me",
    status_code=status.HTTP_200_OK,
    response_model=User
)
async def get_me(
    user: UserModel = Depends(get_current_user)
):
    return user


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT
)
async def user_logout(
    response: Response,
    session: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_async_db)
):
    if session is None:
        raise HTTPException(
            detail="Invalid session",
            status_code=status.HTTP_401_UNAUTHORIZED
        )
    session_token_hash = sha256(session.encode("utf-8")).hexdigest()

    stmt = (
        delete(SessionModel)
        .where(SessionModel.token_hash == session_token_hash)
    )
    result = await db.execute(stmt)

    if result.rowcount == 0:
        raise HTTPException(
            detail="Session not found",
            status_code=status.HTTP_401_UNAUTHORIZED
        )

    await db.commit()

    response.delete_cookie(
        key="session",
        path="/",
        secure=SESSION_COOKIE_SECURE
    )
