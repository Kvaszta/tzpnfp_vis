"""
search_engine_gliner.py – GLiNER-optimalizált Keresési Motor

A search_engine.py-val PÁRHUZAMOS megoldás, kizárólag a GLiNER extractor
kimenetéhez igazítva. A meglévő search_engine.py VÁLTOZATLAN marad.

GLiNER által ismert limitációk (és kezelési stratégiájuk):
  1. NEM ad vissza színt      → a szín-összehasonlítás ki van kapcsolva
  2. A unit mező megbízhatatlan (pl. "szilikon", "karamell" kerülhet oda)
     → csak engedélyezett (whitelist) egységeket fogadunk el
  3. A size mező általában helyes (szám), de az egység nélküli méret
     összehasonlítás normalizálás nélkül nem megbízható
     → ha az egység érvénytelen, a méretet sem hasonlítjuk össze,
       de nem is büntetjük

Döntési mátrix (GLiNER specifikus):
  ┌─────────────────────────────────────────────┬───────────┐
  │ Feltétel                                    │ Státusz   │
  ├─────────────────────────────────────────────┼───────────┤
  │ Vektor score < BASE_SCORE_THRESHOLD         │ NEM MATCH │
  │ Márka ismert ÉS ütközik                     │ NEM MATCH │
  │ Módellszám nem egyezik (strict)             │ VARIÁCIÓ  │
  │ Méret érvényes egységgel ÉS eltér           │ VARIÁCIÓ  │
  │ Terméknév WRatio < 80 (összetett szó)       │ VARIÁCIÓ  │
  │ Minden egyezik (vagy null a GLiNER-nél)     │ MATCH     │
  └─────────────────────────────────────────────┴───────────┘

Bónusz pontok:
  Márka egyezés      : +0.05
  Modellszám egyezés : +0.20
  Terméknév egyezés  : +0.10  (WRatio > 85)
  Méret egyezés      : +0.10  (csak érvényes egységnél)
  (Szín: kihagyva – GLiNER nem nyeri ki)
"""

from __future__ import annotations

import re
from rapidfuzz import fuzz
from qdrant_client.models import ScoredPoint

# A search_engine.py meglévő infrastruktúráját használjuk (kliensek, vektorok stb.)
from search_engine import (
    run_vector_search,
    _get_known_brands,
    _clean_model,
    _sizes_match,
    BASE_SCORE_THRESHOLD,
)


# ──────────────────────────────────────────────────────────────────────────────
# Érvényes mértékegységek whitelist-je (GLiNER unit validáció)
# ──────────────────────────────────────────────────────────────────────────────

# Ha a GLiNER által kinyert unit NEM szerepel ebben a listában,
# akkor érvénytelennek tekintjük (pl. "szilikon", "karamell") és kihagyjuk.
_VALID_UNITS: frozenset[str] = frozenset({
    # Hosszúság
    "mm", "cm", "dm", "m", "fm", "coll", "col", "inch",
    # Tömeg
    "g", "dkg", "kg", "t",
    # Térfogat
    "ml", "dl", "l", "liter", "litre", "m3",
    # Terület
    "m2", "cm2", "mm2", "nm", "nm2",
    # Darabszám
    "db", "szett", "set", "karton", "csomag", "pár", "par",
    # Kapcsoló / keret kiosztások
    "es", "os", "ös", "as",
    # Elektromos
    "w", "kw", "kwh", "v", "a",
})


def _is_valid_unit(unit: str | None) -> bool:
    """True, ha az egység szerepel az engedélyezett whitelist-en."""
    if not unit:
        return False
    return unit.strip().lower() in _VALID_UNITS


# ──────────────────────────────────────────────────────────────────────────────
# GLiNER-specifikus döntési mátrix
# ──────────────────────────────────────────────────────────────────────────────

def evaluate_candidate_gliner(
    candidate: ScoredPoint,
    normalized_query: dict,
    raw_text: str = "",
) -> tuple[str, str, float]:
    """
    Egy Qdrant találatot értékel a GLiNER-optimalizált döntési mátrix alapján.

    Visszaad: (státusz, ok_szöveg, végső_pontszám)
        státusz      : "MATCH" | "VARIÁCIÓ" | "NEM MATCH"
        ok_szöveg    : az eltérés leírása (VARIÁCIÓ esetén), vagy ""
        végső_pontszám: vektor score + bónuszok
    """
    vector_score: float  = candidate.score
    payload: dict        = candidate.payload or {}

    # ── 0. Hard Filter: alacsony vektor hasonlóság ─────────────────────────────
    if vector_score < BASE_SCORE_THRESHOLD:
        return "NEM MATCH", "Túl alacsony vektor hasonlóság", vector_score

    # ── 0.5. Anti-Generic Guardrail ────────────────────────────────────────────
    # Ha semmit sem sikerült kinyerni (sem márka, sem modell, sem méret),
    # a találat soha nem lehet garantált MATCH.
    query_brand_pre  = normalized_query.get("brand")
    query_model_pre  = normalized_query.get("model_number")
    query_size_pre   = normalized_query.get("size")

    # Megjegyzés: a szín szándékosan ki van hagyva (GLiNER nem adja)
    is_generic_query = (
        not query_brand_pre
        and not query_model_pre
        and not query_size_pre
    )
    if is_generic_query:
        return (
            "VARIÁCIÓ",
            "Általános keresés (csak terméknév). Kérjük pontosítson márkával, modellel vagy mérettel!",
            vector_score,
        )

    # ── Lekérdezési adatok ────────────────────────────────────────────────────
    query_brand        = normalized_query.get("brand")
    query_model        = normalized_query.get("model_number")
    query_size         = normalized_query.get("size")         # list[float] | None
    query_base_unit    = normalized_query.get("base_unit")    # str | None (normalizált)
    query_product_name = normalized_query.get("product_name") # str | None

    # Payload adatok
    payload_brand     = payload.get("brand",     "") or ""
    payload_name      = payload.get("name",      "") or ""
    payload_size      = payload.get("size",      []) or []
    payload_base_unit = payload.get("base_unit", "") or ""

    # ── 1. Hard Filter: Márkaütközés és Ismeretlen Márka ──────────────────────
    if query_brand:
        q_brand_lower = query_brand.strip().lower()
        # Ha a kért márka egyáltalán nem létezik az adatbázisunkban, az biztosan NEM MATCH
        if q_brand_lower not in _get_known_brands():
            return "NEM MATCH", f"Ismeretlen márka a keresésben: '{query_brand}'", vector_score
            
        if payload_brand:
            p_brand_lower = payload_brand.strip().lower()
            if q_brand_lower != p_brand_lower:
                return "NEM MATCH", f"Márka eltérés: kért '{query_brand}', talált '{payload_brand}'", vector_score

    # ── Bónuszok és hibalista ─────────────────────────────────────────────────
    bonus: float     = 0.0
    reasons: list[str] = []

    # Márka egyezés bónusz
    if query_brand and payload_brand:
        if query_brand.strip().lower() == payload_brand.strip().lower():
            bonus += 0.05

    # ── 1.2. Hiányzó márka biztonsági szűrő ────────────────────────────────────
    if not query_brand and payload_brand:
        reasons.append(f"Ismeretlen márka a keresésben (ajánlott: {payload_brand})")
    elif query_brand and not payload_brand:
        if query_brand.strip().lower() not in payload_name.lower():
            reasons.append(f"Kért márka ({query_brand}), de a terméknek nincs márkája megadva")

    # ── 1.5. Modellszám vizsgálat ─────────────────────────────────────────────
    if query_model and payload_name:
        q_model_clean = _clean_model(query_model)
        p_name_clean  = _clean_model(payload_name)

        if q_model_clean in p_name_clean:
            bonus += 0.20
        else:
            partial = fuzz.partial_ratio(q_model_clean, p_name_clean)
            if partial < 90:
                reasons.append(f"Eltérő modellszám (kért: {query_model})")

    # ── 2. Méret vizsgálat (GLiNER-specifikus: csak érvényes egységnél) ────────
    # GLiNER sokszor szót (pl. "szilikon", "karamell") ad unitként.
    # Ha az egység nem whitelist-en van, kihagyjuk az egész méret-összehasonlítást.
    unit_is_valid = _is_valid_unit(query_base_unit)

    if query_size and payload_size and unit_is_valid:
        if (query_base_unit and payload_base_unit
                and query_base_unit != payload_base_unit):
            reasons.append(
                f"Eltérő mértékegység (kért: {query_base_unit}, "
                f"termék: {payload_base_unit})"
            )
        elif not _sizes_match(query_size, payload_size):
            reasons.append("Eltérő méret")
        else:
            bonus += 0.10
    elif query_size and payload_size and not unit_is_valid:
        # Érvénytelen egység: a méret számát megpróbáljuk közvetlenül összevetni
        # a payload méretével (ha ugyanolyan mértékrendszerben vannak).
        # Ha egyeznek, bónusz jár; ha nem, NEM büntetünk (bizonytalan egység miatt).
        if _sizes_match(query_size, payload_size):
            bonus += 0.10   # A szám egyezik, még ha az egység kérdéses is
        # else: hallgatunk – nem büntetünk, mert az egység megbízhatatlan

    # ── 3. Szín (Visszaállítva, miután beépült a GLiNER color label) ──────────
    query_color       = normalized_query.get("color")
    payload_color     = payload.get("color", "") or ""

    from search_engine import _colors_match
    if query_color:
        if _colors_match(query_color, payload_color):
            bonus += 0.05
        else:
            reasons.append("Eltérő szín")

    # ── 4. Terméknév bónusz & Védővonal (Semantic Trap Guard) ─────────────────
    if query_product_name and payload_name:
        q_name_clean = query_product_name.lower().replace(" ", "")
        p_name_clean = payload_name.lower().replace(" ", "")
        w_ratio = fuzz.WRatio(q_name_clean, p_name_clean)

        if w_ratio > 85:
            bonus += 0.10
        elif w_ratio < 80:
            return "NEM MATCH", f"Eltérő terméktípus (kért: {query_product_name})", vector_score

    # ── Végső döntés ──────────────────────────────────────────────────────────
    final_score = vector_score + bonus

    if reasons:
        return "VARIÁCIÓ", ", ".join(reasons), final_score

    return "MATCH", "", final_score


# ──────────────────────────────────────────────────────────────────────────────
# Teljes keresési pipeline GLiNER extractorral
# ──────────────────────────────────────────────────────────────────────────────

def run_search_gliner(
    raw_text: str,
    normalized_query: dict,
    top_n: int = 3,
) -> list[dict]:
    """
    GLiNER-optimalizált keresési pipeline.

    A search_engine.run_search()-sel azonos szerepű függvény, de:
    - evaluate_candidate_gliner()-t használja a döntési mátrixhoz
    - Nem büntet hiányzó szín miatt
    - Érvénytelen egységek esetén kihagyja a méret-összehasonlítást

    Visszatér: lista max. top_n elemmel, státusz szerint rendezve
    """
    # Vektoros keresés (Dense / Hybrid) – azonos az eredeti motorral
    query_vector = None   # run_vector_search maga hívja az encode_query()-t
    from search_engine import encode_query
    query_vector = encode_query(raw_text)
    candidates   = run_vector_search(raw_text, query_vector)

    evaluated: list[dict] = []
    for candidate in candidates:
        status, reason, final_score = evaluate_candidate_gliner(candidate, normalized_query, raw_text)

        if status == "NEM MATCH":
            continue

        evaluated.append({
            "status":      status,
            "reason":      reason,
            "final_score": final_score,
            "payload":     candidate.payload or {},
        })

    # Rendezés: MATCH elöl (0), VARIÁCIÓ utána (1), majd pontszám csökkenő
    STATUS_ORDER = {"MATCH": 0, "VARIÁCIÓ": 1}
    sorted_results = sorted(
        evaluated,
        key=lambda x: (STATUS_ORDER.get(x["status"], 99), -x["final_score"]),
    )

    return sorted_results[:top_n]
