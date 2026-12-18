import asyncio
import contextlib
import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError
from .api import business, core, messaging
from .config import settings
from .i18n import AppError
from .services import jobs

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("kothakhata")


async def clock():
    while True:
        await asyncio.sleep(60)
        try:
            await asyncio.to_thread(jobs.tick)
        except Exception:
            log.exception("scheduler tick failed")


@contextlib.asynccontextmanager
async def lifespan(_):
    task = asyncio.create_task(clock())
    yield
    task.cancel()


app = FastAPI(title="KothaKhata API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


def fail(e: AppError):
    return JSONResponse({"code": e.code, "bn": e.text("bn"), "en": e.text("en")}, e.status)


@app.exception_handler(AppError)
async def on_app_error(_: Request, e: AppError):
    return fail(e)


@app.exception_handler(RequestValidationError)
async def on_invalid(_: Request, e: RequestValidationError):
    return fail(AppError("invalid", field=", ".join(str(x["loc"][-1]) for x in e.errors())))


@app.exception_handler(IntegrityError)
async def on_integrity(_: Request, e: IntegrityError):
    if getattr(e.orig, "sqlstate", "") == "23505":
        return fail(AppError("duplicate", 409))
    log.error("integrity error: %s", getattr(e.orig, "sqlstate", "?"))
    return fail(AppError("invalid", field="data"))


@app.exception_handler(DataError)
async def on_data(_: Request, e: DataError):
    return fail(AppError("invalid", field="data"))


for r in (core.router, business.router, messaging.router):
    app.include_router(r, prefix="/api/v1")


@app.get("/health")
def health():
    return {"ok": True, "whatsapp_mode": settings.whatsapp_mode}
