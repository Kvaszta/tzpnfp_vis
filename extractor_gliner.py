"""
extractor_gliner.py – GLiNER alapú alternatív kinyerő modul

Ugyanazt a kimeneti sémát adja vissza, mint az extractor.py,
de a DeepSeek / Ollama LLM helyett egy lokális GLiNER modellt
használ, amely egy ngrok-on keresztül érhető el.

API végpont:
    POST <GLINER_URL>/auto-label/predict

Kérés formátuma:
    {
        "text":   "<nyers szöveg>",
        "labels": ["manufacturer", "model", "product", "quantity", "uom"]
    }

GLiNER label → pipeline mező leképezés:
    manufacturer  →  brand
    model         →  model_number
    product       →  product_name
    quantity      →  size
    uom           →  unit

Visszaadott séma (azonos az extractor.py-val):
    {
        "brand":        str | None,
        "product_name": str | None,
        "model_number": str | None,
        "color":        str | None,
        "size":         list[float] | None,

        "unit":         str | None
    }
"""

from __future__ import annotations

import os
import re
import requests

from brand_matcher import correct_brand
from color_matcher import extract_color
from size_matcher import extract_size_and_unit

# ──────────────────────────────────────────────────────────────────────────────
# Konfiguráció – env változóból vagy hardkódolt fallback
# ──────────────────────────────────────────────────────────────────────────────

GLINER_URL: str = os.getenv(
    "GLINER_URL",
    "https://dff7-193-201-184-189.ngrok-free.app",   # ← írd át ha megváltozik!
)

GLINER_LABELS: list[str] = [
    "manufacturer",
    "model",
    "product",
    "quantity",
    "uom",
    "color",
]

GLINER_TIMEOUT: int = 30   # másodperc

# GLiNER label → belső mező neve
_LABEL_MAP: dict[str, str] = {
    "manufacturer": "brand",
    "model":        "model_number",
    "product":      "product_name",
    "quantity":     "_raw_size",    # köztes mező, később parse-oljuk
    "uom":          "unit",
    "color":        "color",
}


# ──────────────────────────────────────────────────────────────────────────────
# GLiNER API hívás
# ──────────────────────────────────────────────────────────────────────────────

def _call_gliner(raw_text: str) -> list[dict]:
    """
    Elküldi a szöveget a GLiNER API-nak és visszaadja a nyers spans listát.

    Visszatérési érték: az API result listájának első eleméből a "result" lista.
    Pl.:
        [
            {"value": {"start": 0, "end": 5, "text": "MAPEI", "labels": ["manufacturer"]}},
            ...
        ]
    """
    response = requests.post(
        f"{GLINER_URL}/auto-label/predict",
        json={"text": raw_text, "labels": GLINER_LABELS},
        timeout=GLINER_TIMEOUT,
        headers={"Content-Type": "application/json"},
    )
    response.raise_for_status()

    data = response.json()

    # API válasz struktúra: {"results": [{"result": [...]}]}
    results = data.get("results", [])
    if not results:
        return []

    return results[0].get("result", [])


# ──────────────────────────────────────────────────────────────────────────────
# Spans → belső séma konvertálás
# ──────────────────────────────────────────────────────────────────────────────

def _parse_size(raw_size_text: str | None) -> tuple[list[float] | None, str | None]:
    """
    A GLiNER 'quantity' label által kinyert szöveges értéket (pl. "2.5", "60x30")
    számlista + egység párra bontja.

    Visszatér: (size_list, unit_string) vagy (None, None)
    """
    if not raw_size_text:
        return None, None

    text = raw_size_text.strip()

    # Kísérlet: XxY vagy X×Y szorzatformátum (pl. "60x30", "2×1.5")
    parts = re.split(r"[xX×]", text)
    nums = []
    for p in parts:
        p = p.strip().replace(",", ".")
        # Csak a számjegyeket és tizedest tartjuk meg
        num_match = re.search(r"[\d.]+", p)
        if num_match:
            try:
                nums.append(float(num_match.group()))
            except ValueError:
                pass

    if nums:
        return nums, None   # Az egységet a GLiNER 'uom' labelből vesszük

    return None, None


def _spans_to_result(spans: list[dict]) -> dict:
    """
    A GLiNER API által visszaadott spans listát a pipeline által elvárt
    dict formátumra konvertálja.

    Ha ugyanabból a labelből több span is van, az első kerül kiválasztásra.
    """
    raw: dict[str, str] = {}

    for span in spans:
        value    = span.get("value", {})
        text     = value.get("text", "").strip()
        labels   = value.get("labels", [])

        if not text or not labels:
            continue

        gliner_label = labels[0]   # GLiNER mindig egy labelt ad spanenként
        field_key    = _LABEL_MAP.get(gliner_label)

        if field_key and field_key not in raw:
            raw[field_key] = text   # Az első előfordulás nyer

    # Méret parse-olás
    raw_size_text = raw.pop("_raw_size", None)
    size_list, size_unit = _parse_size(raw_size_text)

    # Egység: előnyben részesítjük a GLiNER 'uom' label eredményét,
    # ha az _parse_size nem adott vissza egységet
    unit = raw.pop("unit", None) or size_unit

    return {
        "brand":        raw.get("brand")         or None,
        "product_name": raw.get("product_name")  or None,
        "model_number": raw.get("model_number")  or None,
        "color":        raw.get("color")         or None,
        "size":         size_list,
        "unit":         unit,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Fő kinyerő függvény (azonos interface az extractor.py-val)
# ──────────────────────────────────────────────────────────────────────────────

def extract_query_params_gliner(raw_text: str) -> dict:
    """
    A felhasználói nyers szöveget elküldi a GLiNER API-nak,
    majd post-processing lépésként javítja a brand-et az ismert márkák
    listája alapján (Substring + Fuzzy matching).

    Azonos kimeneti séma az extractor.py extract_query_params()-ával:
        {
            "brand":        str | None,
            "product_name": str | None,
            "model_number": str | None,
            "color":        str | None,
            "size":         list[float] | None,
            "unit":         str | None,
        }
    """
    spans  = _call_gliner(raw_text)
    result = _spans_to_result(spans)

    # Brand post-processing: ha a GLiNER tévesen adta vissza, javítjuk
    # (azonos logika mint az extractor.py-ban)
    result["brand"] = correct_brand(result.get("brand"), raw_text)

    # Szín kinyerése dedikált magyar szótárból (FELÜLÍRJA a GLiNER gyakran hibás találatát,
    # még akkor is, ha None, hogy eltüntesse a hallucinált színeket pl. "zuhanycső")
    from color_matcher import extract_color, strip_colors_from_text
    result["color"] = extract_color(raw_text)

    # Ha a product_name tartalmaz szín-szavakat, távolítsuk el belőle
    # (pl. "karamell fugázó" → "fugázó", "fehér keret" → "keret")
    if result.get("product_name"):
        cleaned_name = strip_colors_from_text(result["product_name"])
        if cleaned_name:
            result["product_name"] = cleaned_name
    
    # Méret és mértékegység determinisztikus kinyerése (FELÜLÍRJA a GLiNER hiányos adatait)
    # Ezzel biztosítjuk, hogy a mértékegység (pl. ml, kg) mindig bekerüljön,
    # és így bekapcsoljon a Döntési Mátrix Méret-vizsgáló védvonala!
    matched_size, matched_unit = extract_size_and_unit(raw_text)
    if matched_size and matched_unit:
        result["size"] = matched_size
        result["unit"] = matched_unit

    return result
