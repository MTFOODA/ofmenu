import 'package:flutter/material.dart';

import '../domain/catalog.dart';
import 'shared.dart';
import 'shopping.dart';

class Orders extends StatefulWidget {
  final Catalog data;
  const Orders(this.data, {super.key});
  @override
  State<Orders> createState() => _OrderState();
}

class _OrderState extends State<Orders> {
  String group = 'all', query = '';
  @override
  Widget build(BuildContext c) {
    final t = c.t, d = widget.data;
    final labels = {
      'pending': t('جديد', 'Pending'),
      'accepted': t('مقبول', 'Accepted'),
      'preparing': t('قيد التحضير', 'Preparing'),
      'ready': t('جاهز', 'Ready'),
      'completed': t('مكتمل', 'Completed'),
      'cancelled': t('ملغي', 'Cancelled'),
    };
    final all = d.list('orders');
    String location(Data o) => [
      c.label(d.find('restaurants', o['rid'])),
      c.label(d.find('branches', o['bid'])),
      seatName(c, o['label']),
    ].where((e) => e.isNotEmpty).join(' • ');
    final visible = all
        .where(
          (o) =>
              (group == 'all' ||
                  (group == 'pending'
                      ? o['status'] == 'pending'
                      : group == 'active'
                      ? openOrder(o) && o['status'] != 'pending'
                      : !openOrder(o))) &&
              '${o['number']} ${location(o)}'.toLowerCase().contains(query),
        )
        .toList();
    Future<void> change(Data order, String next) async {
      var minutes = 15;
      if (next == 'accepted') {
        final result = await sheet<int>(
          c,
          (d) => stack([
            title(t('وقت التحضير بالدقائق', 'Preparation time in minutes')),
            TextFormField(
              initialValue: '15',
              keyboardType: TextInputType.number,
              onChanged: (v) => minutes = int.tryParse(v) ?? 0,
            ),
            FilledButton(
              onPressed: () {
                if (minutes >= 1 && minutes <= 240) Navigator.pop(d, minutes);
              },
              child: Text(t('قبول الطلب', 'Accept order')),
            ),
          ]),
        );
        if (result == null) return;
      } else if (!await confirm(c, '${labels[next]} • #${order["number"]}؟')) {
        return;
      }
      if (c.mounted) {
        await c.bloc.run('advance', {
          'id': order['id'],
          'status': next,
          'minutes': minutes,
        });
      }
    }

    return stack([
      TextField(
        onChanged: (v) => setState(() => query = v.toLowerCase().trim()),
        decoration: InputDecoration(
          prefixIcon: const Icon(Icons.search),
          hintText: t(
            'رقم الطلب أو الفرع أو الطاولة',
            'Order number, branch or table',
          ),
        ),
      ),
      Wrap(
        spacing: 8,
        children: [
          for (final e in {
            'all': t('الكل', 'All'),
            'pending': t('جديد', 'New'),
            'active': t('قيد التنفيذ', 'In progress'),
            'closed': t('منتهي', 'Closed'),
          }.entries)
            ChoiceChip(
              label: Text(e.value),
              selected: e.key == group,
              onSelected: (_) => setState(() => group = e.key),
            ),
        ],
      ),
      if (visible.isEmpty) empty(c),
      tiles([
        for (final o in visible)
          panel([
            Row(
              children: [
                Expanded(child: title('#${o['number']}')),
                Chip(
                  label: Text(labels[o['status']]!),
                  backgroundColor: openOrder(o)
                      ? Theme.of(c).colorScheme.primaryContainer
                      : null,
                ),
              ],
            ),
            Text(location(o)),
            Text(dateText(o['placed'])),
            if (o['eta'] != null &&
                ['accepted', 'preparing'].contains(o['status']))
              Text(
                '${t("الجاهزية المتوقعة", "Expected ready")}  ${dateText(o["eta"])}',
              ),
            const Divider(height: 1),
            for (final line in o.rows('lines'))
              Row(
                children: [
                  Expanded(
                    child: Text(
                      '${line["qty"]} × ${c.label(line)}\n${details(c, line)}'
                          .trim(),
                    ),
                  ),
                  Text(c.cash(line['unit'] * line['qty'])),
                ],
              ),
            Text(
              '${t("الضريبة", "VAT")} ${o["vat"]}%  •  ${c.cash(o["total"] - o["subtotal"])}',
            ),
            title(c.cash(o['total'])),
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: Text(t('حركة الطلب', 'Order history')),
              children: [
                for (final e in o.rows('timeline'))
                  ListTile(
                    title: Text(labels[e['status']]!),
                    subtitle: Text(dateText(e['at'])),
                  ),
              ],
            ),
            if (openOrder(o)) ...[
              if (!d.customer)
                FilledButton(
                  onPressed: () =>
                      change(o, stages[stages.indexOf(o['status']) + 1]),
                  child: Text(labels[stages[stages.indexOf(o['status']) + 1]]!),
                ),
              if (!d.customer || o['status'] == 'pending')
                TextButton(
                  onPressed: () => change(o, 'cancelled'),
                  child: Text(t('إلغاء الطلب', 'Cancel order')),
                ),
            ],
          ]),
      ], width: 365),
    ]);
  }
}
