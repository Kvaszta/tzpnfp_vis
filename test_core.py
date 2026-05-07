import pytest
from qdrant_client.models import ScoredPoint

# Importáljuk a szükséges modulokat
from test_deepseek_v4_extractor import _safe_parse_json
from search_engine import evaluate_candidate

def test_json_fallback_kibanyaszas():
    # Eset 1: Az LLM markdown blokkba teszi a JSON-t (Gyakori probléma)
    raw_markdown = '```json\n{"brand": "Makita", "color": "kék"}\n```'
    assert _safe_parse_json(raw_markdown) == {"brand": "Makita", "color": "kék"}
    
    # Eset 2: Az LLM "beszélget" a JSON előtt és után
    raw_chat = 'Itt a kért adat:\n{"brand": "Bosch"}\nRemélem tudtam segíteni!'
    assert _safe_parse_json(raw_chat) == {"brand": "Bosch"}
    
    # Eset 3: Teljesen rossz kimenet (Hiba esetén üres dict-et várunk)
    raw_bad = "Sajnos nem találtam semmit."
    assert _safe_parse_json(raw_bad) == {}

def test_anti_generic_guardrail():
    # A lekérdezésben csak terméknév van (se márka, se méret, se szín)
    normalized_query = {
        "brand": None,
        "product_name": "csemperagasztó",
        "model_number": None,
        "color": None,
        "size": None
    }
    
    # Még ha a vektoros keresés 99%-os egyezést is talál...
    mock_candidate = ScoredPoint(
        id=1, version=1, score=0.99,
        payload={"name": "Prémium Csemperagasztó", "brand": "Baumit"}
    )
    
    status, reason, score = evaluate_candidate(mock_candidate, normalized_query)
    
    # ...a rendszernek le kell fokoznia VARIÁCIÓ-ra a túl általános keresés miatt!
    assert status == "VARIÁCIÓ"
    assert "általános" in reason.lower()

def test_reszleges_egyezes_meret_alapjan():
    # A user 18V-os Makita gépet keres
    normalized_query = {
        "brand": "makita",
        "product_name": "fúró",
        "size": [18.0],
        "base_unit": "v",
        "model_number": None,
        "color": None
    }
    
    # A találat is Makita, de 12V-os!
    mock_candidate = ScoredPoint(
        id=2, version=1, score=0.90,
        payload={"brand": "Makita", "name": "Makita fúró 12V", "size": [12.0], "base_unit": "v"}
    )
    
    status, reason, score = evaluate_candidate(mock_candidate, normalized_query)
    
    # Azt várjuk, hogy ne dobja el (NEM MATCH), de jelölje meg VARIÁCIÓ-ként!
    assert status == "VARIÁCIÓ"
    assert "méret" in reason.lower() or "egység" in reason.lower() or "eltérő" in reason.lower()