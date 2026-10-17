import json, re, pathlib

path = 'src/i18n/translations.json'
with open(path, encoding='utf-8') as f:
    t = json.load(f)
# The app (I18nContext.jsx) merges extra.json under translations.json —
# keys may live in either file, so audit against the merged dictionary.
with open('src/i18n/extra.json', encoding='utf-8') as f:
    e = json.load(f)

used = set()
root = pathlib.Path('.')
for f in root.rglob('*'):
    if f.suffix not in ('.jsx', '.js'):
        continue
    if 'node_modules' in f.parts or 'dist' in f.parts:
        continue
    text = f.read_text(encoding='utf-8', errors='ignore')
    # Negative lookbehind: plain t('key') calls only — not get('key') / set('key').
    for m in re.finditer(r"(?<![A-Za-z0-9_$])t\(\s*['\"]([A-Za-z0-9_.]+)['\"]\s*\)", text):
        used.add(m.group(1))

merged_en = {**e['en'], **t['en']}
merged_ar = {**e['ar'], **t['ar']}
all_keys = set(merged_en) | set(merged_ar)
missing_en = sorted(k for k in used if k not in merged_en)
missing_ar = sorted(k for k in used if k not in merged_ar)

print('USED (unique):', len(used))
print('TOTAL merged en keys:', len(merged_en), 'ar keys:', len(merged_ar))
print('MISSING FROM EN:', len(missing_en))
for k in missing_en:
    print('  E:', k)
print('MISSING FROM AR:', len(missing_ar))
for k in missing_ar:
    print('  A:', k)

# Show the component/function for each missing key
for k in missing_en:
    print('--- source for', k)
    for f in root.rglob('*'):
        if f.suffix in ('.jsx', '.js'):
            if k in f.read_text(encoding='utf-8', errors='ignore'):
                print('   ', f.relative_to('.'))
