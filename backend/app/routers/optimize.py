"""Endpoint: kompres, OCR, PDF/A, perbaiki PDF."""

from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile

from app.services import optimize
from app.utils.files import PDF_EXTENSIONS, Workspace, file_response, safe_stem, save_upload

router = APIRouter(tags=["Optimasi PDF"])


@router.post("/compress", summary="Kompres ukuran PDF (Ghostscript)")
async def compress(
    file: Annotated[UploadFile, File()],
    level: Annotated[Literal["low", "recommended", "extreme"], Form()] = "recommended",
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out, original, compressed = await optimize.compress_pdf(src, ws.file("compressed.pdf"), level)
        saved = round((1 - compressed / original) * 100, 1) if original else 0
        headers = {
            "X-Original-Size": str(original),
            "X-Compressed-Size": str(compressed),
            "X-Saved-Percent": str(saved),
        }
        return file_response(out, f"{safe_stem(file.filename)}_kompres.pdf", ws, headers)


@router.post("/ocr", summary="OCR PDF hasil scan agar teksnya bisa dicari/disalin (OCRmyPDF)")
async def ocr(
    file: Annotated[UploadFile, File()],
    language: Annotated[str, Form(description="Kode Tesseract, contoh: ind, eng, ind+eng")] = "ind+eng",
    force: Annotated[bool, Form(description="OCR ulang walau PDF sudah punya teks")] = False,
    deskew: Annotated[bool, Form(description="Luruskan halaman yang miring")] = False,
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out = await optimize.ocr_pdf(src, ws.file("ocr.pdf"), language, force, deskew)
        return file_response(out, f"{safe_stem(file.filename)}_ocr.pdf", ws)


@router.post("/pdfa", summary="Konversi PDF ke PDF/A (arsip)")
async def pdfa(
    file: Annotated[UploadFile, File()],
    part: Annotated[Literal["1", "2", "3"], Form(description="Versi PDF/A")] = "2",
):
    with Workspace() as ws:
        src = await save_upload(file, ws, PDF_EXTENSIONS)
        out = await optimize.convert_to_pdfa(src, ws.file("pdfa.pdf"), part)
        return file_response(out, f"{safe_stem(file.filename)}_pdfa.pdf", ws)


@router.post("/repair", summary="Perbaiki PDF rusak (pikepdf/qpdf, cadangan Ghostscript)")
async def repair(file: Annotated[UploadFile, File()]):
    with Workspace() as ws:
        # Validasi header %PDF dilewati karena file rusak bisa saja headernya hilang.
        src = await save_upload(file, ws, PDF_EXTENSIONS, validate_pdf=False)
        out = await optimize.repair_pdf(src, ws.file("repaired.pdf"))
        return file_response(out, f"{safe_stem(file.filename)}_diperbaiki.pdf", ws)
