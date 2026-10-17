# Scan frontend for i18n keys used but missing from translations.json
import json, re, pathlib

root = pathlib.Path('src')
used = {}  # key -> set of files

for f in root.rglob('*'):
    if f.suffix not in ('.jsx', '.js'):
        continue
    if 'node_modules' in f.parts or 'dist' in f.parts:
        continue
    text = f.read_text(encoding='utf-8', errors='ignore')
    for m in re.finditer(r"t\(\s*['\"]([A-Za-z0-9_.]+)['\"]\s*\)", text):
        used.setdefault(m.group(1), set()).add(str(f.relative_to(root)))

trans = json.loads((root / 'i18n' / 'translations.json').read_text(encoding='utf-8'))
en = trans.get('en', {})
ar = trans.get('ar', {})

print('=== KEYS USED IN FRONTEND (unique) ===')
for k in sorted(used):
    print(k)

print('\n=== MISSING FROM EN (used but not present) ===')
missing = [k for k in used if k not in en]
for k in sorted(missing):
    print(k)

print('\n=== MISSING FROM AR (used but not present) ===')
missing_ar = [k for k in used if k not in ar]
for k in sorted(missing_ar):
    print(k)

print('\n=== EN KEYS NOT USED but present (check relevance) ===')
used_set = set(used)
for k in sorted(en):
    if k not in used_set:
        print(k)
