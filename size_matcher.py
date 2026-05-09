import re

# Ismert mértékegységek listája
UNITS = [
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
    # Elektromos
    "w", "kw", "kwh", "v", "a"
]

def build_size_regex():
    # Szám (tizedesponttal vagy vesszővel)
    number_pattern = r'\d+(?:[.,]\d+)?'
    # Többszörös szám (pl. 60x30)
    # Csak X, x, × betűkkel összekötve
    compound_number_pattern = rf'{number_pattern}(?:\s*[xX×]\s*{number_pattern})*'
    
    # Mértékegységek (szóhatárral, hogy ne vágjunk le szavakat)
    units_pattern = r'(?:' + '|'.join(re.escape(u) for u in UNITS) + r')'
    
    # Keresünk egy számot/számkombinációt, opcionális szóközzel, majd az egységet
    # (?i) a case-insensitive kereséshez
    full_pattern = rf'(?i)({compound_number_pattern})\s*({units_pattern})\b'
    return re.compile(full_pattern)

SIZE_REGEX = build_size_regex()

def extract_size_and_unit(text: str) -> tuple[list[float] | None, str | None]:
    """
    Kikeresi a megadott szövegből a méretet és a mértékegységet.
    Pl. "Soudal 280 ml" -> ([280.0], "ml")
    Pl. "Csempe 60x30 cm" -> ([60.0, 30.0], "cm")
    
    Ha több találat is van (pl. "1 db 5 kg"), megpróbálja előnyben részesíteni a nem darabos egységet.
    """
    if not text:
        return None, None
    # 0. Keresés kapcsoló/keret kiosztásokra (pl. "kettes", "1-es", "egyes")
    gang_mapping = {
        r'\b(?:1-es|egyes)\b': 1.0,
        r'\b(?:2-es|kettes)\b': 2.0,
        r'\b(?:3-as|hármas)\b': 3.0,
        r'\b(?:4-es|négyes)\b': 4.0,
        r'\b(?:5-ös|ötös)\b': 5.0,
        r'\b(?:6-os|hatos)\b': 6.0
    }
    for pattern, value in gang_mapping.items():
        if re.search(pattern, text, re.IGNORECASE):
            return ([value], "es")

    matches = list(SIZE_REGEX.finditer(text))
    if not matches:
        return None, None
        
    # Kiválasztjuk a legjobb találatot. 
    # Preferáljuk azt, ami NEM darabszám, ha van más is (pl. 5 kg vs 1 db).
    piece_units = {"db", "szett", "set", "karton", "csomag", "pár", "par"}
    
    best_match = matches[0]
    for match in matches:
        unit = match.group(2).lower()
        if unit not in piece_units:
            best_match = match
            break
            
    raw_numbers = best_match.group(1)
    unit = best_match.group(2).lower()
    
    # Számok kinyerése a compound stringből
    parts = re.split(r'[xX×]', raw_numbers)
    nums = []
    for p in parts:
        p = p.strip().replace(',', '.')
        if p:
            try:
                nums.append(float(p))
            except ValueError:
                pass
                
    return (nums, unit) if nums else (None, None)

if __name__ == "__main__":
    # Tesztek
    tests = [
        "Mapei Keracolor FF Flex 112 középszürke fugázó 5 kg",
        "Soudal turbó akril festhető tömítő 280 ml",
        "Semmelrock Corona Brillant Lap 40x40x3,8cm homoksárga",
        "Valami cucc 1 db 2.5 literes",
        "Valami cucc 10x15 cm-es",
    ]
    for t in tests:
        print(f"{t} -> {extract_size_and_unit(t)}")
