import json

path = 'src/i18n/translations.json'
with open(path, encoding='utf-8') as f:
    t = json.load(f)

en = t['en']
keys = list(en.keys())
print('total en keys:', len(keys))
print('index of customer.msg.order_received:', keys.index('customer.msg.order_received') if 'customer.msg.order_received' in keys else 'MISSING')
print('index of customer.msg.estimated_time_remaining:', keys.index('customer.msg.estimated_time_remaining') if 'customer.msg.estimated_time_remaining' in keys else 'MISSING')
print('index of customer.msg.minutes:', keys.index('customer.msg.minutes') if 'customer.msg.minutes' in keys else 'MISSING')
print('index of customer.msg.order_preparing:', keys.index('customer.msg.order_preparing') if 'customer.msg.order_preparing' in keys else 'MISSING')
print('index of customer.msg.order_ready_on_way:', keys.index('customer.msg.order_ready_on_way') if 'customer.msg.order_ready_on_way' in keys else 'MISSING')

# show surrounding context of the customer.msg block
rel = keys
for i, k in enumerate(rel):
    if k == 'customer.msg.order_placed':
        print('--- customer.msg section context ---')
        print('start:', rel[max(0, i-2):i])
        print('end:', rel[i+1:i+8])

# check the AR section for order_received
ar = t['ar']
print('ar has customer.msg.order_received:', 'customer.msg.order_received' in ar)
