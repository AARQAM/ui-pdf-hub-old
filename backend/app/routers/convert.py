"""Endpoint: gambar ke PDF, PDF ke JPG, Office ke PDF."""

from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool

from app.services import convert
from app.utils.files import (
    IMAGE_EXTENSIONS,
    OFFICE_EXTENSIONS,
    PDF_EXTENSIONS,
    Workspace,
    file_response,
    safe_stem,
    save_upload,
    save_uploads,
    zip_files,
)

router = APIRouter(tags=["Konversi"])


@router.post("/image-to-pdf", summary="Gabungkan gambar (JPG/PNG/...) menjadi PDF")
async def image_to_pdf(
    files: Annotated[list[UploadFile], File(description="Satu gambar = satu halaman, urut sesuai upload")],
    page_size: Annotated[Literal["A4", "LETTER", "LEGAL", "FIT"], Form()] = "A4",
    orientation: Annotated[Literal["auto", "portrait", "landscape"], Form()] = "auto",
    margin: Annotated[float, Form(ge=0, le=100, description="Margin dalam point")] = 20,
):
    with Workspace() as ws:
        images = await save_uploads(files, ws, IMAGE_EXTENSIONS)
        out = await run_in_threadpool(
            convert.images_to_pdf, images, ws.file("images.pdf"), page_size, orientation, margin
        )
        return file_response(out, f"{safe_stem(files[0].filename, 'gambar')}.pdf", ws)


@router.post("/pdf-to-jpg", summary="Ubah setiap halaman PDF menjadi JPG (hasil ZIP)")
async def pdf_to_jpg(
    file: Annotated[UploadFile, File()],
    dpi: Annotated[int, Form(ge=50, le=300)] = 150,
    pages: Annotated[str | None, Form(description="Kosong = semua halaman")] = None,
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        stem = safe_stem(file.filename)
        out_dir = ws.file("images")
        out_dir.mkdir()
        images = await run_in_threadpool(convert.pdf_to_jpg, src, out_dir, stem, dpi, pages)
        if len(images) == 1:
            return file_response(images[0], images[0].name, ws)
        archive = zip_files(images, ws.file("images.zip"))
        return file_response(archive, f"{stem}_jpg.zip", ws)


@router.post("/office-to-pdf", summary="Word/Excel/PowerPoint ke PDF (LibreOffice headless)")
async def office_to_pdf(file: Annotated[UploadFile, File(description=".docx .xlsx .pptx .doc .xls .ppt .odt dll")]):
    with Workspace() as ws:
        src = await save_upload(file, ws, OFFICE_EXTENSIONS)
        out = await convert.office_to_pdf(src, ws.path)
        return file_response(out, f"{safe_stem(file.filename)}.pdf", ws)
