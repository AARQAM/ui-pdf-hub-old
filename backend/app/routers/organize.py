"""Endpoint: gabung, pisah, atur halaman, putar, crop."""

from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool

from app.services import organize
from app.utils.files import PDF_EXTENSIONS, Workspace, file_response, safe_stem, save_upload, save_uploads, zip_files

router = APIRouter(tags=["Atur PDF"])


@router.post("/merge", summary="Gabung beberapa PDF menjadi satu")
async def merge(files: Annotated[list[UploadFile], File(description="Minimal 2 PDF, urutan = urutan upload")]):
    with Workspace() as ws:
        inputs = await save_uploads(files, ws, PDF_EXTENSIONS)
        out = await run_in_threadpool(organize.merge_pdfs, inputs, ws.file("merged.pdf"))
        return file_response(out, f"{safe_stem(files[0].filename)}_gabung.pdf", ws)


@router.post("/split", summary="Pisah PDF menjadi beberapa file (hasil ZIP)")
async def split(
    file: Annotated[UploadFile, File()],
    mode: Annotated[Literal["ranges", "every", "extract"], Form()] = "every",
    ranges: Annotated[str | None, Form(description="Untuk mode ranges/extract, contoh: 1-3,4-6")] = None,
    every: Annotated[int, Form(description="Untuk mode every: pecah setiap N halaman")] = 1,
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        stem = safe_stem(file.filename)
        out_dir = ws.file("parts")
        out_dir.mkdir()
        parts = await run_in_threadpool(organize.split_pdf, src, out_dir, stem, mode, ranges, every)
        if len(parts) == 1:  # cuma satu hasil, tidak perlu ZIP
            return file_response(parts[0], parts[0].name, ws)
        archive = zip_files(parts, ws.file("split.zip"))
        return file_response(archive, f"{stem}_pisah.zip", ws)


@router.post("/organize", summary="Susun ulang / hapus / gandakan halaman")
async def organize_pages(
    file: Annotated[UploadFile, File()],
    order: Annotated[str, Form(description="Urutan baru, contoh: 3,1,2,5-7. Halaman yang tidak disebut dihapus")],
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out = await run_in_threadpool(organize.organize_pdf, src, ws.file("organized.pdf"), order)
        return file_response(out, f"{safe_stem(file.filename)}_diatur.pdf", ws)


@router.post("/rotate", summary="Putar halaman PDF")
async def rotate(
    file: Annotated[UploadFile, File()],
    angle: Annotated[int, Form(description="90, 180, atau 270 (searah jarum jam)")] = 90,
    pages: Annotated[str | None, Form(description="Kosong = semua, contoh: 1,3-5")] = None,
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out = await run_in_threadpool(organize.rotate_pdf, src, ws.file("rotated.pdf"), angle, pages)
        return file_response(out, f"{safe_stem(file.filename)}_putar.pdf", ws)


@router.post("/crop", summary="Crop halaman PDF (koordinat pecahan 0..1 dari kiri-atas)")
async def crop(
    file: Annotated[UploadFile, File()],
    x: Annotated[float, Form(ge=0, le=1)],
    y: Annotated[float, Form(ge=0, le=1)],
    width: Annotated[float, Form(gt=0, le=1)],
    height: Annotated[float, Form(gt=0, le=1)],
    pages: Annotated[str | None, Form()] = None,
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out = await run_in_threadpool(organize.crop_pdf, src, ws.file("cropped.pdf"), x, y, width, height, pages)
        return file_response(out, f"{safe_stem(file.filename)}_crop.pdf", ws)
