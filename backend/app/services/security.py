"""Kunci (enkripsi) dan buka kunci PDF dengan pikepdf (qpdf di baliknya)."""

from pathlib import Path

import pikepdf

from app.utils.errors import PDFHubError


def protect_pdf(
    input_path: Path,
    out: Path,
    password: str,
    owner_password: str | None = None,
    allow_print: bool = True,
    allow_copy: bool = False,
) -> Path:
    """Enkripsi AES-256 (R=6), standar paling kuat di spesifikasi PDF."""
    if len(password) < 4:
        raise PDFHubError("Password minimal 4 karakter.")
    try:
        pdf = pikepdf.open(input_path)
    except pikepdf.PasswordError:
        raise PDFHubError("PDF ini sudah dikunci. Buka kuncinya dulu sebelum mengganti password.")
    except pikepdf.PdfError:
        raise PDFHubError("PDF tidak bisa dibaca.")
    with pdf:
        permissions = pikepdf.Permissions(
            print_lowres=allow_print,
            print_highres=allow_print,
            extract=allow_copy,
        )
        pdf.save(
            out,
            encryption=pikepdf.Encryption(
                user=password,
                owner=owner_password or password,
                R=6,
                allow=permissions,
            ),
        )
    return out


def unlock_pdf(input_path: Path, out: Path, password: str) -> Path:
    """Buka kunci PDF. User HARUS tahu password-nya (ini bukan alat pembobol)."""
    try:
        pdf = pikepdf.open(input_path, password=password)
    except pikepdf.PasswordError:
        raise PDFHubError("Password salah.", status_code=401)
    except pikepdf.PdfError:
        raise PDFHubError("PDF tidak bisa dibaca.")
    with pdf:
        if not pdf.is_encrypted:
            raise PDFHubError("PDF ini tidak dikunci.")
        pdf.save(out)  # disimpan tanpa parameter encryption -> tidak terkunci lagi
    return out
