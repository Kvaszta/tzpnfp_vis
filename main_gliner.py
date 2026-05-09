"""
main_gliner.py – Standalone tesztelő konzol a GLiNER extractor-hoz

Ez a fájl TELJESEN FÜGGETLEN a main.py-tól. Ugyanazt a keresési
pipeline-t futtatja (search_engine, normalizer stb.), DE az LLM kinyerés
lépésében az extractor.py helyett az extractor_gliner.py-t használja.

Futtatás:
    python main_gliner.py

Parancsok:
    <keresési szöveg>  →  Termék keresés GLiNER extractorral
    compare <szöveg>   →  Összehasonlítja a DeepSeek és GLiNER kinyerők eredményét
    url <ngrok_url>    →  Átállítja a GLiNER API URL-jét (futás közben)
    quit / exit / q    →  Kilépés
"""

from __future__ import annotations

import sys
import os

# ──────────────────────────────────────────────────────────────────────────────
# Szélesség és formázás (ugyanaz mint a main.py-ban)
# ──────────────────────────────────────────────────────────────────────────────

WIDE = "═" * 60

_STATUS_ICONS = {
    "MATCH":   "✅ MATCH    ",
    "VARIÁCIÓ": "🔄 VARIÁCIÓ",
    "NEM MATCH": "❌ NEM MATCH",
}


def _fmt_size(size: list, base_unit: str) -> str:
    if not size:
        return "(nincs méret)"
    return f"[{', '.join(str(s) for s in size)}] {base_unit}".strip()


def _print_extracted(extracted: dict, normalized: dict) -> None:
    size_list  = normalized.get("size")
    base_unit  = normalized.get("base_unit") or ""
    orig_unit  = extracted.get("unit") or "—"
    size_str   = _fmt_size(size_list, base_unit) if size_list else "(nincs méret)"

    print(f"\n{WIDE}")
    print(f"🔍 GLiNER által kinyert adatok:")
    print(f"   Márka      : {extracted.get('brand') or '—'}")
    print(f"   Terméknév  : {extracted.get('product_name') or '—'}")
    print(f"   Modellszám : {extracted.get('model_number') or '—'}")
    print(f"   Szín       : {extracted.get('color') or '—'}")
    print(f"   Méret      : {size_str}")
    print(f"   Orig. egység: {orig_unit}")
    print(f"{WIDE}")


def _print_results(results: list) -> None:
    if not results:
        print("\n❌ Nincs találat.\n")
        return

    print(f"\n📦 Top {len(results)} Találat:\n")
    for i, res in enumerate(results, 1):
        status  = res.get("status",      "NEM MATCH")
        score   = res.get("final_score", 0.0)
        reason  = res.get("reason",      "")
        payload = res.get("payload",     {})
        icon    = _STATUS_ICONS.get(status, status)

        reason_str = f"  ← {reason}" if reason else ""
        print(f"{'─'*60}")
        print(f"#{i}  [{icon}]   Pontszám: {score:.4f}{reason_str}")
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
# Összehasonlító mód
# ──────────────────────────────────────────────────────────────────────────────

def _compare_extractors(raw_text: str) -> None:
    """Egymás mellé teszi a DeepSeek és a GLiNER kinyerő eredményét."""
    from extractor import extract_query_params as deepseek_extract
    from extractor_gliner import extract_query_params_gliner as gliner_extract

    print(f"\n{'─'*60}")
    print(f"  ÖSSZEHASONLÍTÁS: '{raw_text}'")
    print(f"{'─'*60}")

    # DeepSeek
    print("\n🤖 DeepSeek (LLM):")
    try:
        ds_result = deepseek_extract(raw_text)
        for k, v in ds_result.items():
            print(f"   {k:<15}: {v}")
    except Exception as e:
        print(f"   ❌ Hiba: {e}")

    # GLiNER
    print("\n🧠 GLiNER (NER):")
    try:
        gl_result = gliner_extract(raw_text)
        for k, v in gl_result.items():
            print(f"   {k:<15}: {v}")
    except Exception as e:
        print(f"   ❌ Hiba: {e}")

    print(f"\n{'─'*60}\n")


# ──────────────────────────────────────────────────────────────────────────────
# Keresési pipeline GLiNER extractorral
# ──────────────────────────────────────────────────────────────────────────────

def _run_gliner_search(raw_input_text: str) -> None:
    from extractor_gliner import extract_query_params_gliner
    from normalizer import normalize_query
    from search_engine_gliner import run_search_gliner   # ← GLiNER-specifikus motor

    print(f"\n⏳ [1/3] GLiNER feldolgozás...")
    try:
        extracted = extract_query_params_gliner(raw_input_text)
    except Exception as exc:
        print(f"\n❌ GLiNER API hiba: {exc}")
        print(f"   Ellenőrizd az ngrok URL-t és hogy fut-e a GLiNER szerver!\n")
        return

    normalized = normalize_query(extracted)
    _print_extracted(extracted, normalized)

    print(f"⏳ [2/3] Vektoros keresés a Qdrantban...")
    try:
        results = run_search_gliner(raw_input_text, normalized)
    except Exception as exc:
        print(f"\n❌ Keresési hiba: {exc}\n")
        return

    print(f"✓ [3/3] Értékelés kész.")
    _print_results(results)


# ──────────────────────────────────────────────────────────────────────────────
# Fő konzol loop
# ──────────────────────────────────────────────────────────────────────────────

def main() -> None:
    import extractor_gliner as gliner_module
    from search_engine import get_model

    print(f"\n{WIDE}")
    print(f"  🧠  TZPNF GLiNER Tesztelő Konzol")
    print(f"  🔗  GLiNER URL: {gliner_module.GLINER_URL}")
    print(f"{WIDE}")
    print("  Parancsok:")
    print("    <keresési szöveg>      →  Termék keresés GLiNER extractorral")
    print("    compare <szöveg>       →  DeepSeek vs GLiNER összehasonlítás")
    print("    url <ngrok_url>        →  GLiNER URL frissítése futás közben")
    print("    quit / exit / q        →  Kilépés")
    print(f"{WIDE}\n")

    # Embedding modell előtöltése
    print("⏳ Embedding modell betöltése...")
    try:
        get_model()
        print("✓ Modell kész.\n")
    except Exception as exc:
        print(f"⚠️  Modell betöltési hiba: {exc}\n")

    while True:
        try:
            raw_input_text = input("🧠  GLiNER Keresés: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\n👋 Kilépés...\n")
            sys.exit(0)

        if not raw_input_text:
            continue

        # ── Kilépés ───────────────────────────────────────────────────────────
        if raw_input_text.lower() in ("quit", "exit", "q"):
            print("\n👋 Kilépés...\n")
            sys.exit(0)

        # ── URL frissítés futás közben ────────────────────────────────────────
        if raw_input_text.lower().startswith("url "):
            new_url = raw_input_text[4:].strip().rstrip("/")
            gliner_module.GLINER_URL = new_url
            print(f"✓ GLiNER URL frissítve: {new_url}\n")
            continue

        # ── Összehasonlítás mód ───────────────────────────────────────────────
        if raw_input_text.lower().startswith("compare "):
            query = raw_input_text[8:].strip()
            if query:
                _compare_extractors(query)
            continue

        # ── Normál keresés GLiNER-rel ─────────────────────────────────────────
        _run_gliner_search(raw_input_text)


if __name__ == "__main__":
    main()
