import json

path = 'src/i18n/translations.json'
with open(path, encoding='utf-8') as f:
    t = json.load(f)

en = t['en']
ar = t['ar']

# New keys to add (both languages)
new_keys_en = {
    'customer.msg.order_received': 'Order Received',
    'customer.msg.order_preparing': 'Preparing',
    'customer.msg.order_ready_on_way': 'Ready / On The Way',
    'customer.msg.order_received_explanation': 'Your order has been received by the restaurant.',
    'customer.msg.order_preparing_explanation': 'The kitchen is preparing your order.',
    'customer.msg.order_ready_on_way_explanation': 'Your order is ready and on its way.',
    'customer.msg.estimated_time_remaining': 'Estimated time remaining',
    'customer.msg.minutes': 'minute(s)',
}

new_keys_ar = {
    'customer.msg.order_received': 'تم استلام طلبك',
    'customer.msg.order_preparing': 'قيد التحضير',
    'customer.msg.order_ready_on_way': 'جاهز / وصل',
    'customer.msg.order_received_explanation': 'استلم المطعم طلبك.',
    'customer.msg.order_preparing_explanation': 'المطبخ يقوم بتحضير طلبك.',
    'customer.msg.order_ready_on_way_explanation': 'تم تحضير طلبك ووصل.',
    'customer.msg.estimated_time_remaining': 'الوقت المتبقي التقديري',
    'customer.msg.minutes': 'دقيقة',
}

# The customer.msg.* keys live directly in en/ar dicts
def insert_sorted(d, new_items):
    # Build sorted list preserving the existing dict order for existing keys
    existing = [(k, d[k]) for k in d.keys()]
    for k, v in new_items.items():
        # find insertion point to keep alphabetical order
        inserted = False
        for i, (ek, ev) in enumerate(existing):
            if k < ek:
                existing.insert(i, (k, v))
                inserted = True
                break
        if not inserted:
            existing.append((k, v))
    # Rebuild dict
    return dict(existing)

en['customer.msg'] = insert_sorted(en.get('customer.msg', {}), new_keys_en)
ar['customer.msg'] = insert_sorted(ar.get('customer.msg', {}), new_keys_ar)

with open(path, 'w', encoding='utf-8') as f:
    json.dump(t, f, ensure_ascii=False, indent=4)

# Verify
with open(path, encoding='utf-8') as f:
    t2 = json.load(f)
en2 = t2['en']['customer.msg']
ar2 = t2['ar']['customer.msg']
print('en order_received:', en2.get('customer.msg.order_received'))
print('ar order_received:', ar2.get('customer.msg.order_received'))
print('en estimated_time_remaining:', en2.get('customer.msg.estimated_time_remaining'))
print('ar minutes:', ar2.get('customer.msg.minutes'))
print('TOTAL en keys:', len(t2['en']))
