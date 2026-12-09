"""Error khusus aplikasi.

Setiap kali ada input yang salah (password salah, halaman tidak ada, dll),
service cukup `raise PDFHubError("pesan", status_code=400)`. Handler di
main.py akan mengubahnya menjadi JSON: {"detail": "pesan"}.
"""


class PDFHubError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
