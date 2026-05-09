import pandas as pd
import json

df = pd.read_excel('results_gliner_batch_20260508_145704.xlsx')

with open('batch_summary_temp.txt', 'w', encoding='utf-8') as f:
    f.write('--- ÁLTALÁNOS STATISZTIKA ---\n')
    f.write(df['Top1_Status'].value_counts().to_string() + '\n\n')
    
    f.write('--- NEM MATCH OKOK ---\n')
    nem_match = df[df['Top1_Status'] == 'NEM MATCH']
    if not nem_match.empty:
        f.write(nem_match['Top1_Reason'].value_counts().head(10).to_string() + '\n\n')
    
    f.write('--- VARIÁCIÓ OKOK ---\n')
    variacio = df[df['Top1_Status'] == 'VARIÁCIÓ']
    if not variacio.empty:
        f.write(variacio['Top1_Reason'].value_counts().head(10).to_string() + '\n\n')
        
    f.write('--- NÉHÁNY NEM MATCH PÉLDA ---\n')
    for idx, row in nem_match.head(10).iterrows():
        f.write('Keresés: ' + str(row['Query_Text']) + '\n')
        f.write('Találat: ' + str(row['Top1_Product']) + '\n')
        f.write('Ok:      ' + str(row['Top1_Reason']) + '\n\n')
