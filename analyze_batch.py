import pandas as pd

df = pd.read_excel('results_deepseek_batch_20260507_224634.xlsx', engine='openpyxl')
print(f'Osszes sor: {len(df)}')
print(f'Oszlopok: {list(df.columns)}')
print()

# Statisztika
print('Statisztika:')
print(df['Top1_Status'].value_counts().to_string())
print()

# Fallback sorok (agent hiba miatt)
mask_fallback = df['Top1_Reason'].str.contains('fallback|Agent', case=False, na=False)
mask_ures = df['Top1_Reason'].str.contains('Ures|res v|lasz', case=False, na=False)
problemas = df[mask_fallback | mask_ures]

print(f'Fallback/Agent hiba sorok szama: {len(problemas)}')
print()

for idx, row in problemas.iterrows():
    nev = row.iloc[0]
    print(f'Sor #{idx+2}:  {nev}')
    print(f'  Status : {row["Top1_Status"]}')
    print(f'  Reason : {row["Top1_Reason"]}')
    print()

# Ha nincs match a reason-ben, nezzuk az osszes VARIACIO sort ami fallback lehet
print('--- OSSZES VARIACIO es NEM MATCH reason-nel ---')
for idx, row in df.iterrows():
    reason = str(row['Top1_Reason'])
    if 'fallback' in reason.lower() or 'agent' in reason.lower():
        print(f'#{idx+2}: {row.iloc[0]} | {row["Top1_Status"]} | {reason}')
