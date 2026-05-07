"""
test_brand_matcher.py – Brand Corrector tesztelő script

Közvetlenül teszteli a brand_matcher.py logikát az LLM nélkül.
Betölti a Qdrant cache-t és ellenőrzi a Substring + Fuzzy javítást.

Használat:
    C:\\Users\\kvasz\\anaconda3\\python.exe test_brand_matcher.py
"""

from brand_matcher import correct_brand, get_brand_count, load_brands_from_qdrant

# ──────────────────────────────────────────────────────────────────────────────
# Tesztesetek: (leírás, llm_brand, raw_query, várt_eredmény)
# ──────────────────────────────────────────────────────────────────────────────
# A "várt_eredmény" None-t jelent ha nem tudjuk pontosan (DB-től függ),
# de a tesztünk kiírja a kapott értéket, te döntöd el jó-e.
TEST_CASES = [
    {
        "desc":     "Klasszikus hiba: Baumacol termékvonal vs Baumit gyártó",
        "llm":      "Baumacol",
        "query":    "Baumit Baumacol Prémium fugázó taupe 2 kg",
        "expected": "Baumit",
    },
    {
        "desc":     "Helyes LLM kinyerés – nem szabad megváltosítani",
        "llm":      "Knauf",
        "query":    "Knauf W623 gipszkarton 12,5mm",
        "expected": "Knauf",
    },
    {
        "desc":     "Márka nélküli lekérdezés – None maradjon",
        "llm":      None,
        "query":    "homlokzati hőszigetelő lemez 10cm",
        "expected": None,
    },
    {
        "desc":     "Ravatherm substring keresés",
        "llm":      None,
        "query":    "Ravatherm XPS 300 SL 10 cm hőszigetelő lemez",
        "expected": "Ravatherm",
    },
    {
        "desc":     "Mapei substring – forgalmazó neve ne zavarjon",
        "llm":      "Mapei",
        "query":    "Mapei Adesilex P9 25kg",
        "expected": "Mapei",
    },
]

WIDE = "═" * 65
THIN = "─" * 65


def run_tests() -> None:
    print(f"\n{WIDE}")
    print("  🧪  Brand Matcher Teszt")
    print(WIDE)

    # Cache betöltés
    print("\n⏳ Márka cache betöltése a Qdrant-ból...")
    load_brands_from_qdrant()
    print(f"   ✓ {get_brand_count()} márka betöltve.\n")

    passed = 0
    failed = 0
    unknown = 0

    for i, tc in enumerate(TEST_CASES, 1):
        result = correct_brand(tc["llm"], tc["query"])
        expected = tc["expected"]

        if expected is None:
            if result is None:
                status = "✅ HELYES (None)"
                passed += 1
            else:
                status = f"❌ HIBÁS (várt: None, kapott: '{result}')"
                failed += 1
        elif result is not None and result.lower() == expected.lower():
            # Case-insensitive: DB nagybetűsen tárolhat (BAUMIT = Baumit)
            status = "✅ HELYES"
            passed += 1
        else:
            status = f"❌ HIBÁS (várt: '{expected}', kapott: '{result}')"
            failed += 1

        print(THIN)
        print(f"#{i} {status}")
        print(f"   Leírás   : {tc['desc']}")
        print(f"   LLM brand: {tc['llm']!r}")
        print(f"   Query    : {tc['query']}")
        print(f"   Eredmény : {result!r}")

    print(f"\n{WIDE}")
    print(f"📊 Összesítő: {passed} helyes | {failed} hibás | {unknown} ismeretlen")
    print(f"{WIDE}\n")

    # Extra: az első 20 márka kiírása a listából (diagnosztika)
    from brand_matcher import get_all_brands
    brands = get_all_brands()
    print("🔍 Leghosszabb 5 márka a cache-ben (substring prioritás):")
    for b in brands[:5]:
        print(f"   '{b}'  (len={len(b)})")
    print()


if __name__ == "__main__":
    run_tests()
