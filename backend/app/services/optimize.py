"""Kompres (Ghostscript), OCR & PDF/A (OCRmyPDF), dan perbaiki PDF (pikepdf/qpdf)."""

import shutil
from pathlib import Path

import pikepdf
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.utils.errors import PDFHubError
from app.utils.runner import find_tool, require_tool, run_command

# Preset Ghostscript: makin rendah DPI gambar, makin kecil file.
COMPRESSION_LEVELS = {
    "low": "/printer",  # 300 dpi, kualitas tinggi, kompres sedikit
    "recommended": "/ebook",  # 150 dpi, seimbang
    "extreme": "/screen",  # 72 dpi, paling kecil, gambar agak buram
}


async def compress_pdf(input_path: Path, out: Path, level: str = "recommended") -> tuple[Path, int, int]:
    if level not in COMPRESSION_LEVELS:
        raise PDFHubError("Level kompres harus low, recommended, atau extreme.")
    gs = require_tool("gs", "gswin64c")
    result = await run_command(
        [
            gs,
            "-sDEVICE=pdfwrite",
            "-dCompatibilityLevel=1.5",
            f"-dPDFSETTINGS={COMPRESSION_LEVELS[level]}",
            "-dDetectDuplicateImages=true",
            "-dNOPAUSE",
            "-dQUIET",
            "-dBATCH",
            "-dSAFER",
            f"-sOutputFile={out}",
            str(input_path),
        ]
    )
    if result.returncode != 0 or not out.exists():
        raise PDFHubError("Gagal mengompres PDF. File mungkin rusak atau terkunci.", status_code=422)

    original, compressed = input_path.stat().st_size, out.stat().st_size
    if compressed >= original:
        # Kalau hasil malah lebih besar (PDF sudah optimal), kirim file asli.
        shutil.copyfile(input_path, out)
        compressed = original
    return out, original, compressed


async def ocr_pdf(
    input_path: Path, out: Path, language: str | None = None, force: bool = False, deskew: bool = False
) -> Path:
    """Tambahkan lapisan teks tersembunyi ke PDF hasil scan, supaya bisa dicari & disalin."""
    ocrmypdf = require_tool("ocrmypdf")
    language = language or settings.ocr_languages
    if not all(part.isalpha() for part in language.split("+")):
        raise PDFHubError("Kode bahasa OCR tidak valid. Contoh: ind+eng")
    args = [
        ocrmypdf,
        "-l",
        language,
        "--jobs",
        "1",  # hemat RAM di server gratis
        "--output-type",
        "pdf",  # lebih cepat daripada PDF/A
        "--optimize",
        "1",
    ]
    # skip-text: lewati halaman yang sudah punya teks; force: OCR ulang semua halaman (jadi gambar).
    args.append("--force-ocr" if force else "--skip-text")
    if deskew:
        args.append("--deskew")
    args += [str(input_path), str(out)]

    result = await run_command(args)
    # Exit code 6 = PDF sudah punya teks (tidak perlu OCR), 0 = sukses.
    if result.returncode == 6:
        raise PDFHubError("PDF ini sudah memiliki teks. Centang 'force' untuk OCR ulang.", status_code=422)
    if result.returncode == 8:
        raise PDFHubError("PDF ini dikunci password. Buka kuncinya dulu.")
    if result.returncode != 0 or not out.exists():
        raise PDFHubError("OCR gagal diproses.", status_code=422)
    return out


async def convert_to_pdfa(input_path: Path, out: Path, part: str = "2") -> Path:
    """PDF/A = format arsip jangka panjang (sering diminta untuk tugas akhir/skripsi).

    Trik: --tesseract-timeout 0 membuat OCRmyPDF melewati OCR, tetapi tetap
    melakukan konversi PDF/A lewat Ghostscript.
    """
    if part not in {"1", "2", "3"}:
        raise PDFHubError("Versi PDF/A harus 1, 2, atau 3.")
    ocrmypdf = require_tool("ocrmypdf")
    result = await run_command(
        [
            ocrmypdf,
            "--skip-text",
            "--tesseract-timeout",
            "0",
            "--output-type",
            f"pdfa-{part}",
            "--jobs",
            "1",
            str(input_path),
            str(out),
        ]
    )
    if result.returncode == 8:
        raise PDFHubError("PDF ini dikunci password. Buka kuncinya dulu.")
    if result.returncode not in (0, 6) or not out.exists():
        raise PDFHubError("Gagal mengonversi ke PDF/A.", status_code=422)
    return out


async def repair_pdf(input_path: Path, out: Path) -> Path:
    """Perbaiki PDF rusak bertahap:
    1. pikepdf (memakai library qpdf) membuka dan menyusun ulang struktur file
    2. kalau gagal, coba Ghostscript yang "menggambar ulang" seluruh PDF
    """

    def _with_pikepdf() -> None:
        with pikepdf.open(input_path, attempt_recovery=True) as pdf:
            pdf.save(out, fix_metadata_version=True)

    try:
        await run_in_threadpool(_with_pikepdf)  # pikepdf bersifat blocking
        return out
    except pikepdf.PasswordError:
        raise PDFHubError("PDF ini dikunci password. Buka kuncinya dulu.")
    except Exception:
        pass  # lanjut ke rencana B

    gs = find_tool("gs", "gswin64c")
    if gs:
        result = await run_command(
            [
                gs,
                "-sDEVICE=pdfwrite",
                "-dNOPAUSE",
                "-dQUIET",
                "-dBATCH",
                "-dSAFER",
                f"-sOutputFile={out}",
                str(input_path),
            ]
        )
        if result.returncode == 0 and out.exists() and out.stat().st_size > 0:
            return out
    raise PDFHubError("PDF terlalu rusak dan tidak bisa diperbaiki.", status_code=422)
