"""Gambar ke PDF, PDF ke JPG, dan dokumen Office ke PDF (LibreOffice headless)."""

import io
import uuid
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps

from app.services.common import open_fitz
from app.utils.errors import PDFHubError
from app.utils.pages import parse_page_ranges
from app.utils.runner import require_tool, run_command

# Ukuran kertas dalam point (1 inci = 72 point)
PAGE_SIZES = {"A4": (595.28, 841.89), "LETTER": (612, 792), "LEGAL": (612, 1008)}


def images_to_pdf(
    images: list[Path], out: Path, page_size: str = "A4", orientation: str = "auto", margin: float = 20
) -> Path:
    """page_size: A4 | LETTER | LEGAL | FIT (ukuran halaman = ukuran gambar)
    orientation: auto | portrait | landscape
    """
    page_size = page_size.upper()
    if page_size not in PAGE_SIZES and page_size != "FIT":
        raise PDFHubError("Ukuran halaman harus A4, LETTER, LEGAL, atau FIT.")
    if orientation not in {"auto", "portrait", "landscape"}:
        raise PDFHubError("Orientasi harus auto, portrait, atau landscape.")

    doc = pymupdf.open()
    for path in images:
        try:
            img = Image.open(path)
            img = ImageOps.exif_transpose(img)  # foto HP sering "miring" tanpa ini
            if img.mode not in ("RGB", "L"):
                # Transparansi diganti latar putih
                background = Image.new("RGB", img.size, "white")
                background.paste(img.convert("RGBA"), mask=img.convert("RGBA").getchannel("A"))
                img = background
        except Exception:
            raise PDFHubError(f"Gambar '{path.name}' tidak bisa dibaca.")

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=90)

        if page_size == "FIT":
            # 1 piksel = 0.75 point (asumsi 96 DPI)
            w, h = img.width * 0.75, img.height * 0.75
            page = doc.new_page(width=w, height=h)
            rect = page.rect
        else:
            w, h = PAGE_SIZES[page_size]
            landscape = orientation == "landscape" or (orientation == "auto" and img.width > img.height)
            if landscape:
                w, h = h, w
            page = doc.new_page(width=w, height=h)
            rect = page.rect + (margin, margin, -margin, -margin)
        page.insert_image(rect, stream=buf.getvalue(), keep_proportion=True)

    doc.save(out, garbage=3, deflate=True)
    doc.close()
    return out


def pdf_to_jpg(
    input_path: Path, out_dir: Path, stem: str, dpi: int = 150, pages: str | None = None, quality: int = 85
) -> list[Path]:
    if not 50 <= dpi <= 300:
        raise PDFHubError("DPI harus di antara 50 dan 300.")
    doc = open_fitz(input_path)
    outputs = []
    try:
        for idx in parse_page_ranges(pages, doc.page_count):
            pix = doc[idx].get_pixmap(dpi=dpi)
            path = out_dir / f"{stem}_hal_{idx + 1}.jpg"
            pix.save(path, jpg_quality=quality)
            outputs.append(path)
    finally:
        doc.close()
    return outputs


async def office_to_pdf(input_path: Path, out_dir: Path) -> Path:
    """Konversi Word/Excel/PowerPoint ke PDF dengan LibreOffice tanpa layar (headless).

    -env:UserInstallation memberi profil LibreOffice terpisah per request.
    Tanpa ini, dua konversi bersamaan bisa saling mengunci profil yang sama.
    """
    soffice = require_tool("soffice", "libreoffice")
    profile_dir = out_dir / f"lo_profile_{uuid.uuid4().hex}"
    result = await run_command(
        [
            soffice,
            f"-env:UserInstallation={profile_dir.as_uri()}",
            "--headless",
            "--norestore",
            "--nolockcheck",
            "--convert-to",
            "pdf",
            "--outdir",
            str(out_dir),
            str(input_path),
        ]
    )
    out = out_dir / f"{input_path.stem}.pdf"
    if result.returncode != 0 or not out.exists():
        raise PDFHubError(
            "Gagal mengonversi dokumen. Pastikan file tidak rusak dan tidak dikunci password.",
            status_code=422,
        )
    return out
