import pandas as pd
import sys

sys.stdout.reconfigure(encoding='utf-8')
file_path = 'results_gliner_batch_20260508_122154.xlsx'
df = pd.read_excel(file_path)

print('--- Általános Statisztika ---')
print(df['Top1_Status'].value_counts())

print('\n--- Érvényes Egységek (GLiNER_Unit_Valid) ---')
print(df['GLiNER_Unit_Valid'].value_counts())

print('\n--- VARIÁCIÓ okok ---')
variations = df[df['Top1_Status'] == 'VARIÁCIÓ']
if not variations.empty:
    print(variations['Top1_Reason'].value_counts().head(10))

print('\n--- Hiányzó kinyerések (Brand, Product, Model is üres) ---')
missing_all = df[(df['GLiNER_Brand'].isna() | (df['GLiNER_Brand'] == '')) & 
                 (df['GLiNER_Product'].isna() | (df['GLiNER_Product'] == '')) & 
                 (df['GLiNER_Model'].isna() | (df['GLiNER_Model'] == ''))]
print(f'Ilyen sorok száma: {len(missing_all)}')

print('\n--- Eltérő terméktípus miatti VARIÁCIÓK (Semantic Trap Guard) ---')
type_diffs = variations[variations['Top1_Reason'].str.contains('Eltérő terméktípus', na=False)]
print(f'Eltérő terméktípus miatti variációk száma: {len(type_diffs)}')
if not type_diffs.empty:
    for _, row in type_diffs.sample(min(3, len(type_diffs))).iterrows():
        print(f"Kért: {row['Input_Terméknév']} | Kapott (Top1): {row['Top1_Name']} | Reason: {row['Top1_Reason']}")

print('\n--- Eltérő méret miatti VARIÁCIÓK ---')
size_diffs = variations[variations['Top1_Reason'].str.contains('Eltérő méret', na=False)]
print(f'Eltérő méret miatti variációk száma: {len(size_diffs)}')
if not size_diffs.empty:
    for _, row in size_diffs.sample(min(3, len(size_diffs))).iterrows():
        print(f"Kért: {row['Input_Terméknév']} | Kapott (Top1): {row['Top1_Name']} | JSON: {row['Extracted_JSON']} | Reason: {row['Top1_Reason']}")

print('\n--- Csak Eltérő terméktípus (Nincs márka/méret/szín hiba) ---')
termek_only = variations[variations['Top1_Reason'] == 'Eltérő terméktípus (kért: ' + df['Input_Terméknév'] + ')']
if termek_only.empty:
    # Esetleg a 'kért: ...' regexes keresése, ha az Input_Terméknév nem pont az
    termek_only = variations[variations['Top1_Reason'].str.match(r'^Eltérő terméktípus \(kért: .+\)$')]

print(f'Ilyen esetek száma: {len(termek_only)}')
if not termek_only.empty:
    for _, row in termek_only.head(10).iterrows():
        print(f"Q: {row['Input_Terméknév']}\n   P: {row['Top1_Name']}\n   JSON: {row['Extracted_JSON']}\n   R: {row['Top1_Reason']}\n")

