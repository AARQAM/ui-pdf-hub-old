# UI PDF Hub

Kumpulan alat PDF gratis untuk mahasiswa Universitas Indonesia: gabung, pisah, kompres, OCR, Word ke PDF, watermark, sensor, kunci, dan lainnya. Terinspirasi dari layanan PDF online, tetapi dibuat khusus untuk kebutuhan tugas kuliah, tanpa menyimpan file user.

![Backend CI](https://github.com/AARQAM/ui-pdf-hub/actions/workflows/backend-ci.yml/badge.svg)

## Tim

| Nama | NPM | Peran |
|---|---|
| Andi Arqam Mujahid | 2606748055 | Backend (Python/FastAPI), Docker, deployment |
| Vincenzo Leon Simatupang | 2606806194 | Frontend, desain UI/UX |

## Arsitektur singkat

- `frontend/`: website, di-deploy ke Vercel
- `backend/`: API Python FastAPI di dalam Docker (LibreOffice, OCRmyPDF, Tesseract, Ghostscript, qpdf), di-deploy ke Render

Penjelasan lengkap: [backend/docs/KONSEP.md](backend/docs/KONSEP.md)

## Demo

- Website: https://ui-pdf-hub.vercel.app (soon)
- API docs: https://ui-pdf-hub-api.onrender.com/docs (soon)
- Video: <TBA>