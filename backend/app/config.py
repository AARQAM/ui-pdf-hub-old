"""Konfigurasi aplikasi yang dibaca dari environment variable.

Semua nilai punya default yang aman, jadi aplikasi tetap jalan walau
file .env tidak ada. Di server (Render/Railway/dll) nilai-nilai ini
diisi lewat menu "Environment Variables".
"""

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


def _list_from_env(name: str, default: str) -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = "UI PDF Hub API"
    version: str = "1.0.0"

    # Domain frontend yang boleh memanggil API (dipisah koma).
    # Contoh: https://ui-pdf-hub.vercel.app,http://localhost:3000
    cors_origins: list[str] = field(
        default_factory=lambda: _list_from_env("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")
    )
    # Regex opsional, misalnya untuk semua preview deploy Vercel:
    # https://ui-pdf-hub-.*\.vercel\.app
    cors_origin_regex: str | None = os.getenv("CORS_ORIGIN_REGEX") or None

    # Batas ukuran satu file upload (MB) dan jumlah file per request.
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "25"))
    max_files: int = int(os.getenv("MAX_FILES", "20"))

    # Berapa banyak proses berat (LibreOffice, OCR, Ghostscript) yang boleh
    # berjalan bersamaan. Server gratis biasanya cuma punya RAM 512 MB,
    # jadi defaultnya 1.
    heavy_concurrency: int = int(os.getenv("HEAVY_CONCURRENCY", "1"))

    # Batas waktu (detik) untuk proses eksternal.
    subprocess_timeout: int = int(os.getenv("SUBPROCESS_TIMEOUT", "180"))

    # Folder kerja sementara dan umur maksimal file sementara (menit).
    tmp_dir: Path = Path(os.getenv("TMP_DIR", Path(tempfile.gettempdir()) / "uipdfhub"))
    tmp_max_age_minutes: int = int(os.getenv("TMP_MAX_AGE_MINUTES", "30"))

    # Bahasa OCR (kode bahasa Tesseract). ind = Indonesia, eng = Inggris.
    ocr_languages: str = os.getenv("OCR_LANGUAGES", "ind+eng")

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()
