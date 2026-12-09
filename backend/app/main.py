"""Titik masuk aplikasi FastAPI UI PDF Hub.

Jalankan lokal:   uvicorn app.main:app --reload
Dokumentasi API:  http://localhost:8000/docs  (Swagger UI otomatis)
"""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.routers import info, organize, convert, edit, security, optimize, compare
from app.utils.errors import PDFHubError
from app.utils.files import cleanup_old_workspaces

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("uipdfhub")


async def janitor() -> None:
    """Tugas latar belakang: tiap 5 menit hapus folder sementara yang tertinggal."""
    while True:
        removed = cleanup_old_workspaces(settings.tmp_max_age_minutes)
        if removed:
            logger.info("Janitor menghapus %d folder sementara lama", removed)
        await asyncio.sleep(300)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Kode sebelum `yield` jalan saat server start, sesudahnya saat server berhenti.
    settings.tmp_dir.mkdir(parents=True, exist_ok=True)
    task = asyncio.create_task(janitor())
    logger.info("UI PDF Hub API siap. CORS origins: %s", settings.cors_origins)
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="Backend UI PDF Hub: alat PDF untuk mahasiswa UI.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    # Supaya JavaScript di browser bisa membaca nama file & info kompres.
    expose_headers=["Content-Disposition", "X-Original-Size", "X-Compressed-Size", "X-Saved-Percent"],
)


@app.exception_handler(PDFHubError)
async def pdfhub_error_handler(request: Request, exc: PDFHubError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    # Ubah error validasi bawaan FastAPI jadi satu kalimat yang mudah ditampilkan frontend.
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(p) for p in first.get("loc", []) if p not in ("body", "query"))
    message = f"Input '{field}' tidak valid: {first.get('msg', 'periksa kembali isian')}"
    return JSONResponse(status_code=422, content={"detail": message, "errors": jsonable_encoder(exc.errors())})


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    logger.exception("Error tak terduga di %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Terjadi kesalahan di server. Coba lagi."})


@app.get("/", include_in_schema=False)
async def root():
    return {"name": settings.app_name, "docs": "/docs", "health": "/api/health"}


# Setiap milestone menambah satu router baru ke tuple ini.
for module in (info, organize, convert, edit, security, optimize, compare):
    app.include_router(module.router, prefix="/api")