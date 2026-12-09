"""Gabung, pisah, atur halaman, putar, crop."""

from pathlib import Path

import pikepdf

from app.services.common import open_fitz, open_pikepdf, save_fitz, upright, visible_rect
from app.utils.errors import PDFHubError
from app.utils.pages import parse_order, parse_page_ranges, parse_range_groups


def merge_pdfs(inputs: list[Path], out: Path) -> Path:
    if len(inputs) < 2:
        raise PDFHubError("Pilih minimal 2 file PDF untuk digabung.")
    result = pikepdf.new()
    for path in inputs:
        with open_pikepdf(path) as src:
            result.pages.extend(src.pages)
    result.save(out)
    return out


def split_pdf(input_path: Path, out_dir: Path, stem: str, mode: str, ranges: str | None, every: int) -> list[Path]:
    """mode:
    - "ranges":  setiap rentang ("1-3,4-6") menjadi file sendiri
    - "every":   pecah setiap N halaman (every=1 berarti per halaman)
    - "extract": ambil halaman terpilih ke SATU file
    """
    outputs: list[Path] = []
    with open_pikepdf(input_path) as src:
        total = len(src.pages)
        if mode == "ranges":
            if not ranges:
                raise PDFHubError("Isi rentang halaman, contoh: 1-3,4-6")
            groups = parse_range_groups(ranges, total)
        elif mode == "every":
            if every < 1:
                raise PDFHubError("Nilai 'every' minimal 1.")
            groups = [list(range(i, min(i + every, total))) for i in range(0, total, every)]
        elif mode == "extract":
            groups = [parse_page_ranges(ranges, total)]
        else:
            raise PDFHubError("Mode harus 'ranges', 'every', atau 'extract'.")

        for group in groups:
            part = pikepdf.new()
            for idx in group:
                part.pages.append(src.pages[idx])
            first, last = group[0] + 1, group[-1] + 1
            label = f"{first}" if first == last else f"{first}-{last}"
            path = out_dir / f"{stem}_hal_{label}.pdf"
            part.save(path)
            outputs.append(path)
    return outputs


def organize_pdf(input_path: Path, out: Path, order: str) -> Path:
    """Susun ulang halaman. Halaman yang tidak disebut akan terhapus."""
    with open_pikepdf(input_path) as src:
        new_order = parse_order(order, len(src.pages))
        result = pikepdf.new()
        for idx in new_order:
            result.pages.append(src.pages[idx])
        result.save(out)
    return out


def rotate_pdf(input_path: Path, out: Path, angle: int, pages: str | None) -> Path:
    if angle not in (90, 180, 270, -90):
        raise PDFHubError("Sudut putar harus 90, 180, atau 270.")
    with open_pikepdf(input_path) as pdf:
        for idx in parse_page_ranges(pages, len(pdf.pages)):
            pdf.pages[idx].rotate(angle, relative=True)
        pdf.save(out)
    return out


def crop_pdf(input_path: Path, out: Path, x: float, y: float, width: float, height: float, pages: str | None) -> Path:
    """Crop memakai CropBox: isi di luar area tidak dihapus, hanya disembunyikan."""
    doc = open_fitz(input_path)
    for idx in parse_page_ranges(pages, doc.page_count):
        page = upright(doc[idx])
        # page.rect dihitung dari CropBox lama, jadi geser sebesar posisi CropBox lama
        # supaya crop berulang (crop hasil crop) tetap tepat.
        cb = page.cropbox
        rect = visible_rect(page, x, y, width, height) + (cb.x0, cb.y0, cb.x0, cb.y0)
        page.set_cropbox(rect & page.mediabox)
    return save_fitz(doc, out)
