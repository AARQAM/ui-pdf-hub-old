"""Fungsi bantu yang dipakai banyak service."""

from pathlib import Path

import pikepdf
import pymupdf  # nama import lain: fitz

from app.utils.errors import PDFHubError

LOCKED_MESSAGE = "PDF ini dikunci password. Gunakan fitur 'Buka Kunci' terlebih dahulu."


def open_fitz(path: Path) -> pymupdf.Document:
    """Buka PDF dengan PyMuPDF dan tolak PDF yang rusak/terkunci."""
    try:
        doc = pymupdf.open(path)
    except Exception:
        raise PDFHubError("PDF tidak bisa dibaca. Coba fitur 'Perbaiki PDF' dulu.")
    if doc.needs_pass:
        doc.close()
        raise PDFHubError(LOCKED_MESSAGE)
    if doc.page_count == 0:
        doc.close()
        raise PDFHubError("PDF tidak memiliki halaman.")
    return doc


def open_pikepdf(path: Path) -> pikepdf.Pdf:
    try:
        return pikepdf.open(path)
    except pikepdf.PasswordError:
        raise PDFHubError(LOCKED_MESSAGE)
    except pikepdf.PdfError:
        raise PDFHubError("PDF tidak bisa dibaca. Coba fitur 'Perbaiki PDF' dulu.")


def save_fitz(doc: pymupdf.Document, out: Path) -> Path:
    # garbage=3 membuang objek tak terpakai, deflate=True mengompres stream.
    doc.save(out, garbage=3, deflate=True)
    doc.close()
    return out


def upright(page: pymupdf.Page) -> pymupdf.Page:
    """Hilangkan rotasi halaman TANPA mengubah tampilannya.

    Setelah ini koordinat (0,0) selalu pojok kiri-atas halaman yang terlihat,
    jadi menaruh teks/gambar tidak perlu memikirkan rotasi 90/180/270.
    """
    if page.rotation:
        page.remove_rotation()
    return page


def visible_rect(page: pymupdf.Page, x: float, y: float, w: float, h: float) -> pymupdf.Rect:
    """Ubah posisi relatif (0..1, dari kiri-atas halaman) ke koordinat PDF (point).

    Frontend cukup mengirim angka pecahan, misalnya x=0.5 artinya tengah
    halaman, sehingga tidak perlu tahu ukuran halaman dalam point.
    Panggil upright(page) dulu sebelum fungsi ini.
    """
    for name, value in {"x": x, "y": y, "width": w, "height": h}.items():
        if not 0 <= value <= 1:
            raise PDFHubError(f"Nilai '{name}' harus di antara 0 dan 1 (pecahan dari ukuran halaman).")
    W, H = page.rect.width, page.rect.height
    rect = pymupdf.Rect(x * W, y * H, min(x + w, 1) * W, min(y + h, 1) * H)
    if rect.is_empty or rect.width < 1 or rect.height < 1:
        raise PDFHubError("Area yang dipilih terlalu kecil.")
    return rect


def parse_hex_color(value: str) -> tuple[float, float, float]:
    """'#FF0000' -> (1.0, 0.0, 0.0) karena PyMuPDF memakai warna 0..1."""
    value = value.strip().lstrip("#")
    if len(value) != 6:
        raise PDFHubError("Warna harus format hex, contoh #1E3A8A")
    try:
        return tuple(int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        raise PDFHubError("Warna harus format hex, contoh #1E3A8A")
