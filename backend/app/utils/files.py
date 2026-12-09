"""Penanganan file: folder kerja sementara, simpan upload, validasi, kirim hasil.

Alur setiap request:
    1. Buat folder sementara unik (Workspace) -> /tmp/uipdfhub/<acak>/
    2. Simpan file upload ke folder itu sambil cek ukurannya per potongan (chunk)
    3. Service memproses file dan menulis hasilnya ke folder yang sama
    4. Hasil dikirim ke user, lalu folder dihapus oleh BackgroundTask
    5. Sebagai jaring pengaman, ada "janitor" yang menghapus folder yang
       umurnya lebih dari TMP_MAX_AGE_MINUTES (lihat main.py)
"""

import re
import shutil
import time
import uuid
import zipfile
from pathlib import Path

from fastapi import UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.config import settings
from app.utils.errors import PDFHubError

CHUNK_SIZE = 1024 * 1024  # baca upload per 1 MB, jadi RAM tetap kecil

PDF_EXTENSIONS = {".pdf"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp"}
OFFICE_EXTENSIONS = {
    ".doc",
    ".docx",
    ".odt",
    ".rtf",
    ".txt",
    ".xls",
    ".xlsx",
    ".ods",
    ".csv",
    ".ppt",
    ".pptx",
    ".odp",
}


def safe_stem(filename: str | None, fallback: str = "dokumen") -> str:
    """Bersihkan nama file dari karakter aneh, contoh '../../a b.pdf' -> 'a_b'."""
    stem = Path(filename or "").stem
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._")
    return stem[:80] or fallback


class Workspace:
    """Folder sementara milik satu request."""

    def __init__(self) -> None:
        settings.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.path = settings.tmp_dir / uuid.uuid4().hex
        self.path.mkdir()

    def file(self, name: str) -> Path:
        return self.path / name

    def cleanup(self) -> None:
        shutil.rmtree(self.path, ignore_errors=True)

    # Dipakai dengan `with Workspace() as ws:`
    # Kalau terjadi error di dalam blok, folder langsung dihapus.
    # Kalau sukses, folder dihapus nanti oleh BackgroundTask setelah file terkirim.
    def __enter__(self) -> "Workspace":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc_type is not None:
            self.cleanup()


async def save_upload(
    upload: UploadFile,
    workspace: Workspace,
    allowed_extensions: set[str],
    index: int = 0,
    validate_pdf: bool = True,
) -> Path:
    """Simpan UploadFile ke disk, tolak kalau ekstensi/ukuran tidak sesuai."""
    original = upload.filename or "file"
    ext = Path(original).suffix.lower()
    if ext not in allowed_extensions:
        allowed = ", ".join(sorted(allowed_extensions))
        raise PDFHubError(f"File '{original}' tidak didukung. Format yang diterima: {allowed}")

    # Nama di disk dibuat sendiri (bukan dari user) supaya aman.
    target = workspace.file(f"input_{index:03d}{ext}")
    size = 0
    with target.open("wb") as out:
        while chunk := await upload.read(CHUNK_SIZE):
            size += len(chunk)
            if size > settings.max_upload_bytes:
                raise PDFHubError(
                    f"File '{original}' melebihi batas {settings.max_upload_mb} MB.",
                    status_code=413,
                )
            out.write(chunk)
    await upload.close()

    if size == 0:
        raise PDFHubError(f"File '{original}' kosong.")
    if ext == ".pdf" and validate_pdf:
        with target.open("rb") as f:
            # Semua PDF asli diawali "%PDF" di 1 KB pertama.
            if b"%PDF" not in f.read(1024):
                raise PDFHubError(f"File '{original}' bukan PDF yang valid.")
    return target


async def save_uploads(uploads: list[UploadFile], workspace: Workspace, allowed_extensions: set[str]) -> list[Path]:
    if not uploads:
        raise PDFHubError("Tidak ada file yang diunggah.")
    if len(uploads) > settings.max_files:
        raise PDFHubError(f"Maksimal {settings.max_files} file per proses.")
    return [await save_upload(u, workspace, allowed_extensions, i) for i, u in enumerate(uploads)]


def zip_files(files: list[Path], zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, arcname=f.name)
    return zip_path


MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".zip": "application/zip",
    ".jpg": "image/jpeg",
}


def file_response(
    path: Path,
    download_name: str,
    workspace: Workspace,
    extra_headers: dict[str, str] | None = None,
) -> FileResponse:
    """Kirim file hasil, lalu hapus folder kerja SETELAH file selesai terkirim."""
    return FileResponse(
        path,
        media_type=MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream"),
        filename=download_name,
        headers=extra_headers,
        background=BackgroundTask(workspace.cleanup),
    )


def cleanup_old_workspaces(max_age_minutes: int) -> int:
    """Hapus folder sementara yang sudah lama (jaring pengaman). Return jumlah yang dihapus."""
    if not settings.tmp_dir.exists():
        return 0
    limit = time.time() - max_age_minutes * 60
    removed = 0
    for child in settings.tmp_dir.iterdir():
        try:
            if child.is_dir() and child.stat().st_mtime < limit:
                shutil.rmtree(child, ignore_errors=True)
                removed += 1
        except FileNotFoundError:
            pass
    return removed
