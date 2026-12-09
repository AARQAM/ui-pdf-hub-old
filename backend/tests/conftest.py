"""Fixture bersama untuk test: client API dan file contoh yang dibuat on-the-fly."""

import io

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def make_pdf(pages: int = 3, text: str = "Halaman") -> bytes:
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page(width=595, height=842)  # A4
        page.insert_text((72, 100), f"{text} {i + 1}", fontsize=24)
        page.insert_text((72, 140), "NPM 2306123456 Universitas Indonesia", fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


def make_image(color: str = "navy", size=(400, 300)) -> bytes:
    img = Image.new("RGB", size, "white")
    ImageDraw.Draw(img).rectangle([20, 20, size[0] - 20, size[1] - 20], outline=color, width=8)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_scanned_pdf() -> bytes:
    """PDF berisi GAMBAR teks (tanpa lapisan teks), mirip hasil scan."""
    img = Image.new("L", (1240, 1754), "white")
    draw = ImageDraw.Draw(img)
    from PIL import ImageFont

    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 60)
    except OSError:
        font = ImageFont.load_default(size=60)
    draw.text((120, 200), "UNIVERSITAS INDONESIA", fill="black", font=font)
    draw.text((120, 320), "Laporan Tugas Kelompok", fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PDF", resolution=150)
    return buf.getvalue()


def pdf_from_response(content: bytes) -> pymupdf.Document:
    return pymupdf.open(stream=content, filetype="pdf")


@pytest.fixture
def sample_pdf() -> bytes:
    return make_pdf()
