from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Depends, Query, status

from sqlalchemy import select, func, exists
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_db
from app.models.check import CheckModel
from app.models.monitor import MonitorModel, MonitorSubscriptionModel
from app.models.user import UserModel
from app.schemas.check import Check
from app.schemas.pagination import PaginatedResponse
from app.services.checker import check_url
from app.dependencies import get_current_user


router = APIRouter(
    prefix="/monitors/{monitor_id}/checks",
    tags=["checks"],
)


@router.get(
    "",
    response_model=PaginatedResponse[Check],
)
async def get_checks(
    monitor_id: int,
    db: AsyncSession = Depends(get_async_db),
    current_user: UserModel = Depends(get_current_user),
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0
):
    stmt = (
        select(MonitorModel)
        .where(
            MonitorModel.id == monitor_id,
            exists().where(
                MonitorSubscriptionModel.monitor_id == MonitorModel.id,
                MonitorSubscriptionModel.user_id == current_user.id
            )
        )
    )

    monitor = await db.scalar(stmt)
    if monitor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found"
        )

    count_statement = select(func.count()).select_from(CheckModel).where(CheckModel.monitor_id == monitor_id)
    total = await db.scalar(count_statement)

    statement = (
        select(CheckModel)
        .where(CheckModel.monitor_id == monitor_id)
        .order_by(CheckModel.checked_at.desc(), CheckModel.id.desc())
        .limit(limit)
        .offset(offset)
    )
    result = await db.scalars(statement)
    checks = result.all()

    return {
        "items": checks,
        "total": total,
        "limit": limit,
        "offset": offset
    }


@router.post(
    "",
    response_model=Check,
    status_code=status.HTTP_201_CREATED,
)
async def create_check(
    monitor_id: int,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    stmt = (
        select(MonitorModel)
        .where(
            MonitorModel.id == monitor_id,
            exists().where(
                MonitorSubscriptionModel.monitor_id == MonitorModel.id,
                MonitorSubscriptionModel.user_id == current_user.id
            )
        )
    )
    
    monitor = await db.scalar(stmt)

    if monitor is None:
        raise HTTPException(
            status_code=404,
            detail="Monitor not found",
        )

    check_result = await check_url(monitor.url)

    new_check = CheckModel(
        monitor_id=monitor_id,
        status=check_result["status"],
        http_status_code=check_result["http_status_code"],
        error_type=check_result["error_type"],
        duration_ms=check_result["duration_ms"],
        checked_at=datetime.now(timezone.utc),
    )

    monitor.last_checked_at = new_check.checked_at

    db.add(new_check)
    await db.commit()
    await db.refresh(new_check)

    return new_check
