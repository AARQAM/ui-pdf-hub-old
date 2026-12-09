"""Test semua endpoint. Jalankan: pytest -v

Test untuk fitur yang butuh program eksternal (LibreOffice, OCRmyPDF,
Ghostscript) otomatis di-skip kalau programnya tidak terpasang. Di dalam
Docker semuanya akan jalan.
"""

import io
import json
import shutil
import zipfile

import pikepdf
import pytest

from tests.conftest import make_image, make_pdf, make_scanned_pdf, pdf_from_response

PDF = "application/pdf"

needs_gs = pytest.mark.skipif(not shutil.which("gs"), reason="Ghostscript tidak terpasang")
needs_ocr = pytest.mark.skipif(
    not (shutil.which("ocrmypdf") and shutil.which("tesseract")), reason="OCRmyPDF/Tesseract tidak terpasang"
)
needs_lo = pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice tidak terpasang")


def pdf_file(data: bytes, name: str = "tugas.pdf"):
    return (name, data, PDF)


# ---------- info ----------


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_features(client):
    data = client.get("/api/features").json()
    assert any(f["id"] == "merge" for f in data["features"])


def test_info(client, sample_pdf):
    r = client.post("/api/info", files={"file": pdf_file(sample_pdf)})
    assert r.status_code == 200
    assert r.json()["pages"] == 3
    assert r.json()["has_text"] is True


def test_reject_non_pdf(client):
    r = client.post("/api/info", files={"file": ("x.pdf", b"bukan pdf", PDF)})
    assert r.status_code == 400
    assert "bukan PDF" in r.json()["detail"]


def test_reject_wrong_extension(client):
    r = client.post("/api/rotate", files={"file": ("x.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 400


# ---------- atur ----------


def test_merge(client):
    files = [("files", pdf_file(make_pdf(2), "a.pdf")), ("files", pdf_file(make_pdf(3), "b.pdf"))]
    r = client.post("/api/merge", files=files)
    assert r.status_code == 200, r.text
    assert pdf_from_response(r.content).page_count == 5
    assert "a_gabung.pdf" in r.headers["content-disposition"]


def test_merge_needs_two_files(client, sample_pdf):
    r = client.post("/api/merge", files=[("files", pdf_file(sample_pdf))])
    assert r.status_code == 400


def test_split_every_page_zip(client, sample_pdf):
    r = client.post("/api/split", files={"file": pdf_file(sample_pdf)}, data={"mode": "every", "every": "1"})
    assert r.status_code == 200
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert names == ["tugas_hal_1.pdf", "tugas_hal_2.pdf", "tugas_hal_3.pdf"]


def test_split_ranges(client, sample_pdf):
    r = client.post("/api/split", files={"file": pdf_file(sample_pdf)}, data={"mode": "ranges", "ranges": "1-2,3"})
    assert r.status_code == 200
    assert len(zipfile.ZipFile(io.BytesIO(r.content)).namelist()) == 2


def test_split_extract_single_pdf(client, sample_pdf):
    r = client.post("/api/split", files={"file": pdf_file(sample_pdf)}, data={"mode": "extract", "ranges": "1,3"})
    assert r.headers["content-type"] == PDF
    assert pdf_from_response(r.content).page_count == 2


def test_split_invalid_range(client, sample_pdf):
    r = client.post("/api/split", files={"file": pdf_file(sample_pdf)}, data={"mode": "ranges", "ranges": "1-9"})
    assert r.status_code == 400
    assert "di luar batas" in r.json()["detail"]


def test_organize(client, sample_pdf):
    r = client.post("/api/organize", files={"file": pdf_file(sample_pdf)}, data={"order": "3,1"})
    doc = pdf_from_response(r.content)
    assert doc.page_count == 2
    assert "Halaman 3" in doc[0].get_text()


def test_rotate(client, sample_pdf):
    r = client.post("/api/rotate", files={"file": pdf_file(sample_pdf)}, data={"angle": "90", "pages": "2"})
    doc = pdf_from_response(r.content)
    assert [p.rotation for p in doc] == [0, 90, 0]


def test_crop(client, sample_pdf):
    data = {"x": "0", "y": "0", "width": "0.5", "height": "0.5"}
    r = client.post("/api/crop", files={"file": pdf_file(sample_pdf)}, data=data)
    assert r.status_code == 200, r.text
    page = pdf_from_response(r.content)[0]
    assert round(page.rect.width) == 298 and round(page.rect.height) == 421


# ---------- edit ----------


def test_page_numbers(client, sample_pdf):
    data = {"format": "Halaman {n} dari {total}", "position": "bottom-right"}
    r = client.post("/api/page-numbers", files={"file": pdf_file(sample_pdf)}, data=data)
    assert r.status_code == 200, r.text
    assert "Halaman 2 dari 3" in pdf_from_response(r.content)[1].get_text()


def test_page_numbers_on_rotated_page(client):
    doc = pdf_from_response(make_pdf(1))
    doc[0].set_rotation(90)
    r = client.post("/api/page-numbers", files={"file": pdf_file(doc.tobytes())}, data={"format": "No {n}"})
    page = pdf_from_response(r.content)[0]
    words = [w for w in page.get_text("words") if w[4] == "No"]
    # Nomor harus berada di bagian bawah halaman yang TERLIHAT
    assert words and words[0][1] > page.rect.height * 0.8


def test_text_watermark(client, sample_pdf):
    r = client.post("/api/watermark", files={"file": pdf_file(sample_pdf)}, data={"text": "RAHASIA"})
    assert r.status_code == 200, r.text
    assert "RAHASIA" in pdf_from_response(r.content)[0].get_text()


def test_image_watermark(client, sample_pdf):
    files = {"file": pdf_file(sample_pdf), "image": ("logo.png", make_image(), "image/png")}
    r = client.post("/api/watermark", files=files)
    assert r.status_code == 200, r.text
    assert pdf_from_response(r.content)[0].get_images()


def test_watermark_requires_text_or_image(client, sample_pdf):
    r = client.post("/api/watermark", files={"file": pdf_file(sample_pdf)})
    assert r.status_code == 400


def test_redact_removes_text(client, sample_pdf):
    r = client.post("/api/redact", files={"file": pdf_file(sample_pdf)}, data={"terms": "2306123456"})
    assert r.status_code == 200, r.text
    doc = pdf_from_response(r.content)
    assert all("2306123456" not in page.get_text() for page in doc)
    assert "Universitas Indonesia" in doc[0].get_text()


def test_redact_area(client, sample_pdf):
    areas = json.dumps([{"page": 1, "x": 0, "y": 0, "width": 1, "height": 0.14}])
    r = client.post("/api/redact", files={"file": pdf_file(sample_pdf)}, data={"areas": areas})
    assert r.status_code == 200, r.text
    assert "Halaman 1" not in pdf_from_response(r.content)[0].get_text()


def test_redact_not_found(client, sample_pdf):
    r = client.post("/api/redact", files={"file": pdf_file(sample_pdf)}, data={"terms": "tidak-ada"})
    assert r.status_code == 422


def test_sign(client, sample_pdf):
    files = {"file": pdf_file(sample_pdf), "signature": ("ttd.png", make_image("black"), "image/png")}
    r = client.post("/api/sign", files=files, data={"page": "3", "x": "0.6", "y": "0.8", "width": "0.25"})
    assert r.status_code == 200, r.text
    doc = pdf_from_response(r.content)
    assert doc[2].get_images() and not doc[0].get_images()


# ---------- keamanan ----------


def test_protect_and_unlock(client, sample_pdf):
    r = client.post("/api/protect", files={"file": pdf_file(sample_pdf)}, data={"password": "rahasia123"})
    assert r.status_code == 200, r.text
    locked = r.content
    with pytest.raises(pikepdf.PasswordError):
        pikepdf.open(io.BytesIO(locked))

    # Fitur lain menolak PDF terkunci dengan pesan jelas
    r = client.post("/api/rotate", files={"file": pdf_file(locked)})
    assert r.status_code == 400 and "Buka Kunci" in r.json()["detail"]

    r = client.post("/api/unlock", files={"file": pdf_file(locked)}, data={"password": "salah"})
    assert r.status_code == 401

    r = client.post("/api/unlock", files={"file": pdf_file(locked)}, data={"password": "rahasia123"})
    assert r.status_code == 200
    assert not pikepdf.open(io.BytesIO(r.content)).is_encrypted


# ---------- konversi ----------


def test_image_to_pdf(client):
    files = [
        ("files", ("a.png", make_image(size=(400, 300)), "image/png")),
        ("files", ("b.png", make_image(size=(300, 400)), "image/png")),
    ]
    r = client.post("/api/image-to-pdf", files=files, data={"page_size": "A4"})
    assert r.status_code == 200, r.text
    doc = pdf_from_response(r.content)
    assert doc.page_count == 2
    assert doc[0].rect.width > doc[0].rect.height  # gambar lebar -> landscape
    assert doc[1].rect.width < doc[1].rect.height


def test_pdf_to_jpg(client, sample_pdf):
    r = client.post("/api/pdf-to-jpg", files={"file": pdf_file(sample_pdf)}, data={"dpi": "72"})
    assert r.status_code == 200
    assert len(zipfile.ZipFile(io.BytesIO(r.content)).namelist()) == 3


def test_pdf_to_jpg_single_page(client, sample_pdf):
    r = client.post("/api/pdf-to-jpg", files={"file": pdf_file(sample_pdf)}, data={"pages": "2"})
    assert r.headers["content-type"] == "image/jpeg"


@needs_lo
def test_office_to_pdf(client):
    r = client.post("/api/office-to-pdf", files={"file": ("catatan.txt", b"Halo UI PDF Hub", "text/plain")})
    assert r.status_code == 200, r.text
    assert "Halo UI PDF Hub" in pdf_from_response(r.content)[0].get_text()


# ---------- optimasi ----------


@needs_gs
def test_compress(client):
    big = make_pdf(1)
    doc = pdf_from_response(big)
    # Tambah gambar besar supaya ada yang bisa dikompres
    from PIL import Image

    img = Image.effect_noise((2000, 2000), 64).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    doc[0].insert_image(doc[0].rect, stream=buf.getvalue())
    r = client.post("/api/compress", files={"file": pdf_file(doc.tobytes())}, data={"level": "extreme"})
    assert r.status_code == 200, r.text
    assert int(r.headers["x-compressed-size"]) < int(r.headers["x-original-size"])


@needs_ocr
def test_ocr(client):
    r = client.post("/api/ocr", files={"file": pdf_file(make_scanned_pdf())}, data={"language": "eng"})
    assert r.status_code == 200, r.text
    assert "UNIVERSITAS" in pdf_from_response(r.content)[0].get_text().upper()


@needs_ocr
def test_pdfa(client, sample_pdf):
    r = client.post("/api/pdfa", files={"file": pdf_file(sample_pdf)})
    assert r.status_code == 200, r.text
    assert b"pdfaid" in r.content


def test_repair_broken_pdf(client, sample_pdf):
    broken = sample_pdf.replace(b"startxref", b"startxrXX")  # rusak tabel xref
    r = client.post("/api/repair", files={"file": pdf_file(broken)})
    assert r.status_code == 200, r.text
    assert pdf_from_response(r.content).page_count == 3


# ---------- bandingkan ----------


def test_compare(client):
    a = make_pdf(2, text="Bab")
    b = make_pdf(2, text="Bagian")
    r = client.post("/api/compare", files={"file_a": pdf_file(a, "v1.pdf"), "file_b": pdf_file(b, "v2.pdf")})
    data = r.json()
    assert r.status_code == 200
    assert data["identical"] is False
    assert data["changes"][0]["old_lines"] == ["Bab 1"]
    assert data["changes"][0]["new_lines"] == ["Bagian 1"]


def test_compare_identical(client, sample_pdf):
    files = {"file_a": pdf_file(sample_pdf), "file_b": pdf_file(sample_pdf)}
    assert client.post("/api/compare", files=files).json()["identical"] is True


def test_crop_twice(client, sample_pdf):
    data = {"x": "0.5", "y": "0.5", "width": "0.5", "height": "0.5"}
    first = client.post("/api/crop", files={"file": pdf_file(sample_pdf)}, data=data).content
    second = client.post("/api/crop", files={"file": pdf_file(first)}, data=data)
    assert second.status_code == 200, second.text
    page = pdf_from_response(second.content)[0]
    assert round(page.rect.width) == 149
    # Area yang tersisa adalah pojok kanan-bawah halaman asli
    assert round(page.cropbox.x0) == 446 and round(page.cropbox.y0) == 632
