"""
config.py – Konstansok, API beállítások és mértékegység szorzók.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ──────────────────────────────────────────────
# API & Modell konfiguráció
# ──────────────────────────────────────────────
# NVIDIA (jelenleg nem aktív)
NVIDIA_API_KEY: str = os.getenv("NVIDIA_API_KEY", "")
NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"

# Lokális Ollama
OLLAMA_URL: str   = "http://192.168.1.118:11434/api/chat"
OLLAMA_MODEL: str = "qwen2.5:7b"

# DeepSeek API (test_deepseek_v4_extractor.py számára)
DEEPSEEK_API_KEY: str  = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
DEEPSEEK_MODEL: str    = "deepseek-v4-flash"

# Gemini API
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str   = "gemini-3.1-flash-lite-preview"

EMBEDDING_MODEL: str = "BAAI/bge-m3"
VECTOR_SIZE: int = 1024

# ──────────────────────────────────────────────
# Qdrant konfiguráció (lokális, fájl-alapú)
# ──────────────────────────────────────────────
QDRANT_PATH: str = "./qdrant_storage"
QDRANT_COLLECTION_NAME: str = "tzpnf_products"

# ──────────────────────────────────────────────
# Keresési paraméterek
# ──────────────────────────────────────────────
TOP_K: int = 15
BASE_SCORE_THRESHOLD: float = 0.45

# Hybrid Search (Dense + Sparse/BM25)
# True: re-ingeszció után kell bekapcsolni, False: csak Dense keresés
HYBRID_SEARCH_ENABLED: bool = True  # → True az új ingeszció után

# ──────────────────────────────────────────────
# CSV konfiguráció
# ──────────────────────────────────────────────
CSV_PATH: str = "tzpnf_db.csv"
CSV_ENCODING: str = "utf-8-sig"  # BOM-biztos kódolás magyar karakterekhez

# ──────────────────────────────────────────────
# Mértékegység szorzók szótára
# Struktúra: "egység": {"multiplier": <szorzó>, "base": "<alapmértékegység>"}
# ──────────────────────────────────────────────
UNIT_MULTIPLIERS: dict = {
    # Hosszúság (Alap: mm)
    "mm":       {"multiplier": 1,      "base": "mm"},
    "cm":       {"multiplier": 10,     "base": "mm"},
    "m":        {"multiplier": 1000,   "base": "mm"},
    "fm":       {"multiplier": 1000,   "base": "mm"},  # folyóméter = méter
    "coll":     {"multiplier": 25.4,   "base": "mm"},  # 1 coll = 25.4 mm
    "col":      {"multiplier": 25.4,   "base": "mm"},
    "\"":       {"multiplier": 25.4,   "base": "mm"},  # inch szimbólum (")
    "inch":     {"multiplier": 25.4,   "base": "mm"},
    "in":       {"multiplier": 25.4,   "base": "mm"},

    # Tömeg (Alap: kg)
    "kg":       {"multiplier": 1,      "base": "kg"},
    "g":        {"multiplier": 0.001,  "base": "kg"},
    "dkg":      {"multiplier": 0.01,   "base": "kg"},

    # Térfogat (Alap: liter)
    "l":        {"multiplier": 1,      "base": "liter"},
    "liter":    {"multiplier": 1,      "base": "liter"},
    "ml":       {"multiplier": 0.001,  "base": "liter"},

    # Terület és Térfogat (nem konvertáljuk, maradnak saját egységükben)
    "m2":       {"multiplier": 1,      "base": "m2"},
    "m3":       {"multiplier": 1,      "base": "m3"},

    # Darabszám / Kiszerelés (nem konvertáljuk egymásba)
    "db":           {"multiplier": 1,  "base": "db"},
    "csomag":       {"multiplier": 1,  "base": "csomag"},
    "karton":       {"multiplier": 1,  "base": "karton"},
    "garnitúra":    {"multiplier": 1,  "base": "garnitúra"},
    "pár":          {"multiplier": 1,  "base": "pár"},
    "szett":        {"multiplier": 1,  "base": "szett"},
    "tekercs":      {"multiplier": 1,  "base": "tekercs"},

    # Elektromos jellemzők
    "v":            {"multiplier": 1.0, "base": "v"},
}
