from fastapi import APIRouter, Depends

from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_db
from app.schemas.check import Check
from app.services.batch_checker import run_active_monitors_checks
from app.dependencies import get_current_user
from app.models.user import UserModel

router = APIRouter(prefix="/checks", tags=["checks"])


@router.post("/run", response_model=list[Check])
async def run_checks(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    return await run_active_monitors_checks(db, current_user.id)
