"""Parser teks rentang halaman.

User menulis halaman dengan nomor mulai dari 1 (seperti di PDF reader),
misalnya "1-3,5,8-". Fungsi di sini mengubahnya menjadi daftar indeks
yang mulai dari 0 (seperti list di Python).
"""

from app.utils.errors import PDFHubError


def parse_page_ranges(text: str | None, total_pages: int) -> list[int]:
    """Ubah "1-3,5,8-" menjadi [0, 1, 2, 4, 7, 8, ...].

    - Kosong / "all" / "semua"  -> semua halaman
    - "3-"                      -> halaman 3 sampai terakhir
    - "-2"                      -> halaman 1 sampai 2
    Urutan dipertahankan dan duplikat dibuang.
    """
    if text is None or text.strip().lower() in {"", "all", "semua"}:
        return list(range(total_pages))

    result: list[int] = []
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        try:
            if "-" in part:
                start_s, end_s = part.split("-", 1)
                start = int(start_s) if start_s else 1
                end = int(end_s) if end_s else total_pages
            else:
                start = end = int(part)
        except ValueError:
            raise PDFHubError(f"Format halaman tidak valid: '{part}'. Contoh yang benar: 1-3,5")

        if start < 1 or end > total_pages or start > end:
            raise PDFHubError(f"Rentang halaman '{part}' di luar batas. Dokumen ini punya {total_pages} halaman.")
        for page in range(start, end + 1):
            if page - 1 not in result:
                result.append(page - 1)

    if not result:
        raise PDFHubError("Tidak ada halaman yang dipilih.")
    return result


def parse_range_groups(text: str, total_pages: int) -> list[list[int]]:
    """Untuk fitur pisah: "1-3,4-6,7" -> [[0,1,2],[3,4,5],[6]].

    Setiap bagian yang dipisah koma menjadi satu file PDF sendiri.
    """
    groups = [parse_page_ranges(part, total_pages) for part in text.split(",") if part.strip()]
    if not groups:
        raise PDFHubError("Isi rentang halaman, contoh: 1-3,4-6")
    return groups


def parse_order(text: str, total_pages: int) -> list[int]:
    """Untuk fitur atur halaman: "3,1,2" -> [2,0,1].

    Berbeda dengan parse_page_ranges, duplikat DIIZINKAN (untuk menggandakan
    halaman) dan halaman yang tidak disebut akan DIHAPUS dari hasil.
    """
    order: list[int] = []
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            try:
                start, end = int(start_s), int(end_s)
            except ValueError:
                raise PDFHubError(f"Format urutan tidak valid: '{part}'")
            step = 1 if end >= start else -1  # "5-3" berarti 5,4,3
            pages = range(start, end + step, step)
        else:
            try:
                pages = [int(part)]
            except ValueError:
                raise PDFHubError(f"Format urutan tidak valid: '{part}'")
        for page in pages:
            if page < 1 or page > total_pages:
                raise PDFHubError(f"Halaman {page} tidak ada. Dokumen ini punya {total_pages} halaman.")
            order.append(page - 1)
    if not order:
        raise PDFHubError("Urutan halaman kosong.")
    return order
