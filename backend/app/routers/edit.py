"""Endpoint: nomor halaman, watermark, sensor, tanda tangan."""

import json
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool

from app.services import edit
from app.utils.errors import PDFHubError
from app.utils.files import IMAGE_EXTENSIONS, PDF_EXTENSIONS, Workspace, file_response, safe_stem, save_upload

router = APIRouter(tags=["Edit PDF"])

Position = Literal["bottom-center", "bottom-left", "bottom-right", "top-center", "top-left", "top-right"]


@router.post("/page-numbers", summary="Tambahkan nomor halaman")
async def page_numbers(
    file: Annotated[UploadFile, File()],
    position: Annotated[Position, Form()] = "bottom-center",
    format: Annotated[str, Form(description="Pakai {n} dan {total}, contoh: Halaman {n} dari {total}")] = "{n}",
    start: Annotated[int, Form(ge=0)] = 1,
    font_size: Annotated[float, Form(ge=6, le=48)] = 11,
    margin: Annotated[float, Form(ge=0, le=144)] = 28,
    color: Annotated[str, Form()] = "#000000",
    pages: Annotated[str | None, Form(description="Kosong = semua halaman")] = None,
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out = await run_in_threadpool(
            edit.add_page_numbers,
            src,
            ws.file("numbered.pdf"),
            position,
            format,
            start,
            font_size,
            margin,
            color,
            pages,
        )
        return file_response(out, f"{safe_stem(file.filename)}_bernomor.pdf", ws)


@router.post("/watermark", summary="Tambahkan watermark teks ATAU gambar")
async def watermark(
    file: Annotated[UploadFile, File()],
    text: Annotated[str | None, Form(description="Isi salah satu: text atau image")] = None,
    image: Annotated[UploadFile | None, File()] = None,
    font_size: Annotated[float, Form(ge=8, le=200)] = 48,
    opacity: Annotated[float, Form(gt=0, le=1)] = 0.25,
    angle: Annotated[float, Form(ge=-360, le=360)] = 45,
    color: Annotated[str, Form()] = "#808080",
    scale: Annotated[float, Form(gt=0, le=1, description="Ukuran gambar relatif halaman")] = 0.5,
    pages: Annotated[str | None, Form()] = None,
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out_path = ws.file("watermarked.pdf")
        if image is not None and image.filename:
            img = await save_upload(image, ws, IMAGE_EXTENSIONS, index=1)
            out = await run_in_threadpool(edit.add_image_watermark, src, out_path, img, opacity, scale, pages)
        elif text:
            out = await run_in_threadpool(
                edit.add_text_watermark, src, out_path, text, font_size, opacity, angle, color, pages
            )
        else:
            raise PDFHubError("Isi teks watermark atau unggah gambar watermark.")
        return file_response(out, f"{safe_stem(file.filename)}_watermark.pdf", ws)


@router.post("/redact", summary="Sensor permanen teks/area di PDF")
async def redact(
    file: Annotated[UploadFile, File()],
    terms: Annotated[str | None, Form(description="Kata yang disensor, satu per baris")] = None,
    areas: Annotated[
        str | None, Form(description='JSON: [{"page":1,"x":0.1,"y":0.1,"width":0.3,"height":0.05}]')
    ] = None,
    fill_color: Annotated[str, Form()] = "#000000",
):
    term_list = [t.strip() for t in (terms or "").splitlines() if t.strip()]
    try:
        area_list = json.loads(areas) if areas else []
        if not isinstance(area_list, list):
            raise ValueError
    except ValueError:
        raise PDFHubError("Parameter 'areas' harus berupa JSON list.")

    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out = await run_in_threadpool(edit.redact_pdf, src, ws.file("redacted.pdf"), term_list, area_list, fill_color)
        return file_response(out, f"{safe_stem(file.filename)}_disensor.pdf", ws)


@router.post("/sign", summary="Tempel gambar tanda tangan ke PDF")
async def sign(
    file: Annotated[UploadFile, File()],
    signature: Annotated[UploadFile, File(description="PNG/JPG tanda tangan")],
    page: Annotated[int, Form(ge=1)] = 1,
    x: Annotated[float, Form(ge=0, le=1, description="Posisi kiri, pecahan lebar halaman")] = 0.6,
    y: Annotated[float, Form(ge=0, le=1, description="Posisi atas, pecahan tinggi halaman")] = 0.8,
    width: Annotated[float, Form(gt=0, le=1, description="Lebar tanda tangan, pecahan lebar halaman")] = 0.25,
    remove_background: Annotated[bool, Form(description="Hapus latar putih dari foto tanda tangan")] = True,
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        img = await save_upload(signature, ws, IMAGE_EXTENSIONS, index=1)
        out = await run_in_threadpool(
            edit.add_signature, src, ws.file("signed.pdf"), img, page, x, y, width, remove_background
        )
        return file_response(out, f"{safe_stem(file.filename)}_ttd.pdf", ws)
