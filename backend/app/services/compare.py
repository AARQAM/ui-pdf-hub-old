"""Bandingkan teks dua PDF (diff sederhana per baris, seperti `git diff`)."""

import difflib
from pathlib import Path

from app.services.common import open_fitz

MAX_LINES = 20000  # batas supaya perbandingan tidak terlalu berat


def extract_lines(path: Path) -> list[str]:
    doc = open_fitz(path)
    try:
        lines: list[str] = []
        for page in doc:
            for line in page.get_text("text").splitlines():
                line = " ".join(line.split())  # rapikan spasi berlebih
                if line:
                    lines.append(line)
        return lines[:MAX_LINES]
    finally:
        doc.close()


def compare_pdfs(path_a: Path, path_b: Path) -> dict:
    a, b = extract_lines(path_a), extract_lines(path_b)
    matcher = difflib.SequenceMatcher(a=a, b=b, autojunk=False)

    changes = []
    stats = {"added": 0, "removed": 0, "changed": 0}
    for tag, a1, a2, b1, b2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        kind = {"insert": "added", "delete": "removed", "replace": "changed"}[tag]
        stats[kind] += max(a2 - a1, b2 - b1)
        changes.append(
            {
                "type": kind,
                "old_lines": a[a1:a2],
                "new_lines": b[b1:b2],
                "old_start": a1 + 1,
                "new_start": b1 + 1,
            }
        )

    return {
        "similarity": round(matcher.ratio() * 100, 2),  # persen kemiripan
        "identical": not changes,
        "lines_a": len(a),
        "lines_b": len(b),
        "stats": stats,
        "changes": changes,
    }
