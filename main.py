"""
main.py – Fázis 5: Interaktív Teszt Konzol

Parancsok:
  <szabad szöveg>  → Termék keresés
  ingest           → Adatbázis újra-ingeszció a tzpnf_db.csv-ből
  quit / exit / q  → Kilépés

Pipeline minden kereséskor:
  1. LLM kinyerés (test_deepseek_v4_extractor.py – DeepSeek API)
  2. Mértékegység normalizálás (normalizer.py)
  3. Vektoros keresés + Státusz Gép (search_engine.py)
  4. Formázott konzol kimenet
"""

import sys

from test_deepseek_v4_extractor import extract_query_params
from normalizer import normalize_query
from search_engine import run_search, get_model


# ──────────────────────────────────────────────────────────────────────────────
# Konzol UI segédfüggvények
# ──────────────────────────────────────────────────────────────────────────────

WIDE  = "═" * 60
THIN  = "─" * 60

STATUS_ICONS = {
    "MATCH":   "✅ MATCH    ",
    "VARIÁCIÓ": "🔄 VARIÁCIÓ",
}


def _fmt_size(size: list | None, unit: str | None) -> str:
    """Formázza a méret listát olvasható stringgé."""
    if not size:
        return "(nincs méret)"
    unit_str = f" {unit}" if unit else ""
    return str(size) + unit_str


def print_banner() -> None:
    print(f"\n{WIDE}")
    print("  🔎  TZPNF Termék Kereső Konzol  │  v1.0")
    print("  🤖  LLM Backend: DeepSeek API (deepseek-v4-flash)")
    print(WIDE)
    print("  Parancsok:")
    print("    <keresési szöveg>  →  Termék keresés")
    print("    ingest             →  Adatbázis újratöltés CSV-ből")
    print("    quit / exit / q    →  Kilépés")
    print(f"{WIDE}\n")


def print_extracted(extracted: dict, normalized: dict) -> None:
    """Az LLM által kinyert és normalizált adatokat nyomtatja ki."""
    print(f"\n{WIDE}")
    print("🔍 LLM által kinyert adatok:")
    print(f"   Márka      : {extracted.get('brand')      or '—'}")
    print(f"   Terméknév  : {extracted.get('product_name') or '—'}")
    print(f"   Szín       : {extracted.get('color')      or '—'}")
    print(f"   Méret      : {_fmt_size(normalized.get('size'), normalized.get('base_unit'))}")
    print(f"   Orig. egység: {extracted.get('unit') or '—'}")
    print(WIDE)


def print_results(results: list[dict]) -> None:
    """Formázottan nyomtatja a Top-3 találatot."""
    if not results:
        print("\n⚠️  Nem találtunk releváns terméket az adatbázisban.\n")
        return

    print(f"\n📦 Top {len(results)} Találat:\n")

    for i, item in enumerate(results, start=1):
        payload     = item["payload"]
        status      = item["status"]
        reason      = item["reason"]
        final_score = item["final_score"]

        icon       = STATUS_ICONS.get(status, status)
        reason_str = f"  ← {reason}" if reason else ""

        print(THIN)
        print(f"#{i}  [{icon}]   Pontszám: {final_score:.4f}{reason_str}")
        print(f"    Neve      : {payload.get('name', 'N/A')}")

        brand    = payload.get("brand")    or "—"
        color    = payload.get("color")    or "—"
        size     = payload.get("size",  [])
        base_unit = payload.get("base_unit", "")
        url      = payload.get("url",   "")

        print(f"    Márka     : {brand}  │  Szín: {color}  │  Méret: {_fmt_size(size, base_unit)}")
        if url:
            print(f"    URL       : {url}")

    print(f"\n{WIDE}\n")


# ──────────────────────────────────────────────────────────────────────────────
# Fő konzol loop
# ──────────────────────────────────────────────────────────────────────────────

def main() -> None:
    print_banner()

    # Embedding modell előtöltése indításkor (első keresés gyorsabb lesz)
    print("⏳ Embedding modell betöltése (ez az első indításkor lassabb lehet)...")
    try:
        get_model()
        print("✓ Modell kész.\n")
    except Exception as exc:
        print(f"⚠️  Modell betöltési hiba: {exc}")
        print("   Ellenőrizd az internet kapcsolatot vagy a model cache-t.\n")

    while True:
        try:
            raw_input_text = input("🔎  Keresés: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\n👋 Kilépés...\n")
            sys.exit(0)

        # Üres bemenet kihagyása
        if not raw_input_text:
            continue

        # ── Kilépési parancsok ────────────────────────────────────────────────
        if raw_input_text.lower() in ("quit", "exit", "q"):
            print("\n👋 Kilépés...\n")
            sys.exit(0)

        # ── Ingeszció parancs ─────────────────────────────────────────────────
        if raw_input_text.lower() == "ingest":
            try:
                from ingest import run_ingestion
                run_ingestion()
            except FileNotFoundError as exc:
                print(f"\n❌ CSV fájl nem található: {exc}\n")
            except Exception as exc:
                print(f"\n❌ Ingeszciós hiba: {exc}\n")
            continue

        # ── Keresési pipeline ─────────────────────────────────────────────────

        # 1. LLM kinyerés
        print("\n⏳ [1/3] DeepSeek LLM feldolgozás...")
        try:
            extracted = extract_query_params(raw_input_text)
        except Exception as exc:
            print(f"❌ LLM hiba: {exc}\n")
            continue

        # 2. Normalizálás
        normalized = normalize_query(extracted)
        print_extracted(extracted, normalized)

        # 3. Vektoros keresés + Státusz Gép
        print("⏳ [2/3] Vektoros keresés a Qdrantban...")
        try:
            results = run_search(raw_input_text, normalized)
        except Exception as exc:
            print(f"❌ Keresési hiba: {exc}")
            print("   Tipp: Futtasd az 'ingest' parancsot az adatbázis feltöltéséhez!\n")
            continue

        print("✓ [3/3] Értékelés kész.")
        print_results(results)


# ──────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    main()
