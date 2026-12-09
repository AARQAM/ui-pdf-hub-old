# UI PDF Hub: Backend

API Python (FastAPI) untuk semua alat PDF di UI PDF Hub.

## Fitur

| Kategori | Endpoint |
|---|---|
| Atur | `/api/merge`, `/api/split`, `/api/organize`, `/api/rotate`, `/api/crop` |
| Optimasi | `/api/compress`, `/api/ocr`, `/api/pdfa`, `/api/repair` |
| Konversi | `/api/image-to-pdf`, `/api/pdf-to-jpg`, `/api/office-to-pdf` |
| Edit | `/api/page-numbers`, `/api/watermark`, `/api/redact`, `/api/sign` |
| Keamanan | `/api/protect`, `/api/unlock` |
| Lainnya | `/api/compare`, `/api/info`, `/api/health`, `/api/features` |

Detail request/response: [docs/API.md](docs/API.md)

## Menjalankan

Dengan Docker (semua fitur aktif):
```bash
docker compose up --build
```

Tanpa Docker:
```bash
python -m venv .venv
.venv\Scripts\Activate.ps1          # Windows PowerShell
# source .venv/bin/activate         # macOS/Linux
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Buka http://localhost:8000/docs untuk mencoba semua endpoint.

## Test

```bash
pytest -v
ruff check .
```

Test yang butuh LibreOffice/OCR/Ghostscript otomatis dilewati kalau programnya tidak ada di laptop. Di GitHub Actions semuanya dijalankan.

## Struktur

```
backend/
├── app/
│   ├── main.py          # entry point: CORS, error handler, router, janitor
│   ├── config.py        # environment variable
│   ├── routers/         # endpoint HTTP (validasi + respons)
│   ├── services/        # logika PDF
│   └── utils/           # file sementara, parser halaman, subprocess
├── tests/               # pytest
├── docs/                # API, deploy, konsep, panduan git
├── Dockerfile
└── docker-compose.yml
```

## Dokumentasi

- [Kontrak API untuk frontend](docs/API.md)
- [Deploy ke Render + Vercel](docs/DEPLOY.md)
- [Arsitektur & konsep](docs/KONSEP.md)
- [Panduan commit Git per milestone](docs/PANDUAN_GIT.md)