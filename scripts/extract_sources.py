#!/usr/bin/env python3
"""Extrait le texte brut des deux PDF sources (roman + dossier d'analyse).

Usage :
    pip install pypdf
    python scripts/extract_sources.py

Les PDF doivent se trouver dans le dossier ``sources/`` (ou à la racine du dépôt).
Le texte extrait est écrit dans ``sources/roman.txt`` et ``sources/dossier.txt``.
Ces fichiers servent ensuite à ``sync_data.py --verify`` pour contrôler que
chaque citation de ``data/content.json`` figure mot pour mot dans le roman.

⚠️  Les PDF et leurs extractions sont protégés par le droit d'auteur : ils sont
exclus du dépôt Git (voir .gitignore) et ne doivent jamais être publiés.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEARCH_DIRS = [ROOT / "sources", ROOT]

TARGETS = {
    "roman.txt": "Madelaine-avant-l",   # Madelaine-avant-l_aube.Sandrine-Collette.pdf
    "dossier.txt": "Dossier",           # Dossier Complet — Madelaine avant l'aube ...
}


def find_pdf(fragment: str) -> Path | None:
    for d in SEARCH_DIRS:
        if not d.exists():
            continue
        for pdf in sorted(d.glob("*.pdf")):
            if fragment.lower() in pdf.name.lower():
                return pdf
    return None


def extract(pdf: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:  # pragma: no cover
        sys.exit("pypdf n'est pas installé : pip install pypdf")
    reader = PdfReader(str(pdf))
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        pages.append(f"\n===== PAGE {i} =====\n" + (page.extract_text() or ""))
    return "".join(pages)


def main() -> int:
    out_dir = ROOT / "sources"
    out_dir.mkdir(exist_ok=True)
    ok = True
    for out_name, fragment in TARGETS.items():
        pdf = find_pdf(fragment)
        if pdf is None:
            print(f"✗ PDF introuvable pour « {fragment} » (placez-le dans sources/)")
            ok = False
            continue
        text = extract(pdf)
        (out_dir / out_name).write_text(text, encoding="utf-8")
        print(f"✓ {pdf.name} → sources/{out_name} ({len(text):,} caractères)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
