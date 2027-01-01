import 'package:flutter/material.dart';

import '../domain/catalog.dart';
import 'shared.dart';
import 'field_input.dart';
import 'order_tracking.dart';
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
      'completed': t('تم التسليم', 'Delivered'),
      'cancelled': t('ملغي', 'Cancelled'),
    };
    final all = d.list('orders');
    String location(Data o) => [
      c.label(d.find('restaurants', o['rid'])),
      c.label(d.find('branches', o['bid'])),
      seatName(c, o['label']),
    ].where((e) => e.isNotEmpty).join(' • ');
    final current = d.customer ? all.where(openOrder).firstOrNull : null;
    final urgent = d.customer ? <Data>[] : all.where(needsAnswer).toList();
    final visible = all
        .where(
          (o) =>
              o != current &&
              (group == 'all' ||
                  (group == 'pending'
                      ? o['status'] == 'pending'
                      : group == 'active'
                      ? openOrder(o) && o['status'] != 'pending'
                      : o['status'] == group)) &&
              '${o['number']} ${location(o)}'.toLowerCase().contains(query),
        )
        .toList();
    Future<void> change(Data order, String next) async {
      var minutes = 15;
      if (next == 'accepted') {
        final result = await sheet<int>(
          c,
          (d) => stack([
            title('${t("قبول الطلب", "Accept order")} #${order["number"]}'),
            Text(location(order)),
            Text(
              t(
                'حدد المدة المتوقعة من دقيقة إلى ٢٤٠ دقيقة. هتظهر للعميل فور القبول.',
                'Enter 1–240 minutes. The customer sees the ready time on acceptance.',
              ),
            ),
            TextFormField(
              decoration: InputDecoration(
                labelText: t(
                  'وقت التحضير بالدقائق',
                  'Preparation time in minutes',
                ),
              ),
              initialValue: '15',
              inputFormatters: const [FieldInput(FieldRule.integer)],
              autovalidateMode: AutovalidateMode.onUserInteraction,
              validator: (v) {
                final n = int.tryParse(v ?? '') ?? 0;
                return n < 1 || n > 240
                    ? t('من ١ إلى ٢٤٠', 'Enter 1 to 240')
                    : null;
              },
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
      if (current != null)
        OrderTracker(
          current,
          d.data.str('server_time'),
          location(current),
          key: ValueKey(current['id']),
        ),
      if (urgent.isNotEmpty) ...[
        title(t('استفسارات التأخير', 'Delay inquiries')),
        for (final o in urgent)
          panel([
            title('#${o["number"]} • ${seatName(c, o.str("label"))}'),
            Text(labels[o['status']]!),
            DelayStatus(o, customer: false),
          ]),
      ],
      if (current == null || all.length > 1) ...[
        if (d.customer) title(t('سجل طلباتك', 'Order history')),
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
              if (!d.customer)
                'pending': t('بانتظار القبول', 'Awaiting acceptance'),
              if (!d.customer) 'active': t('قيد التنفيذ', 'In progress'),
              if (!d.customer) 'completed': t('تم التسليم', 'Delivered'),
              if (!d.customer) 'cancelled': t('ملغي', 'Cancelled'),
            }.entries)
              ChoiceChip(
                label: Text(e.value),
                selected: e.key == group,
                onSelected: (_) => setState(() => group = e.key),
              ),
          ],
        ),
        if (visible.isEmpty && urgent.isEmpty) empty(c),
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
              if (o['asked_at'] != null && (d.customer || !needsAnswer(o)))
                DelayStatus(o, customer: d.customer),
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
              if (openOrder(o) && !d.customer) ...[
                FilledButton(
                  onPressed: () =>
                      change(o, stages[stages.indexOf(o['status']) + 1]),
                  child: Text(switch (o['status']) {
                    'pending' => t('قبول وتحديد الوقت', 'Accept and set time'),
                    'accepted' => t('بدء التحضير', 'Start preparing'),
                    'preparing' => t('جاهز للتقديم', 'Ready to serve'),
                    _ => t(
                      'تأكيد التسليم على التربيزة',
                      'Confirm table delivery',
                    ),
                  }),
                ),
                TextButton(
                  onPressed: () => change(o, 'cancelled'),
                  child: Text(t('إلغاء الطلب', 'Cancel order')),
                ),
              ],
            ]),
        ], width: 365),
      ],
    ]);
  }
}
