import sys
sys.stdout.reconfigure(encoding='utf-8')
import json
from pprint import pprint

# A meglévő modulok importálása
from extractor import extract_query_params
from normalizer import normalize_query
from search_engine import (
    encode_query, 
    run_vector_search, 
    evaluate_candidate, 
    _get_known_brands,
    _clean_model
)
from rapidfuzz import fuzz

def log_step(title):
    print(f"\n{'='*60}")
    print(f" {title}")
    print(f"{'='*60}")

def trace_pipeline(query: str):
    log_step(f"0. KIINDULÓ SZÖVEG")
    print(f"Nyers bemenet: '{query}'")

    # 1. LLM Extrakció
    log_step("1. LLM KINYERÉS (DeepSeek API)")
    try:
        extracted = extract_query_params(query)
        print("Az LLM ezt a nyers JSON-t adta vissza:")
        print(json.dumps(extracted, indent=2, ensure_ascii=False))
    except Exception as e:
        print(f"Hiba: {e}")
        return

    # 2. Normalizálás (Brand correção, méretek stb.)
    log_step("2. NORMALIZÁLÁS (Fuzzy brand javítás, mértékegységek)")
    normalized = normalize_query(extracted)
    print("A normalizált lekérdezés a döntési mátrix számára:")
    print(json.dumps(normalized, indent=2, ensure_ascii=False))

    # 3. Vektorizálás és Qdrant keresés
    log_step("3. VEKTORIZÁLÁS ÉS QDRANT KERESÉS")
    print(f"A vektorizálóba küldött pontos szöveg: '{query}'")
    query_vector = encode_query(query)
    print(f"Generált vektor hossza: {len(query_vector)} dimenzió")
    
    candidates = run_vector_search(query, query_vector)
    print(f"\nQdrant által visszaadott {len(candidates)} nyers találat (Hard filter ELŐTT):")
    for i, c in enumerate(candidates[:5]):  # Csak a top 5-öt nézzük a logban
        brand = c.payload.get('brand', '')
        name = c.payload.get('name', '')
        print(f" #{i+1} [Score: {c.score:.4f}] Márka: '{brand}' | Név: '{name}'")

    # 4. Értékelés (Státusz gép)
    log_step("4. STÁTUSZ GÉP ÉS BÓNUSZOK LÉPÉSRŐL LÉPÉSRE")
    
    for i, cand in enumerate(candidates[:5]):
        print(f"\n▶ Vizsgált találat #{i+1}: {cand.payload.get('name', '')}")
        print(f"  - Eredeti vektor score: {cand.score:.4f}")
        print(f"  - Payload Márka: '{cand.payload.get('brand', '')}'")
        
        # Manuálisan szimuláljuk a logikát, hogy lássuk mi történik
        q_name = normalized.get("product_name", "") or ""
        p_name = cand.payload.get("name", "") or ""
        
        q_name_lower = q_name.lower()
        p_name_lower = p_name.lower()
        
        token_set = fuzz.token_set_ratio(q_name_lower, p_name_lower)
        partial = fuzz.partial_ratio(q_name_lower, p_name_lower)
        
        print(f"  - Névhasonlóság ('{q_name_lower}' vs '{p_name_lower}'):")
        print(f"      token_set_ratio: {token_set}")
        print(f"      partial_ratio:   {partial}")
        
        # A rendes értékelő függvény meghívása
        status, reason, final_score = evaluate_candidate(cand, normalized)
        
        print(f"  ➔ VÉGSŐ DÖNTÉS: [{status}]")
        print(f"  ➔ VÉGSŐ PONT:   {final_score:.4f} (Bónusz: +{(final_score - cand.score):.4f})")
        if reason:
            print(f"  ➔ OKOK:         {reason}")
        print("-" * 50)

if __name__ == "__main__":
    test_query = "FERRO Algeo bidécsaptelep"
    trace_pipeline(test_query)
