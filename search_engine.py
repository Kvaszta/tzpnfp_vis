"""
search_engine.py – Fázis 4: Vektoros Keresés és Státusz Gép

Pipeline:
1. A felhasználói szöveget vektorizálja (BGE-M3)
2. Lekérdezi a Qdrant Top-K találatát (Dense vagy Hybrid)
3. Minden jelöltre alkalmazza a döntési mátrixot (Státusz Gép)
4. NEM MATCH elemeket kiszűri
5. Rendezi és visszaadja a Top 3-at

Döntési Mátrix:
  ┌──────────────────────────────────────────┬───────────┐
  │ Feltétel                                 │ Státusz   │
  ├──────────────────────────────────────────┼───────────┤
  │ Vektor score < BASE_SCORE_THRESHOLD      │ NEM MATCH │
  │ LLM talált márkát ÉS nem egyezik         │ NEM MATCH │
  │ Modellszám nincs substring ÉS ratio < 60 │ VARIÁCIÓ  │
  │ Márka OK, DE méret vagy szín eltér       │ VARIÁCIÓ  │
  │ Minden egyezik (vagy null az LLM-nél)    │ MATCH     │
  └──────────────────────────────────────────┴───────────┘

Bónusz pontok (Tie-breaker):
  Márka egyezés         : +0.05
  Modellszám egyezés    : +0.20  (substring egyezés _clean_model()-lel)
  Terméknév egyezés     : +0.10  (token_set_ratio > 80)
  Méret egyezés         : +0.10
  Szín egyezés          : +0.05

Modellszám vizsgálat (Smart Model Match):
  - Prioritás 1: _clean_model(query_model) substring in _clean_model(payload_name) → +0.20, nincs hibaüzenet
  - Prioritás 2: fuzz.partial_ratio < 60 → "Eltérő modellszám" reason (VARIÁCIÓ)
  - Közbülső (60–99): sem bónusz, sem hibaüzenet

Szín logika (Non-Punitive):
  - query_color is None → sem bónusz, sem büntetés (általános keresés)
  - Egyezik a termék színével → +0.05 bónusz
  - Nem egyezik → "Eltérő szín" reason (VARIÁCIÓ)
"""

from __future__ import annotations

import re

from rapidfuzz import fuzz
from qdrant_client import QdrantClient
from qdrant_client.models import ScoredPoint
from qdrant_client.models import QueryResponse, SparseVector, Prefetch, FusionQuery, Fusion
from sentence_transformers import SentenceTransformer

from config import (
    QDRANT_PATH,
    QDRANT_COLLECTION_NAME,
    EMBEDDING_MODEL,
    TOP_K,
    BASE_SCORE_THRESHOLD,
    HYBRID_SEARCH_ENABLED,
)


# ──────────────────────────────────────────────────────────────────────────────
# Ismert márkák készlete (lazy init, a brand_matcher cache-éből töltve)
# ──────────────────────────────────────────────────────────────────────────────

_known_brands_set: set[str] | None = None


def _get_known_brands() -> set[str]:
    """
    Visszaadja az adatbázisban lévő összes márka lowercase halmazatát.
    Lazy init: első híváskor töltödi be a brand_matcher Qdrant cache-éből.
    """
    global _known_brands_set
    if _known_brands_set is None:
        from brand_matcher import load_brands_from_qdrant, _brands_lower
        load_brands_from_qdrant()
        _known_brands_set = set(_brands_lower)  # lowercase, gyors membership check
    return _known_brands_set


# ──────────────────────────────────────────────────────────────────────────────
# Singleton erőforrások (egyszeri betöltés a konzol élettartamára)
# ──────────────────────────────────────────────────────────────────────────────

_qdrant_client: QdrantClient | None = None
_embed_model: SentenceTransformer | None = None
_sparse_model = None   # fastembed SparseTextEmbedding (csak Hybrid módban)


def get_client() -> QdrantClient:
    """Visszaadja a lokális Qdrant klienst (lazy init)."""
    global _qdrant_client
    if _qdrant_client is None:
        _qdrant_client = QdrantClient(path=QDRANT_PATH)
    return _qdrant_client


def get_model() -> SentenceTransformer:
    """Visszaadja az embedding modellt (lazy init)."""
    global _embed_model
    if _embed_model is None:
        _embed_model = SentenceTransformer(EMBEDDING_MODEL)
    return _embed_model


def get_sparse_model():
    """
    Visszaadja a sparse (BM25) embedding modellt (lazy init).
    Csak Hybrid Search módban töltjük be (fastembed szükséges).
    """
    global _sparse_model
    if _sparse_model is None:
        try:
            from fastembed import SparseTextEmbedding
            _sparse_model = SparseTextEmbedding(model_name="Qdrant/bm25")
        except ImportError:
            raise ImportError(
                "A Hybrid Search működéséhez telepítsd a fastembed csomagot: "
                "pip install fastembed"
            )
    return _sparse_model


# ──────────────────────────────────────────────────────────────────────────────
# Vektor kódolás
# ──────────────────────────────────────────────────────────────────────────────

def encode_query(text: str) -> list[float]:
    """A szöveget 1024 dimenziós L2-normalizált vektorrá alakítja."""
    model = get_model()
    vector = model.encode(text, normalize_embeddings=True)
    return vector.tolist()


def encode_sparse(text: str) -> SparseVector:
    """A szöveget BM25 sparse vektorrá alakítja (Hybrid Search)."""
    sparse_model = get_sparse_model()
    result = list(sparse_model.embed([text]))[0]
    return SparseVector(
        indices=result.indices.tolist(),
        values=result.values.tolist(),
    )


# ──────────────────────────────────────────────────────────────────────────────
# Qdrant keresés (Dense vagy Hybrid)
# ──────────────────────────────────────────────────────────────────────────────

def search_qdrant(query_vector: list[float], top_k: int = TOP_K) -> list[ScoredPoint]:
    """
    Dense (koszinusz-hasonlóság alapú) Top-K keresés a Qdrant kollekcióban.
    Kompatibilis a régi dense-only kollékcióval is.
    """
    client = get_client()
    response = client.query_points(
        collection_name=QDRANT_COLLECTION_NAME,
        query=query_vector,
        using="dense",
        limit=top_k,
        with_payload=True,
    )
    return response.points


def search_qdrant_hybrid(
    query_text: str,
    query_vector: list[float],
    top_k: int = TOP_K,
) -> list[ScoredPoint]:
    """
    Hybrid Search: Dense (BGE-M3) + Sparse (BM25) kombinálva
    Reciprocal Rank Fusion (RRF) algoritmussal.

    A Dense vektor a szemantikai hasonlósághoz, a Sparse vektor
    a tűpontos cikkszám/modell egyezéshez járul hozzá.
    """
    client = get_client()
    sparse_vec = encode_sparse(query_text)

    response = client.query_points(
        collection_name=QDRANT_COLLECTION_NAME,
        prefetch=[
            Prefetch(query=query_vector, using="dense",  limit=top_k * 2),
            Prefetch(query=sparse_vec,   using="sparse", limit=top_k * 2),
        ],
        query=FusionQuery(fusion=Fusion.RRF),
        limit=top_k,
        with_payload=True,
    )
    return response.points


def run_vector_search(query_text: str, query_vector: list[float]) -> list[ScoredPoint]:
    """
    Automatikusan választ Dense vagy Hybrid keresés között
    a HYBRID_SEARCH_ENABLED config beállítás alapján.
    """
    if HYBRID_SEARCH_ENABLED:
        return search_qdrant_hybrid(query_text, query_vector)
    return search_qdrant(query_vector)


# ──────────────────────────────────────────────────────────────────────────────
# Segédfüggvények az egyezésvizsgálathoz
# ──────────────────────────────────────────────────────────────────────────────

def _clean_model(text: str) -> str:
    """Spec. karaktereket és szöközt eltávolít, kisbetűsítés.
    Pl. 'GWS 18-125' → 'gws18125'"""
    return re.sub(r'[^a-z0-9]', '', text.lower())

def _sizes_match(
    query_size: list[float],
    payload_size: list[float],
    tolerance: float = 0.01,
) -> bool:
    """
    Két normalizált méret tömb egyezését ellenőrzi relatív toleranciával.
    Az elemszámnak is egyeznie kell.
    """
    if len(query_size) != len(payload_size):
        return False
    for q, p in zip(query_size, payload_size):
        denom = max(abs(p), 1e-9)
        if abs(q - p) / denom > tolerance:
            return False
    return True


def _colors_match(query_color: str | None, payload_color: str | None) -> bool:
    """
    Szín egyezés (case-insensitive, strip).
    Ha valamelyik None → nem zárjuk ki (hiányos adat nem ütközés).
    Megjegyzés: a query_color már normalize_color()-ral lett kezelve,
    a payload_color-t itt normalizáljuk on-the-fly.
    """
    if query_color is None or not payload_color:
        return True
    from normalizer import normalize_color
    return query_color.strip().lower() == normalize_color(payload_color)


# ──────────────────────────────────────────────────────────────────────────────
# Döntési Mátrix – egy jelölt értékelése
# ──────────────────────────────────────────────────────────────────────────────

def evaluate_candidate(
    candidate: ScoredPoint,
    normalized_query: dict,
    raw_text: str = "",
) -> tuple[str, str, float]:
    """
    Egy Qdrant találatot értékel a döntési mátrix szabályai szerint.

    Visszaad: (státusz, ok_szöveg, végső_pontszám)
        státusz: "MATCH" | "VARIÁCIÓ" | "NEM MATCH"
        ok_szöveg: az eltérés leírása (VARIÁCIÓ esetén), vagy ""
        végső_pontszám: vektor score + bónuszok
    """
    vector_score: float = candidate.score
    payload: dict = candidate.payload or {}

    # ── 0. Hard Filter: alacsony vektor hasonlóság ────────────────────────────────────
    if vector_score < BASE_SCORE_THRESHOLD:
        return "NEM MATCH", "Túl alacsony vektor hasonlóság", vector_score

    # ── 0.5. Anti-Generic Guardrail ──────────────────────────────────────────
    # Ha a lekérdezésben nincs egyetlen specifikus azonosító sem
    # (sem márka, sem modellszám, sem méret, sem szín), akkor
    # a találat soha nem lehet 100%-os bizonyëságú MATCH.
    query_brand_pre    = normalized_query.get("brand")
    query_model_pre    = normalized_query.get("model_number")
    query_size_pre     = normalized_query.get("size")
    query_color_pre    = normalized_query.get("color")

    is_generic_query = (
        not query_brand_pre
        and not query_model_pre
        and not query_size_pre  # None or empty list
        and not query_color_pre
    )

    if is_generic_query:
        return (
            "VARIÁCIÓ",
            "Túll általános keresés (csak terméknév). Kérjük, pontosítson mérettel, márkával vagy típussal!",
            vector_score,
        )

    # Lekérdezési adatok
    query_brand        = normalized_query.get("brand")
    query_color        = normalized_query.get("color")
    query_size         = normalized_query.get("size")        # list[float] | None
    query_base_unit    = normalized_query.get("base_unit")   # str | None
    query_model        = normalized_query.get("model_number")  # str | None
    query_product_name = normalized_query.get("product_name")  # str | None

    # Payload adatok
    payload_brand     = payload.get("brand",     "") or ""
    payload_color     = payload.get("color",     "") or ""
    payload_size      = payload.get("size",      []) or []
    payload_base_unit = payload.get("base_unit", "") or ""
    payload_name      = payload.get("name",      "") or ""

    # ── 1. Hard Filter: Márkaütközés és Ismeretlen Márka ──────────────────────
    if query_brand:
        q_brand_lower = query_brand.strip().lower()
        if q_brand_lower not in _get_known_brands():
            return "NEM MATCH", f"Ismeretlen márka a keresésben: '{query_brand}'", vector_score
            
        if payload_brand:
            p_brand_lower = payload_brand.strip().lower()
            if q_brand_lower != p_brand_lower:
                return "NEM MATCH", f"Márka eltérés: kért '{query_brand}', talált '{payload_brand}'", vector_score

    # ── Bónusz pontok gyűjtése ─────────────────────────────────────────────────
    bonus: float = 0.0
    reasons: list[str] = []

    # Márka egyezés bónusz
    if query_brand and payload_brand:
        if query_brand.strip().lower() == payload_brand.strip().lower():
            bonus += 0.05

    # ── 1.2. Soft Filter: Hiányzó márka biztonsági szűrő ──────────────────────
    if not query_brand and payload_brand:
        reasons.append(f"Ismeretlen márka a keresésben (ajánlott: {payload_brand})")
    elif query_brand and not payload_brand:
        # Ha a DB-ben a termékhez nincs márka regisztrálva, megnézzük, 
        # hogy a nevében véletlenül nem szerepel-e. Ha igen, megmentjük a büntetéstől.
        if query_brand.strip().lower() not in payload_name.lower():
            reasons.append(f"Kért márka ({query_brand}), de a terméknek nincs márkája megadva")

    # ── 1.5. Modellszám vizsgálat (Smart Model Match) ────────────────────────
    # Prioritás 1: _clean_model-elt substring egyezés → +0.20, nincs hibaüzenet
    # Prioritás 2: ha nincs substring ÉS fuzz.partial_ratio < 90 → VARIÁCIÓ
    # Közbülső (90–99): sem bónusz, sem büntetés
    if query_model and payload_name:
        q_model_clean = _clean_model(query_model)
        p_name_clean  = _clean_model(payload_name)

        if q_model_clean in p_name_clean:
            # Pontos (cleaned) substring → erős egyezés, bónusz jár
            bonus += 0.20
        else:
            # Fallback: fuzzy egyezés; modellszámnál szigorúnak kell lenni!
            partial = fuzz.partial_ratio(q_model_clean, p_name_clean)
            if partial < 90:
                reasons.append(f"Eltérő modellszám (kért: {query_model})")

    # ── 2. Soft Filter: Szín (Non-Punitive) ───────────────────────────────────
    # Ha a felhasználó NEM adott meg színt → sem bónusz, sem büntetés
    # Ha adott meg színt és egyezik → +0.05; ha nem egyezik → VARIÁCIÓ
    if query_color:
        if payload_color and _colors_match(query_color, payload_color):
            bonus += 0.05
        elif payload_color and not _colors_match(query_color, payload_color):
            reasons.append(f"Eltérő szín (kért: {query_color})")
        # Ha payload_color is None/üres: sem bónusz, sem büntetés (hiányos adat)

    # ── 3. Soft Filter: Méret ─────────────────────────────────────────────────
    if query_size and payload_size:
        # Mértékegység eltérés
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

    # ── 4. Terméknév bónusz & Védővonal (Semantic Trap Guard) ─────────────────
    if query_product_name and payload_name:
        q_name_lower = query_product_name.lower()
        p_name_lower = payload_name.lower()
        
        # A token_set_ratio + partial_ratio kombináció túl engedékeny volt az 
        # összetett szavaknál (pl. bidécsaptelep vs kádtöltő csaptelep).
        # A szóközök eltávolításával (egybeírással) kiküszöböljük a tokenizer hibáit,
        # ha a felhasználó vagy az LLM külön írta az összetett szót (pl. bidé csaptelep).
        q_name_clean = q_name_lower.replace(" ", "")
        p_name_clean = p_name_lower.replace(" ", "")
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
# Teljes keresési pipeline
# ──────────────────────────────────────────────────────────────────────────────

def run_search(raw_text: str, normalized_query: dict) -> list[dict]:
    """
    Teljes keresési pipeline futtatása:
    1. Vektorizálás (BGE-M3)
    2. Qdrant Top-K keresés (Dense vagy Hybrid, config alapján)
    3. Döntési mátrix alkalmazása minden jelöltre
    4. NEM MATCH elemek eltávolítása
    5. Rendezés: MATCH elöl, majd végső pontszám csökkenő
    6. Top 3 visszaadása

    Visszaad: list[dict] – max 3 elem, formátum:
        {
            "status":      "MATCH" | "VARIÁCIÓ",
            "reason":      str,
            "final_score": float,
            "payload":     dict,
        }
    """
    query_vector = encode_query(raw_text)
    candidates   = run_vector_search(raw_text, query_vector)

    evaluated: list[dict] = []
    for candidate in candidates:
        status, reason, final_score = evaluate_candidate(candidate, normalized_query, raw_text)

        if status == "NEM MATCH":
            continue  # Eldobjuk

        evaluated.append({
            "status":      status,
            "reason":      reason,
            "final_score": final_score,
            "payload":     candidate.payload or {},
        })

    # Rendezés: státusz prioritás (MATCH=0, VARIÁCIÓ=1), majd pontszám csökkenő
    STATUS_ORDER = {"MATCH": 0, "VARIÁCIÓ": 1}
    sorted_results = sorted(
        evaluated,
        key=lambda x: (STATUS_ORDER.get(x["status"], 99), -x["final_score"]),
    )

    return sorted_results[:3]