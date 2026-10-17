"""Verify every translation key has BOTH an English and an Arabic value."""
import re, sys

FILES = [
    r'D:\MTFOODA\full stack & python\full stack\Menu\js\i18n-core.js',
    r'D:\MTFOODA\full stack & python\full stack\Menu\js\restaurant-i18n.js',
    r'D:\MTFOODA\full stack & python\full stack\Menu\js\customer-i18n.js',
    r'D:\MTFOODA\full stack & python\full stack\Menu\admin\admin_dashboard\admin-i18n.js',
    r'D:\MTFOODA\full stack & python\full stack\Menu\branch-dashboard\branch-i18n.js',
]

KEY_RE = re.compile(r"'([a-z_][a-z0-9_.-]*)':\s*'((?:[^'\\]|\\.)*)'")

all_ok = True
for path in FILES:
    with open(path, 'r', encoding='utf-8') as fh:
        text = fh.read()
    keys = KEY_RE.findall(text)
    en = {}
    ar = {}
    # Split by 'en:' and 'ar:' sections
    en_block = text.split('en:')[1].split('ar:')[0] if 'en:' in text and 'ar:' in text else ''
    ar_block = text.split('ar:')[1].split('});')[0] if 'ar:' in text else ''
    for k, v in KEY_RE.findall(en_block):
        en[k] = v
    for k, v in KEY_RE.findall(ar_block):
        ar[k] = v
    missing_ar = sorted(set(en) - set(ar))
    missing_en = sorted(set(ar) - set(en))
    name = path.split('Menu')[1].lstrip('\\/')
    status = 'OK' if not missing_ar and not missing_en else 'MISMATCH'
    if status != 'OK':
        all_ok = False
    print(f'{name}: en={len(en)} ar={len(ar)} -> {status}')
    if missing_ar:
        print(f'   keys missing ARABIC ({len(missing_ar)}): {", ".join(missing_ar[:10])}')
    if missing_en:
        print(f'   keys missing ENGLISH ({len(missing_en)}): {", ".join(missing_en[:10])}')

print('\nRESULT:', 'ALL DICTIONARIES PAIRED' if all_ok else 'MISMATCHES FOUND')
sys.exit(0 if all_ok else 1)