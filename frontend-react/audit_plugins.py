import json, re, pathlib

# 1) Check merged dictionary (translations.json + extra.json) has the order-tracking keys
with open('src/i18n/translations.json', encoding='utf-8') as f:
    t = json.load(f)
with open('src/i18n/extra.json', encoding='utf-8') as f:
    e = json.load(f)
merged_en = {**e['en'], **t['en']}
merged_ar = {**e['ar'], **t['ar']}
order_keys = [
    'customer.msg.order_received', 'customer.msg.order_preparing', 'customer.msg.order_ready_on_way',
    'customer.msg.order_received_explanation', 'customer.msg.order_preparing_explanation', 'customer.msg.order_ready_on_way_explanation',
    'customer.msg.estimated_time_remaining', 'customer.msg.minutes',
    'react.created_success', 'react.updated_success', 'react.deleted_success',
    'react.confirm_delete_category', 'react.confirm_delete_item', 'react.confirm_delete_user',
    'shared.close', 'shared.password_rule', 'react.prep_minutes_label', 'react.prep_minutes_hint', 'react.prep_minutes_invalid',
]
for k in order_keys:
    print(k, 'EN:', k in merged_en, '| AR:', k in merged_ar)

# 2) Placeholder audit: find <input ... value="literal" ...> or value= with non-binding literal
print('\n=== Inputs with literal value= (potential placeholder abuse) ===')
root = pathlib.Path('.')
hits = []
for f in root.rglob('*'):
    if f.suffix not in ('.jsx', '.js'):
        continue
    if 'node_modules' in f.parts or 'dist' in f.parts:
        continue
    text = f.read_text(encoding='utf-8', errors='ignore')
    for m in re.finditer(r'<input[^>]*?\svalue\s*=\s*["\']([^"\']*)["\']', text):
        literal = m.group(1)
        if not literal.startswith('{'):
            hits.append((f.relative_to('.'), m.group(0)[:120], literal))
for f, full, lit in hits:
    print(f, '=>', lit)
print('total literal value= inputs:', len(hits))

# 3) Toast usage: count showToast calls per file
print('\n=== showToast usage per file ===')
toast_hits = []
for f in root.rglob('*'):
    if f.suffix not in ('.jsx', '.js'):
        continue
    if 'node_modules' in f.parts or 'dist' in f.parts:
        continue
    text = f.read_text(encoding='utf-8', errors='ignore')
    n = len(re.findall(r'showToast', text))
    if n:
        toast_hits.append((f.relative_to('.'), n))
for f, n in toast_hits:
    print(f, 'showToast x', n)
