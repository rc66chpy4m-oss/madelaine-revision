#!/usr/bin/env python3
"""Valide data/content.json, vérifie les citations contre les sources PDF extraites,
et synchronise la base vers docs/data/content.json (+ version de cache SW).

Usage :
    python scripts/sync_data.py           # Valide + vérifie (si sources/ présent) + synchronise
    python scripts/sync_data.py --check   # Valide sans écrire dans docs/
    python scripts/sync_data.py --strict  # Échoue si sources/roman.txt est absent ou si une citation échoue
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_CONTENT = ROOT / "data" / "content.json"
DST_CONTENT = ROOT / "docs" / "data" / "content.json"
SW_PATH = ROOT / "docs" / "sw.js"
ROMAN_TXT = ROOT / "sources" / "roman.txt"
DOSSIER_TXT = ROOT / "sources" / "dossier.txt"


def normalize_for_match(text: str) -> str:
    """Normalise apostrophes, guillemets, tirets, césures PDF et espaces pour comparaison fidèle."""
    t = unicodedata.normalize("NFC", text)
    # Supprime les marqueurs de page ajoutés par extract_sources.py
    t = re.sub(r"===== PAGE \d+ =====", " ", t)
    # Répare les césures de fin de ligne issues du PDF (ex: "après-\nmidi" ou "après\ufffdmidi")
    t = t.replace("\ufffd", "-")
    t = re.sub(r"-\s*\n\s*", "-", t)
    # Unifie apostrophes et tirets
    t = t.replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")
    t = t.replace("\u2013", "-").replace("\u2014", "-")
    t = t.replace("\u00a0", " ").replace("\u202f", " ")
    # Réduit tous les blancs
    t = re.sub(r"\s+", " ", t).strip()
    return t


def parse_pages(raw: str) -> list[tuple[int, str]]:
    """Découpe un texte extrait en liste (num_page, texte_normalisé)."""
    parts = re.split(r"===== PAGE (\d+) =====", raw)
    pages: list[tuple[int, str]] = []
    for i in range(1, len(parts), 2):
        page_num = int(parts[i])
        page_text = normalize_for_match(parts[i + 1])
        pages.append((page_num, page_text))
    return pages


def find_quote_page(quote_text: str, full_norm: str, pages: list[tuple[int, str]]) -> tuple[bool, int | None]:
    """Vérifie qu'une citation existe mot pour mot dans le roman et retourne sa page PDF."""
    needle = normalize_for_match(quote_text)
    if not needle:
        return False, None
    found_full = needle.lower() in full_norm.lower()
    if not found_full:
        return False, None
    for page_num, page_norm in pages:
        if needle.lower() in page_norm.lower():
            return True, page_num
    # Peut chevaucher deux pages consécutives
    for idx in range(len(pages) - 1):
        combined = pages[idx][1] + " " + pages[idx + 1][1]
        if needle.lower() in combined.lower():
            return True, pages[idx][0]
    return True, None


def validate_schema(data: dict) -> list[str]:
    """Contrôle l'intégrité structurelle et pédagogique de content.json."""
    errors: list[str] = []

    required_top = [
        "meta",
        "parts",
        "lessons",
        "fiches",
        "characters",
        "symbols",
        "timeline",
        "quotes",
        "flashcards",
        "quiz",
    ]
    for key in required_top:
        if key not in data:
            errors.append(f"Clé racine manquante : '{key}'")
    if errors:
        return errors

    # Meta
    for mk in ("schema_version", "content_version", "title", "author", "epigraph"):
        if not data["meta"].get(mk):
            errors.append(f"meta.{mk} manquant ou vide")

    # Parts
    part_ids: set[str] = set()
    for p in data["parts"]:
        pid = p.get("id")
        if not pid or pid in part_ids:
            errors.append(f"ID de partie invalide ou dupliqué : {pid!r}")
        else:
            part_ids.add(pid)

    def check_unique_ids(items: list[dict], section: str) -> None:
        seen: set[str] = set()
        for idx, item in enumerate(items):
            iid = item.get("id")
            if not iid or not isinstance(iid, str):
                errors.append(f"{section}[{idx}] : id manquant")
            elif iid in seen:
                errors.append(f"{section} : id dupliqué '{iid}'")
            else:
                seen.add(iid)

    # Lessons (parcours de cours guidé)
    check_unique_ids(data["lessons"], "lessons")
    lesson_orders: list[int] = []
    for ls in data["lessons"]:
        lid = ls.get("id")
        if ls.get("part") not in part_ids:
            errors.append(f"lesson {lid} : part invalide '{ls.get('part')}'")
        for lk in ("order", "phase", "title", "subtitle", "objectives", "blocks", "key_points"):
            if not ls.get(lk):
                errors.append(f"lesson {lid} : '{lk}' manquant")
        if isinstance(ls.get("order"), int):
            lesson_orders.append(ls["order"])
        for mc in ls.get("mini_check", []):
            ch = mc.get("choices")
            ans = mc.get("answer")
            if not isinstance(ch, list) or len(ch) < 2 or not isinstance(ans, int) or not (0 <= ans < len(ch)):
                errors.append(f"lesson {lid} : mini_check invalide")
    if lesson_orders != list(range(1, len(lesson_orders) + 1)):
        errors.append("lessons : les numéros 'order' doivent être consécutifs de 1 à N")

    # Fiches
    check_unique_ids(data["fiches"], "fiches")
    for f in data["fiches"]:
        if not f.get("title") or not f.get("category"):
            errors.append(f"fiche {f.get('id')} : title ou category manquant")
        if f.get("part") and f["part"] not in part_ids:
            errors.append(f"fiche {f.get('id')} : part inconnue '{f['part']}'")
        secs = f.get("sections")
        if not isinstance(secs, list) or not secs:
            errors.append(f"fiche {f.get('id')} : sections vides")
        else:
            for s in secs:
                if not s.get("heading") or not s.get("text"):
                    errors.append(f"fiche {f.get('id')} : section incomplète")

    # Characters
    check_unique_ids(data["characters"], "characters")
    for ch in data["characters"]:
        for ck in ("name", "role", "group", "traits", "description", "trajectory"):
            if not ch.get(ck):
                errors.append(f"character {ch.get('id')} : '{ck}' manquant")

    # Symbols
    check_unique_ids(data["symbols"], "symbols")
    for sym in data["symbols"]:
        if not sym.get("title") or not sym.get("meaning"):
            errors.append(f"symbol {sym.get('id')} : title ou meaning manquant")

    # Timeline
    check_unique_ids(data["timeline"], "timeline")
    orders: list[int] = []
    for ev in data["timeline"]:
        if ev.get("part") not in part_ids:
            errors.append(f"timeline {ev.get('id')} : part invalide '{ev.get('part')}'")
        for tk in ("order", "period", "title", "description"):
            if ev.get(tk) in (None, ""):
                errors.append(f"timeline {ev.get('id')} : '{tk}' manquant")
        if isinstance(ev.get("order"), int):
            orders.append(ev["order"])
    if orders != list(range(1, len(orders) + 1)):
        errors.append("timeline : les numéros 'order' doivent être consécutifs de 1 à N")

    # Quotes
    check_unique_ids(data["quotes"], "quotes")
    for q in data["quotes"]:
        if q.get("part") not in part_ids:
            errors.append(f"quote {q.get('id')} : part invalide '{q.get('part')}'")
        for qk in ("speaker", "text", "context", "theme"):
            if not q.get(qk):
                errors.append(f"quote {q.get('id')} : '{qk}' manquant")

    # Flashcards
    check_unique_ids(data["flashcards"], "flashcards")
    for fc in data["flashcards"]:
        for fk in ("category", "front", "back"):
            if not fc.get(fk):
                errors.append(f"flashcard {fc.get('id')} : '{fk}' manquant")

    # Quiz
    check_unique_ids(data["quiz"], "quiz")
    for qz in data["quiz"]:
        qid = qz.get("id")
        if qz.get("part") not in part_ids:
            errors.append(f"quiz {qid} : part invalide '{qz.get('part')}'")
        if qz.get("difficulty") not in (1, 2, 3):
            errors.append(f"quiz {qid} : difficulty doit être 1, 2 ou 3")
        choices = qz.get("choices")
        ans = qz.get("answer")
        if not isinstance(choices, list) or len(choices) < 2:
            errors.append(f"quiz {qid} : au moins 2 choix requis")
        elif not isinstance(ans, int) or not (0 <= ans < len(choices)):
            errors.append(f"quiz {qid} : answer ({ans!r}) hors bornes")
        if not qz.get("question") or not qz.get("explanation"):
            errors.append(f"quiz {qid} : question ou explanation manquante")
        if qz.get("source") not in ("roman", "dossier"):
            errors.append(f"quiz {qid} : source doit être 'roman' ou 'dossier'")

    return errors


def verify_quotes_against_roman(data: dict, update_pages: bool = False) -> tuple[int, list[str]]:
    """Vérifie chaque citation dans sources/roman.txt. Retourne (nb_ok, erreurs)."""
    raw = ROMAN_TXT.read_text(encoding="utf-8")
    full_norm = normalize_for_match(raw)
    pages = parse_pages(raw)

    ok_count = 0
    missing: list[str] = []
    for q in data["quotes"]:
        found, page = find_quote_page(q["text"], full_norm, pages)
        if found:
            ok_count += 1
            if update_pages and page is not None:
                q["page"] = page
        else:
            missing.append(f"  - [{q['id']}] « {q['text']} »")
    for ls in data.get("lessons", []):
        for idx, blk in enumerate(ls.get("blocks", [])):
            if blk.get("kind") == "quote":
                found, _ = find_quote_page(blk["text"], full_norm, pages)
                if found:
                    ok_count += 1
                else:
                    missing.append(f"  - [lesson {ls['id']}#{idx}] « {blk['text']} »")
    return ok_count, missing


def update_sw_cache_version(content_bytes: bytes) -> bool:
    """Met à jour le hash de version dans docs/sw.js pour invalider le cache PWA."""
    if not SW_PATH.exists():
        return False
    digest = hashlib.sha256(content_bytes).hexdigest()[:8]
    sw_text = SW_PATH.read_text(encoding="utf-8")
    new_sw, count = re.subn(
        r"const CACHE_VERSION = '[^']+';",
        f"const CACHE_VERSION = 'madelaine-{digest}';",
        sw_text,
        count=1,
    )
    if count and new_sw != sw_text:
        SW_PATH.write_text(new_sw, encoding="utf-8")
        return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Valide et synchronise data/content.json")
    parser.add_argument("--check", action="store_true", help="Valide uniquement sans écrire dans docs/")
    parser.add_argument("--strict", action="store_true", help="Exige sources/roman.txt pour vérifier les citations")
    parser.add_argument("--stamp-pages", action="store_true", help="Inscrit les numéros de page PDF dans data/content.json")
    args = parser.parse_args()

    if not SRC_CONTENT.exists():
        print(f"✗ Fichier introuvable : {SRC_CONTENT}", file=sys.stderr)
        return 1

    try:
        data = json.loads(SRC_CONTENT.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"✗ JSON invalide dans {SRC_CONTENT} : {exc}", file=sys.stderr)
        return 1

    # 1. Validation du schéma
    errors = validate_schema(data)
    if errors:
        print("✗ Erreurs de validation dans data/content.json :", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("✓ Schéma de data/content.json valide")

    # 2. Vérification verbatim des citations contre le roman extrait
    if ROMAN_TXT.exists():
        ok_count, missing = verify_quotes_against_roman(data, update_pages=args.stamp_pages)
        lesson_quotes = sum(
            1
            for ls in data.get("lessons", [])
            for blk in ls.get("blocks", [])
            if blk.get("kind") == "quote"
        )
        total_q = len(data["quotes"]) + lesson_quotes
        if missing:
            print(f"✗ {len(missing)}/{total_q} citation(s) introuvable(s) mot pour mot dans sources/roman.txt :", file=sys.stderr)
            for m in missing:
                print(m, file=sys.stderr)
            return 1
        print(f"✓ Citations vérifiées mot pour mot dans le roman : {ok_count}/{total_q}")
        if args.stamp_pages and not args.check:
            SRC_CONTENT.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print("✓ Numéros de page PDF inscrits dans data/content.json")
    elif args.strict:
        print("✗ sources/roman.txt absent (exécutez scripts/extract_sources.py)", file=sys.stderr)
        return 1
    else:
        print("ℹ sources/roman.txt absent — vérification verbatim des citations ignorée")

    # Statistiques de contenu
    print(
        "  Statistiques : "
        f"{len(data['lessons'])} leçons de cours · "
        f"{len(data['fiches'])} fiches · "
        f"{len(data['characters'])} personnages · "
        f"{len(data['symbols'])} symboles · "
        f"{len(data['timeline'])} événements · "
        f"{len(data['quotes'])} citations · "
        f"{len(data['flashcards'])} flashcards · "
        f"{len(data['quiz'])} questions de quiz"
    )

    # 3. Synchronisation vers docs/data/content.json
    if args.check:
        if DST_CONTENT.exists():
            src_bytes = SRC_CONTENT.read_bytes()
            dst_bytes = DST_CONTENT.read_bytes()
            if src_bytes != dst_bytes:
                print("✗ docs/data/content.json n'est pas synchronisé avec data/content.json", file=sys.stderr)
                return 1
            print("✓ docs/data/content.json est synchronisé")
        else:
            print("✗ docs/data/content.json manquant", file=sys.stderr)
            return 1
        return 0

    DST_CONTENT.parent.mkdir(parents=True, exist_ok=True)
    formatted = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    # S'assure que source et destination sont strictement identiques (même formatage)
    SRC_CONTENT.write_bytes(formatted)
    DST_CONTENT.write_bytes(formatted)
    print(f"✓ Synchronisé → {DST_CONTENT.relative_to(ROOT)} ({len(formatted):,} octets)")

    if update_sw_cache_version(formatted):
        print(f"✓ Version de cache mise à jour dans {SW_PATH.relative_to(ROOT)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
