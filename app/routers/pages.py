from typing import Annotated
from pathlib import Path

from fastapi import APIRouter, Request, Depends, Query, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, exists, join
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.monitor import MonitorModel, MonitorSubscriptionModel
from app.models.check import CheckModel
from app.database import get_async_db
from app.models.user import UserModel
from app.dependencies import get_current_user, check_auth, get_optional_user


TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=TEMPLATES_DIR)

router = APIRouter(
    tags=["HTML"]
)

@router.get(
    "/",
    response_class=HTMLResponse
)
async def get_html_header(
    incoming_request: Request,
    current_user: UserModel = Depends(check_auth),
    db: AsyncSession = Depends(get_async_db),
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    stmt = (
        select(MonitorModel, MonitorSubscriptionModel)
        .join(
            MonitorSubscriptionModel,
            MonitorModel.id == MonitorSubscriptionModel.monitor_id
        )
        .where(MonitorSubscriptionModel.user_id == current_user.id)
        .order_by(MonitorModel.id)
        .limit(limit)
    )

    result = await db.execute(stmt)
    monitor_rows = result.all()

    return templates.TemplateResponse(
        request=incoming_request,
        name="index.html",
        context={
            "title": "UptimeMonitor",
            "monitor_rows": monitor_rows,
            "username": current_user.username
        },
        
    )


@router.get(
    "/monitors/{monitor_id}/history",
    response_class=HTMLResponse
)
async def get_monitor_history(
    incoming_request: Request,
    monitor_id: int,
    current_user: UserModel = Depends(check_auth),
    db: AsyncSession = Depends(get_async_db),
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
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

    monitor = await db.scalar(
        select(MonitorModel)
        .where(MonitorModel.id == monitor_id)
        )

    stmt = (
        select(CheckModel)
        .where(
            CheckModel.monitor_id == monitor_id,

        )
        .order_by(CheckModel.checked_at.desc(), CheckModel.id.desc())
        .limit(limit)
    )

    result = await db.scalars(stmt)
    checks = result.all()

    return templates.TemplateResponse(
        request=incoming_request,
        name="history.html",
        context={
            "title": f"История проверок {monitor.url}",
            "checks": checks,
            "username": current_user.username
        }
    )


@router.get(
    "/auth/login",
    response_class=HTMLResponse
)
async def get_login_page(
    incoming_request: Request,
    current_user: UserModel | None = Depends(get_optional_user)
):
    if current_user is not None:
        return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse(
        request=incoming_request,
        name="login.html"
    )

@router.get(
    "/register",
    response_class=HTMLResponse
)
async def get_register_page(
    incoming_request: Request,
    current_user: UserModel | None = Depends(get_optional_user)
):
    if current_user is not None:
        return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse(
        request=incoming_request,
        name="register.html"
    )