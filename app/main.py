from contextlib import asynccontextmanager
import os

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse

from app.scheduler import create_scheduler
from app.routers.monitors import router as monitors_router
from app.routers.checks import router as check_router
from app.routers.batch_checks import router as batch_check_router
from app.routers.service import router as service_router
from app.routers.pages import router as pages_router
from app.routers.users import router as user_router
from app.routers.auth import router as auth_router

from app.exceptions import NotAuthenticatedException


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = create_scheduler()
    scheduler.start()

    try:
        yield
    finally:
        scheduler.shutdown()

enable_api_docs = os.getenv("ENABLE_API_DOCS", "false").strip().lower() == "true"

docs_url, redoc_url, openapi_url = (
    ("/docs", "/redoc", "/openapi.json")
    if enable_api_docs
    else (None, None, None)
)

app = FastAPI(
    lifespan=lifespan,
    docs_url=docs_url,
    redoc_url=redoc_url,
    openapi_url=openapi_url
)

@app.exception_handler(NotAuthenticatedException)
async def redirect_to_login(
    request: Request, exc: NotAuthenticatedException
):
    return RedirectResponse(
        url="/auth/login",
        status_code=303
    )

app.include_router(monitors_router)
app.include_router(check_router)
app.include_router(batch_check_router)
app.include_router(service_router)
app.include_router(pages_router)
app.include_router(user_router)
app.include_router(auth_router)