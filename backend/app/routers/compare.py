"""Endpoint: bandingkan teks dua PDF."""

from typing import Annotated

from fastapi import APIRouter, File, UploadFile
from starlette.concurrency import run_in_threadpool

from app.services.compare import compare_pdfs
from app.utils.files import PDF_EXTENSIONS, Workspace, save_upload

router = APIRouter(tags=["Bandingkan PDF"])


@router.post("/compare", summary="Bandingkan teks dua PDF (hasil JSON)")
async def compare(
    file_a: Annotated[UploadFile, File(description="PDF versi lama")],
    file_b: Annotated[UploadFile, File(description="PDF versi baru")],
):
    ws = Workspace()
    try:
        a = await save_upload(file_a, ws, PDF_EXTENSIONS, index=0)
        b = await save_upload(file_b, ws, PDF_EXTENSIONS, index=1)
        result = await run_in_threadpool(compare_pdfs, a, b)
        return {"file_a": file_a.filename, "file_b": file_b.filename, **result}
    finally:
        ws.cleanup()
