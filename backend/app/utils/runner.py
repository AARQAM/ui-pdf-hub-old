"""Menjalankan program eksternal (LibreOffice, OCRmyPDF, Ghostscript, qpdf).

Konsep penting:
1. `subprocess.run` dipanggil dengan LIST argumen, bukan string shell.
   Ini mencegah "command injection" karena nama file dari user tidak
   pernah ditafsirkan oleh shell.
2. Ada `timeout`, supaya file aneh tidak membuat server macet selamanya.
3. Proses berat dijalankan lewat `run_in_threadpool`, sehingga event loop
   FastAPI tetap bebas melayani request lain (misalnya /health).
4. `heavy_semaphore` membatasi jumlah proses berat yang jalan bersamaan,
   supaya RAM server gratis (512 MB) tidak habis.
"""

import asyncio
import shutil
import subprocess

from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.utils.errors import PDFHubError

heavy_semaphore = asyncio.Semaphore(settings.heavy_concurrency)


def find_tool(*names: str) -> str | None:
    """Cari program di PATH. Mengembalikan path lengkap atau None."""
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    return None


def require_tool(*names: str) -> str:
    path = find_tool(*names)
    if not path:
        raise PDFHubError(
            f"Fitur ini butuh program '{names[0]}' yang belum terpasang di server. "
            "Jalankan backend lewat Docker agar semua program tersedia.",
            status_code=503,
        )
    return path


def _run_sync(args: list[str], timeout: int) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise PDFHubError("Proses terlalu lama dan dihentikan. Coba file yang lebih kecil.", status_code=504)


async def run_command(args: list[str], timeout: int | None = None) -> subprocess.CompletedProcess:
    """Jalankan perintah berat secara aman dan non-blocking."""
    timeout = timeout or settings.subprocess_timeout
    async with heavy_semaphore:  # antre kalau sudah ada proses berat lain
        return await run_in_threadpool(_run_sync, args, timeout)
