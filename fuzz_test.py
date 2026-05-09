from rapidfuzz import fuzz

pairs = [
    ('vizszigeteles', 'vizszigetelo'),
    ('mosdo csaptelep', 'kadtolto csaptelep'),
    ('bidecsaptelep', 'kadtolto csaptelep'),
    ('bidecsaptelep', 'ferro algeo - kadtolto csaptelep'),
    ('sarokszelep', 'kombi sarokszelep'),
    ('ragaszto', 'csemperagaszto'),
    ('vakolat', 'alapvakolat'),
    ('mosdocscsaptelep', 'mosdo csaptelep'),
    ('bidé', 'bidécsaptelep'),
]

print(f"{'Pair':<50} | WRatio | Token_Set | Partial")
print('-'*80)
for q, p in pairs:
    wr = fuzz.WRatio(q, p)
    ts = fuzz.token_set_ratio(q, p)
    pr = fuzz.partial_ratio(q, p)
    print(f"{q + ' vs ' + p:<50} | {wr:6.1f} | {ts:9.1f} | {pr:7.1f}")
