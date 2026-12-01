from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Response, Depends, Query, status
from sqlalchemy import select, func, exists
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_db
from app.models.monitor import MonitorModel, MonitorSubscriptionModel
from app.models.user import UserModel
from app.schemas.pagination import PaginatedResponse
from app.schemas.monitor import Monitor, MonitorCreate
from app.dependencies import get_current_user

router = APIRouter(
    prefix="/monitors",
    tags=["monitors"],
)


# GET ALL MONITORS
@router.get(
    "",
    response_model=PaginatedResponse[Monitor],
)
async def get_monitors(
    db: AsyncSession = Depends(get_async_db),
    current_user: UserModel = Depends(get_current_user),
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0
):
    subscribed_monitor_ids = (
        select(MonitorSubscriptionModel.monitor_id)
        .where(MonitorSubscriptionModel.user_id == current_user.id)
    )

    count_statement = (
        select(func.count())
        .select_from(MonitorModel)
        .where(
            MonitorModel.id.in_(
                subscribed_monitor_ids
            )
        )
    )
    total = await db.scalar(count_statement) 

    statement = (
        select(MonitorModel)
        .order_by(MonitorModel.id)
        .where(MonitorModel.id.in_(subscribed_monitor_ids))
        .limit(limit)
        .offset(offset)
    )
    result = await db.scalars(statement)
    monitors = result.all()

    return {
        "items": monitors,
        "total": total,
        "limit": limit,
        "offset": offset
    }


# GET ONE MONITOR VIA ID
@router.get(
    "/{monitor_id}",
    response_model=Monitor,
)
async def get_monitor(
    monitor_id: int,
    db: AsyncSession = Depends(get_async_db),
    current_user: UserModel = Depends(get_current_user)
):
    stmt = (
        select(MonitorModel)
        .where(
            MonitorModel.id == monitor_id,
            MonitorModel.id.in_(
                select(MonitorSubscriptionModel.monitor_id)
                .where(MonitorSubscriptionModel.user_id == current_user.id)
            )
        )
    )
    monitor = await db.scalar(stmt)

    if monitor is None:
        raise HTTPException(
            status_code=404,
            detail="Monitor not found",
        )

    return monitor


# CREATE MONITOR
@router.post(
    "",
    response_model=Monitor,
    status_code=201,
)
async def create_monitor(
    monitor_data: MonitorCreate,
    response: Response,
    db: AsyncSession = Depends(get_async_db),
    current_user: UserModel = Depends(get_current_user)
) -> MonitorModel:
    statement = select(MonitorModel).where(MonitorModel.url == str(monitor_data.url))
    existing_monitor = await db.scalar(statement)
    if existing_monitor is None:
        new_monitor = MonitorModel(
            url=str(monitor_data.url),
            created_at=datetime.now(timezone.utc),
        )

        db.add(new_monitor)
        await db.flush()
        
        new_sub = MonitorSubscriptionModel(
            user_id=current_user.id,
            monitor_id=new_monitor.id,
            created_at=new_monitor.created_at
        )

        db.add(new_sub)

        await db.commit()
        await db.refresh(new_monitor)

        return new_monitor

    else:
        stmt = (
            select(MonitorSubscriptionModel)
            .where(
                MonitorSubscriptionModel.monitor_id == existing_monitor.id,
                MonitorSubscriptionModel.user_id == current_user.id
            )
        )
        existing_sub = await db.scalar(stmt)

        if existing_sub is not None:
            response.status_code = 200
            return existing_monitor

        if existing_sub is None:
            new_sub = MonitorSubscriptionModel(
                user_id=current_user.id,
                monitor_id=existing_monitor.id,
                created_at=datetime.now(timezone.utc)
            )

            db.add(new_sub)
            await db.commit()

    return existing_monitor


# DELETE MONITOR
@router.delete(
    "/{monitor_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_monitor(
    monitor_id: int,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    stmt = (
        select(MonitorSubscriptionModel)
        .where(
            MonitorSubscriptionModel.monitor_id == monitor_id,
            MonitorSubscriptionModel.user_id == current_user.id)
    )

    subscription = await db.scalar(stmt)

    if subscription is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found"
        )
    

    await db.delete(subscription)
    await db.commit()


@router.post(
    "/{monitor_id}/pause",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def pause_monitor(
    monitor_id: int,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    stmt = (
        select(MonitorSubscriptionModel)
        .where(
            MonitorSubscriptionModel.monitor_id == monitor_id,
            MonitorSubscriptionModel.user_id == current_user.id)
    )

    subscription = await db.scalar(stmt)

    if subscription is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found"
        )

    subscription.is_active = False

    await db.commit()


@router.post(
    "/{monitor_id}/resume",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def resume_monitor(
    monitor_id: int,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)):
    stmt = (
        select(MonitorSubscriptionModel)
        .where(
            MonitorSubscriptionModel.monitor_id == monitor_id,
            MonitorSubscriptionModel.user_id == current_user.id)
    )
    
    subscription = await db.scalar(stmt)

    if subscription is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found"
        )

    subscription.is_active = True

    await db.commit()

