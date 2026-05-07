"""
brand_matcher.py – Brand Corrector Post-Processor

Qdrant-alapú márka cache + Substring/Fuzzy brand javítás.

Logika:
  1. Induláskor egyszer betölti az összes egyedi márkát a Qdrant-ból (scroll)
  2. RAM cache-ben tárolja (eredeti eset + lowercase párhuzamosan)
  3. correct_brand(llm_brand, raw_query) függvény:
       a) Strict substring keresés (\b word boundary)
       b) Magyar ragozás kezelése: prefix-match + ragvégződés-ellenőrzés
          (pl. "Boscht" → "Bosch", "Knaufnak" → "Knauf")
       c) Fuzzy fallback: az llm_brand legközelebb melyik márkához?
       d) Ha egyik sem elég megbízható → None (ne szűrjünk rosszul)
"""

from __future__ import annotations

import re

from rapidfuzz import fuzz, process

from config import QDRANT_COLLECTION_NAME, QDRANT_PATH
from search_engine import get_client


# ──────────────────────────────────────────────────────────────────────────────
# Konfiguráció
# ──────────────────────────────────────────────────────────────────────────────

FUZZY_SCORE_CUTOFF: int = 82   # Minimum rapidfuzz WRatio score a fuzzy fallbackhoz
SCROLL_BATCH_SIZE:  int = 500  # Qdrant scroll batch mérete rekordokban

# Magyar ragozási végződések (tipikus esetragok és névutók)
# Ezek után a márkanév töve után következhetnek a query-ben
_HU_SUFFIXES: re.Pattern = re.compile(
    r'^[aáeéioóöőuúüű]?'   # összekötő magánhangzó (opcionális)
    # Kibővítve a -val/-vel hasonult formáival (tal/tel, fal/fel, sal/sel, dal/del, stb.)
    r'(t|nak|nek|ban|ben|ba|be|ból|ből|ra|re|ról|ről|hoz|hez|höz|val|vel|tal|tel|fal|fel|sal|sel|dal|del|nal|nel|ral|rel|kal|kel|tól|től|nál|nél|ig|ért|ként)?'
    r'(\s|$)',              # utána szóköz vagy sor vége
    re.IGNORECASE,
)


# ──────────────────────────────────────────────────────────────────────────────
# RAM Cache – egyszer töltjük be, futás közben nem változik
# ──────────────────────────────────────────────────────────────────────────────

_brands_orig:  list[str] = []  # Eredeti formátum, pl. ["Baumit", "Knauf", ...]
_brands_lower: list[str] = []  # Lowercase verzió a matchinghez
_cache_loaded: bool = False


def load_brands_from_qdrant() -> None:
    """
    Egyszer fut le induláskor (lazy init a correct_brand() első hívásakor).

    Végigmegy az összes Qdrant ponton scroll-lal, kinyeri az egyedi
    'brand' értékeket, normalizálja és hossz szerint rendezi őket.
    Az eredményt globális változókba menti (RAM cache).
    """
    global _brands_orig, _brands_lower, _cache_loaded

    if _cache_loaded:
        return

    client = get_client()
    unique_brands: set[str] = set()
    offset = None

    while True:
        results, next_offset = client.scroll(
            collection_name=QDRANT_COLLECTION_NAME,
            limit=SCROLL_BATCH_SIZE,
            offset=offset,
            with_payload=["brand"],
            with_vectors=False,
        )

        for point in results:
            brand = (point.payload or {}).get("brand")
            if brand and isinstance(brand, str) and brand.strip():
                unique_brands.add(brand.strip())

        if next_offset is None:
            break
        offset = next_offset

    # Rendezés: hosszabb (specifikusabb) nevek előre
    # → "Weber Terranova" megelőzi a "Weber"-t a substring keresésnél
    sorted_orig  = sorted(unique_brands, key=len, reverse=True)
    sorted_lower = [b.lower() for b in sorted_orig]

    _brands_orig  = sorted_orig
    _brands_lower = sorted_lower
    _cache_loaded = True

    print(f"   [BrandMatcher] ✓ {len(_brands_orig)} egyedi márka betöltve a cache-be.")


def get_brand_count() -> int:
    """Visszaadja a cache-ben lévő márkák számát (diagnosztikához)."""
    return len(_brands_orig)


def get_all_brands() -> list[str]:
    """Visszaadja az összes ismert márkát (eredeti formátumban)."""
    return list(_brands_orig)


# ──────────────────────────────────────────────────────────────────────────────
# Magyar ragozás segédfüggvény
# ──────────────────────────────────────────────────────────────────────────────

def _matches_with_hungarian_inflection(brand_lower: str, query_lower: str) -> bool:
    """
    Ellenőrzi, hogy a query tartalmazza-e a brand ragozott formáját.

    Példák:
        "Bosch"  → "boscht"       (tárgyeset)
        "Knauf"  → "knaufnak"     (részeseset)
        "Baumit" → "baumittal"    (eszközhatározó)
        "Hilti"  → "hiltivel"     (eszközhatározó)

    Stratégia:
        1. Keresés a query-ben: brand_lower + max 4 extra char + szóhatár
        2. Ha talál: a suffix-et ellenőrizzük a _HU_SUFFIXES regex-szel
    """
    # Regex: brand_lower után szó-belső karakter-sorozat, majd szóhatár
    pattern = re.compile(
        re.escape(brand_lower) + r'([a-záéíóöőüű]{0,4})(?:\s|$|[^a-záéíóöőüű])',
        re.IGNORECASE,
    )
    match = pattern.search(query_lower)
    if not match:
        return False

    suffix = match.group(1)  # A brand után következő végződés
    return bool(_HU_SUFFIXES.match(suffix))


# ──────────────────────────────────────────────────────────────────────────────
# Brand javító függvény
# ──────────────────────────────────────────────────────────────────────────────

def correct_brand(llm_brand: str | None, raw_query: str) -> str | None:
    """
    Az LLM által kinyert brand-et javítja az ismert márkák listája alapján.

    Stratégia (prioritás sorrendben):
      1. STRICT SUBSTRING: A raw_query tartalmaz-e ismert márkát word boundary-vel?
         (hosszabb nevek előnyt élveznek a rendezés miatt)
      2. HUNGARIAN INFLECTION: Ragozott forma felismerése (pl. "Boscht" → "Bosch")
      3. FUZZY: Az llm_brand legalább FUZZY_SCORE_CUTOFF%-ban hasonlít
         valamelyik ismert márkához?
      4. FALLBACK: Visszaadja None-t (jobb nem szűrni, mint rosszul szűrni)

    Paraméterek:
        llm_brand: Az LLM által kinyert márka (lehet None)
        raw_query: Az eredeti nyers lekérdezési szöveg

    Visszatérési érték:
        str: A javított márka eredeti (DB-beli) formátumban, pl. "Baumit"
        None: Ha nem sikerült megbízhatóan azonosítani
    """
    # Lazy cache betöltés
    if not _cache_loaded:
        load_brands_from_qdrant()

    if not _brands_lower:
        # Cache üres → ingeszció még nem futott, visszaadjuk az LLM értékét
        return llm_brand

    query_lower = raw_query.strip().lower()

    # ── 1. Strict Substring keresés (szóhatár-ellenőrzéssel) ─────────────────
    # \b word boundary: az "OK" márka ne egyezzen a "homl**ok**zati"-ban
    for orig, lower in zip(_brands_orig, _brands_lower):
        pattern = r'\b' + re.escape(lower) + r'\b'
        if re.search(pattern, query_lower):
            return orig  # Eredeti formátum a cache-ből

    # ── 2. Magyar ragozás felismerése ─────────────────────────────────────────
    # Pl. "Boscht", "Knaufnak", "Baumittal" → visszaadja az eredeti márkát
    for orig, lower in zip(_brands_orig, _brands_lower):
        if _matches_with_hungarian_inflection(lower, query_lower):
            return orig

    # ── 3. Fuzzy fallback az LLM brand-en ────────────────────────────────────
    # Pl. llm_brand="Baumacol" → legközelebbi ismert márka melyik?
    if llm_brand:
        llm_lower = llm_brand.strip().lower()
        result = process.extractOne(
            llm_lower,
            _brands_lower,
            scorer=fuzz.WRatio,
            score_cutoff=FUZZY_SCORE_CUTOFF,
        )
        if result:
            _matched_lower, _score, idx = result
            return _brands_orig[idx]  # Eredeti formátum a cache-ből

    # ── 4. Nem sikerült azonosítani → biztonságos None ────────────────────────
    return None
