"""Nomor halaman, watermark, sensor (redact), dan tanda tangan gambar."""

import io
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps

from app.services.common import open_fitz, parse_hex_color, save_fitz, upright, visible_rect
from app.utils.errors import PDFHubError
from app.utils.pages import parse_page_ranges

POSITIONS = {
    "bottom-center",
    "bottom-left",
    "bottom-right",
    "top-center",
    "top-left",
    "top-right",
}


def add_page_numbers(
    input_path: Path,
    out: Path,
    position: str = "bottom-center",
    fmt: str = "{n}",
    start: int = 1,
    font_size: float = 11,
    margin: float = 28,
    color: str = "#000000",
    pages: str | None = None,
) -> Path:
    """fmt boleh memakai {n} (nomor halaman) dan {total} (jumlah halaman).
    Contoh: "{n}", "Halaman {n} dari {total}", "{n} / {total}".
    """
    if position not in POSITIONS:
        raise PDFHubError(f"Posisi harus salah satu dari: {', '.join(sorted(POSITIONS))}")
    if "{n}" not in fmt:
        raise PDFHubError("Format nomor harus mengandung {n}, contoh: 'Halaman {n} dari {total}'")
    rgb = parse_hex_color(color)

    doc = open_fitz(input_path)
    selected = parse_page_ranges(pages, doc.page_count)
    total = len(selected)
    vertical, horizontal = position.split("-")
    align = {"left": pymupdf.TEXT_ALIGN_LEFT, "center": pymupdf.TEXT_ALIGN_CENTER, "right": pymupdf.TEXT_ALIGN_RIGHT}[
        horizontal
    ]

    for counter, idx in enumerate(selected):
        page = upright(doc[idx])
        text = fmt.replace("{n}", str(start + counter)).replace("{total}", str(start + total - 1))
        W, H = page.rect.width, page.rect.height
        box_h = font_size * 2
        top = margin if vertical == "top" else H - margin - box_h
        rect = pymupdf.Rect(margin, top, W - margin, top + box_h)
        page.insert_textbox(rect, text, fontsize=font_size, fontname="helv", color=rgb, align=align)
    return save_fitz(doc, out)


def add_text_watermark(
    input_path: Path,
    out: Path,
    text: str,
    font_size: float = 48,
    opacity: float = 0.25,
    angle: float = 45,
    color: str = "#808080",
    pages: str | None = None,
) -> Path:
    if not text.strip():
        raise PDFHubError("Teks watermark tidak boleh kosong.")
    if not 0 < opacity <= 1:
        raise PDFHubError("Opacity harus di antara 0 dan 1.")
    rgb = parse_hex_color(color)
    font = pymupdf.Font("helv")

    doc = open_fitz(input_path)
    for idx in parse_page_ranges(pages, doc.page_count):
        page = upright(doc[idx])
        center = pymupdf.Point(page.rect.width / 2, page.rect.height / 2)
        text_width = font.text_length(text, fontsize=font_size)
        # Tulis teks di tengah halaman, lalu putar terhadap titik tengah.
        start = pymupdf.Point(center.x - text_width / 2, center.y + font_size / 3)
        writer = pymupdf.TextWriter(page.rect)
        writer.append(start, text, font=font, fontsize=font_size)
        writer.write_text(page, color=rgb, opacity=opacity, morph=(center, pymupdf.Matrix(-angle)))
    return save_fitz(doc, out)


def add_image_watermark(
    input_path: Path,
    out: Path,
    image_path: Path,
    opacity: float = 0.25,
    scale: float = 0.5,
    pages: str | None = None,
) -> Path:
    """Watermark berupa gambar (misalnya logo UI) di tengah halaman."""
    if not 0 < scale <= 1:
        raise PDFHubError("Scale harus di antara 0 dan 1.")
    img = _load_image_rgba(image_path)
    # Terapkan opacity ke channel alpha gambar.
    alpha = img.getchannel("A").point(lambda a: int(a * opacity))
    img.putalpha(alpha)
    png = _to_png_bytes(img)

    doc = open_fitz(input_path)
    for idx in parse_page_ranges(pages, doc.page_count):
        page = upright(doc[idx])
        W, H = page.rect.width, page.rect.height
        w, h = W * scale, H * scale
        rect = pymupdf.Rect((W - w) / 2, (H - h) / 2, (W + w) / 2, (H + h) / 2)
        page.insert_image(rect, stream=png, keep_proportion=True, overlay=True)
    return save_fitz(doc, out)


def redact_pdf(
    input_path: Path,
    out: Path,
    terms: list[str],
    areas: list[dict],
    fill_color: str = "#000000",
) -> Path:
    """Sensor PERMANEN: teks di bawah kotak hitam benar-benar dihapus dari file,
    bukan hanya ditutupi. Ini bedanya dengan sekadar menggambar kotak hitam.

    terms: daftar kata/kalimat yang dicari, misalnya ["NPM 2306", "08123456789"]
    areas: daftar kotak {page, x, y, width, height} dalam pecahan 0..1
    """
    if not terms and not areas:
        raise PDFHubError("Isi minimal satu kata yang ingin disensor atau satu area.")
    rgb = parse_hex_color(fill_color)

    doc = open_fitz(input_path)
    hits = 0
    touched: set[int] = set()
    for idx in range(doc.page_count):
        page = upright(doc[idx])
        for term in terms:
            for rect in page.search_for(term):
                page.add_redact_annot(rect, fill=rgb)
                hits += 1
                touched.add(idx)

    for area in areas:
        try:
            page_no = int(area["page"])
            page = upright(doc[page_no - 1])
            rect = visible_rect(page, float(area["x"]), float(area["y"]), float(area["width"]), float(area["height"]))
        except (KeyError, ValueError, TypeError, IndexError):
            raise PDFHubError('Format area salah. Contoh: [{"page":1,"x":0.1,"y":0.2,"width":0.3,"height":0.05}]')
        page.add_redact_annot(rect, fill=rgb)
        hits += 1
        touched.add(page_no - 1)

    if hits == 0:
        doc.close()
        raise PDFHubError("Kata yang dicari tidak ditemukan di dokumen.", status_code=422)

    for idx in touched:
        doc[idx].apply_redactions()
    # Hapus metadata juga supaya data pribadi tidak bocor dari properti file.
    doc.set_metadata({})
    return save_fitz(doc, out)


def add_signature(
    input_path: Path,
    out: Path,
    image_path: Path,
    page_number: int,
    x: float,
    y: float,
    width: float,
    remove_white_bg: bool = True,
) -> Path:
    """Tempel gambar tanda tangan (BUKAN tanda tangan digital/kriptografis)."""
    img = _load_image_rgba(image_path)
    if remove_white_bg:
        img = _remove_white_background(img)
    png = _to_png_bytes(img)

    doc = open_fitz(input_path)
    if not 1 <= page_number <= doc.page_count:
        doc.close()
        raise PDFHubError(f"Halaman {page_number} tidak ada. Dokumen ini punya {doc.page_count} halaman.")
    page = upright(doc[page_number - 1])
    # Tinggi dihitung dari rasio gambar supaya tanda tangan tidak gepeng.
    ratio = img.height / img.width
    height = width * page.rect.width * ratio / page.rect.height
    rect = visible_rect(page, x, y, width, min(height, 1 - y))
    page.insert_image(rect, stream=png, keep_proportion=True, overlay=True)
    return save_fitz(doc, out)


# ---------- helper gambar ----------


def _load_image_rgba(path: Path) -> Image.Image:
    try:
        img = Image.open(path)
        img = ImageOps.exif_transpose(img)  # ikuti orientasi foto dari HP
        return img.convert("RGBA")
    except Exception:
        raise PDFHubError("Gambar tidak bisa dibaca.")


def _remove_white_background(img: Image.Image, threshold: int = 235) -> Image.Image:
    """Ubah piksel yang hampir putih menjadi transparan (untuk foto tanda tangan di kertas)."""
    gray = img.convert("L")
    mask = gray.point(lambda v: 0 if v >= threshold else 255)
    alpha = Image.composite(img.getchannel("A"), mask, mask)
    img.putalpha(alpha)
    return img


def _to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
