"""Endpoint pendukung: status server, daftar fitur, info PDF."""

from typing import Annotated

import pymupdf
from fastapi import APIRouter, File, UploadFile
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.services.common import LOCKED_MESSAGE
from app.utils.files import PDF_EXTENSIONS, Workspace, save_upload
from app.utils.runner import find_tool

router = APIRouter(tags=["Info"])

FEATURES = [
    {"id": "merge", "name": "Gabung PDF", "endpoint": "/api/merge", "accept": ".pdf", "multiple": True},
    {"id": "split", "name": "Pisah PDF", "endpoint": "/api/split", "accept": ".pdf", "multiple": False},
    {"id": "organize", "name": "Atur Halaman", "endpoint": "/api/organize", "accept": ".pdf", "multiple": False},
    {"id": "rotate", "name": "Putar PDF", "endpoint": "/api/rotate", "accept": ".pdf", "multiple": False},
    {"id": "crop", "name": "Crop PDF", "endpoint": "/api/crop", "accept": ".pdf", "multiple": False},
    {"id": "compress", "name": "Kompres PDF", "endpoint": "/api/compress", "accept": ".pdf", "multiple": False},
    {
        "id": "image-to-pdf",
        "name": "Gambar ke PDF",
        "endpoint": "/api/image-to-pdf",
        "accept": "image/*",
        "multiple": True,
    },
    {"id": "pdf-to-jpg", "name": "PDF ke JPG", "endpoint": "/api/pdf-to-jpg", "accept": ".pdf", "multiple": False},
    {
        "id": "page-numbers",
        "name": "Nomor Halaman",
        "endpoint": "/api/page-numbers",
        "accept": ".pdf",
        "multiple": False,
    },
    {"id": "watermark", "name": "Watermark", "endpoint": "/api/watermark", "accept": ".pdf", "multiple": False},
    {"id": "protect", "name": "Kunci PDF", "endpoint": "/api/protect", "accept": ".pdf", "multiple": False},
    {"id": "unlock", "name": "Buka Kunci PDF", "endpoint": "/api/unlock", "accept": ".pdf", "multiple": False},
    {"id": "redact", "name": "Sensor PDF", "endpoint": "/api/redact", "accept": ".pdf", "multiple": False},
    {"id": "ocr", "name": "OCR PDF", "endpoint": "/api/ocr", "accept": ".pdf", "multiple": False},
    {
        "id": "office-to-pdf",
        "name": "Office ke PDF",
        "endpoint": "/api/office-to-pdf",
        "accept": ".doc,.docx,.xls,.xlsx,.ppt,.pptx,.odt,.ods,.odp,.rtf,.txt,.csv",
        "multiple": False,
    },
    {"id": "sign", "name": "Tanda Tangan", "endpoint": "/api/sign", "accept": ".pdf", "multiple": False},
    {"id": "repair", "name": "Perbaiki PDF", "endpoint": "/api/repair", "accept": ".pdf", "multiple": False},
    {"id": "pdfa", "name": "PDF ke PDF/A", "endpoint": "/api/pdfa", "accept": ".pdf", "multiple": False},
    {"id": "compare", "name": "Bandingkan PDF", "endpoint": "/api/compare", "accept": ".pdf", "multiple": True},
]


@router.get("/health", summary="Cek server hidup + program eksternal yang tersedia")
async def health():
    tools = {
        "libreoffice": bool(find_tool("soffice", "libreoffice")),
        "ocrmypdf": bool(find_tool("ocrmypdf")),
        "tesseract": bool(find_tool("tesseract")),
        "ghostscript": bool(find_tool("gs", "gswin64c")),
        "qpdf": bool(find_tool("qpdf")),
    }
    return {"status": "ok", "version": settings.version, "tools": tools}


@router.get("/features", summary="Daftar fitur untuk ditampilkan di frontend")
async def features():
    return {"max_upload_mb": settings.max_upload_mb, "max_files": settings.max_files, "features": FEATURES}


def _pdf_info(path) -> dict:
    doc = pymupdf.open(path)
    try:
        if doc.needs_pass:
            return {"encrypted": True, "pages": None, "message": LOCKED_MESSAGE}
        first = doc[0].rect if doc.page_count else None
        return {
            "encrypted": doc.is_encrypted,
            "pages": doc.page_count,
            "has_text": any(page.get_text("text").strip() for page in doc),
            "first_page_size_pt": [round(first.width, 1), round(first.height, 1)] if first else None,
            "metadata": {k: v for k, v in (doc.metadata or {}).items() if v},
        }
    finally:
        doc.close()


@router.post("/info", summary="Info PDF: jumlah halaman, terkunci atau tidak, ada teks atau tidak")
async def info(file: Annotated[UploadFile, File()]):
    ws = Workspace()
    try:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        return {"filename": file.filename, "size": src.stat().st_size, **await run_in_threadpool(_pdf_info, src)}
    finally:
        ws.cleanup()
