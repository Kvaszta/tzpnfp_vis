import json
from rapidfuzz import fuzz
from normalizer import normalize_query
from search_engine import evaluate_candidate, _clean_model, _get_known_brands

class FakeCandidate:
    def __init__(self, score, payload):
        self.score = score
        self.payload = payload

# Keresési adatok
extracted = {
    "brand": "FERRO",
    "product_name": "bidécsaptelep",
    "model_number": None,
    "color": None,
    "size": None,
    "unit": None
}
normalized = normalize_query(extracted)

print("Keresési adatok:")
print(json.dumps(normalized, indent=2, ensure_ascii=False))

# Jelöltek (szimulálva a Qdrant találatokat)
candidates = [
    FakeCandidate(0.8667, {"name": "FERRO ALGEO - kádtöltő csaptelep", "brand": "Ferro"}),
    FakeCandidate(0.6500, {"name": "FERRO ALGEO - mosdó csaptelep", "brand": "Ferro"}),
    FakeCandidate(1.0333, {"name": "Ferro Algeo mosogató csaptelep", "brand": ""}),
]

print("\n--- Értékelés lépésről lépésre ---\n")

for i, cand in enumerate(candidates):
    print(f"Jelölt #{i+1}: {cand.payload['name']} (Eredeti vector score: {cand.score})")
    
    # Részletes logolás a fuzz ratio-król
    q_name = normalized.get("product_name", "").lower()
    p_name = cand.payload.get("name", "").lower()
    
    token_set = fuzz.token_set_ratio(q_name, p_name)
    partial = fuzz.partial_ratio(q_name, p_name)
    
    print(f"  Terméknév vizsgálat ('{q_name}' vs '{p_name}'):")
    print(f"    - token_set_ratio: {token_set}")
    print(f"    - partial_ratio:   {partial}")
    
    status, reason, final_score = evaluate_candidate(cand, normalized)
    print(f"  Eredmény: [{status}] Score: {final_score:.4f} Reason: '{reason}'")
    print("-" * 50)
