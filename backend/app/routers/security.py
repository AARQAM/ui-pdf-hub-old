"""Endpoint: kunci dan buka kunci PDF."""

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool

from app.services import security
from app.utils.files import PDF_EXTENSIONS, Workspace, file_response, safe_stem, save_upload

router = APIRouter(tags=["Keamanan PDF"])


@router.post("/protect", summary="Kunci PDF dengan password (AES-256)")
async def protect(
    file: Annotated[UploadFile, File()],
    password: Annotated[str, Form(min_length=4)],
    owner_password: Annotated[str | None, Form(description="Opsional, untuk mengubah izin")] = None,
    allow_print: Annotated[bool, Form()] = True,
    allow_copy: Annotated[bool, Form()] = False,
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out = await run_in_threadpool(
            security.protect_pdf, src, ws.file("protected.pdf"), password, owner_password, allow_print, allow_copy
        )
        return file_response(out, f"{safe_stem(file.filename)}_terkunci.pdf", ws)


@router.post("/unlock", summary="Buka kunci PDF (harus tahu password-nya)")
async def unlock(
    file: Annotated[UploadFile, File()],
    password: Annotated[str, Form()],
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out = await run_in_threadpool(security.unlock_pdf, src, ws.file("unlocked.pdf"), password)
        return file_response(out, f"{safe_stem(file.filename)}_terbuka.pdf", ws)
