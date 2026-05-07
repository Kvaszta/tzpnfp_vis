"""
normalizer.py – Fázis 3: Mértékegység Normalizáló és Sorbarendező Motor

Fogja az LLM által kinyert JSON-t, és:
1. Konvertálja a méret értékeket alapmértékre (pl. cm → mm)
2. Növekvő sorrendbe rendezi a size tömböt
3. Hozzáadja a 'base_unit' kulcsot a normalizált egységgel
4. Normalizálja a színeket szinonima-szótár alapján

Darabos/kiszereléses mértékegységeknél (db, szett, karton stb.)
az értéket és egységet változatlanul hagyja.
"""

from config import UNIT_MULTIPLIERS


# ──────────────────────────────────────────────────────────────────────────────
# Szín Szinonima-Szótár
# ──────────────────────────────────────────────────────────────────────────────

COLOR_SYNONYMS: dict[str, str] = {
    # Piros/Vörös árnyalatok
    "piros":        "vörös",
    "bordó":        "vörös",
    "téglavörös":   "vörös",
    # Fehér árnyalatok
    "hófehér":      "fehér",
    "krémfehér":    "fehér",
    "ekrü":         "fehér",
    "törtfehér":    "fehér",
    "elefántcsont": "fehér",
    # Kék árnyalatok
    "sötétkék":     "kék",
    "tengerkék":    "kék",
    "égkék":        "kék",
    "türkiz":       "kék",
    # Zöld árnyalatok
    "sötétzöld":    "zöld",
    "olívzöld":     "zöld",
    "olíva":        "zöld",
    "moha":         "zöld",
    # Sárga/Arany árnyalatok
    "arany":        "sárga",
    "aranysárga":   "sárga",
    "okker":        "sárga",
    # Szürke árnyalatok
    "antracit":     "szürke",
    "grafit":       "szürke",
    "ezüst":        "szürke",
    "világosszürke":"szürke",
    "sötétszürke":  "szürke",
    # Bézs árnyalatok
    "beige":        "bézs",
    "natúr":        "bézs",
    "homok":        "bézs",
    "drapp":        "bézs",
    # Barna árnyalatok
    "dió":          "barna",
    "mahagóni":     "barna",
    "tölgy":        "barna",
    "csokoládé":    "barna",
}


def normalize_color(color: str | None) -> str | None:
    """
    Szín normalizálás: szinonimákat a kanonikus formára hozza.

    Pl. "hófehér" → "fehér", "antracit" → "szürke"
    Ha nincs szinonima bejegyzés, kisbetűsített formát adja vissza.
    Ha None → None.
    """
    if color is None:
        return None
    key = color.strip().lower()
    return COLOR_SYNONYMS.get(key, key)


# ──────────────────────────────────────────────────────────────────────────────
# Fő normalizáló függvény
# ──────────────────────────────────────────────────────────────────────────────

def normalize_query(extracted_json: dict) -> dict:
    """
    Az LLM által visszaadott strukturált dict-et normalizálja.

    Bemenet példa:
        {"brand": "Bosch", "product_name": "csavarozó",
         "color": "hófehér", "size": [60, 30], "unit": "cm"}

    Kimenet példa:
        {"brand": "Bosch", "product_name": "csavarozó",
         "color": "fehér", "size": [300.0, 600.0],
         "unit": "cm", "base_unit": "mm"}

    Különleges esetek:
        - unit=None → base_unit=None, size változatlan
        - Ismeretlen unit → base_unit=<eredeti unit>, size rendezve
        - Darabos egység (db, szett stb.) → értéket és egységet nem konvertálja
        - color → szinonima-szótár alapján normalizálva
    """
    result = dict(extracted_json)

    # ── Szín normalizálás ────────────────────────────────────────────────────
    result["color"] = normalize_color(result.get("color"))

    size = result.get("size")    # list[float] | None
    unit = result.get("unit")    # str | None

    # Ha nincs méret vagy egység, nincs mit normalizálni
    if size is None:
        result["base_unit"] = unit.lower() if unit else None
        return result

    if unit is None:
        # Méret van, de egység ismeretlen → rendezzük, base_unit=None
        result["size"] = sorted(size)
        result["base_unit"] = None
        return result

    unit_lower = str(unit).strip().lower()
    unit_info = UNIT_MULTIPLIERS.get(unit_lower)

    if unit_info:
        multiplier = unit_info["multiplier"]
        base_unit  = unit_info["base"]
        normalized_size = sorted([round(v * multiplier, 6) for v in size])
    else:
        # Ismeretlen mértékegység: rendezünk, de nem konvertálunk
        base_unit = unit_lower
        normalized_size = sorted(size)

    result["size"]      = normalized_size
    result["base_unit"] = base_unit

    return result
