import 'dart:async';

import 'package:flutter/material.dart';

import '../domain/catalog.dart';
import 'shared.dart';

bool needsAnswer(Data order) =>
    order['asked_at'] != null && order['answer'] == null;

class OrderTracker extends StatefulWidget {
  final Data order;
  final String serverTime, location;
  const OrderTracker(this.order, this.serverTime, this.location, {super.key});
  @override
  State<OrderTracker> createState() => _OrderTrackerState();
}

class _OrderTrackerState extends State<OrderTracker> {
  Timer? timer;
  final elapsed = Stopwatch();
  late DateTime anchor;
  @override
  void initState() {
    super.initState();
    sync();
    timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && widget.order['eta'] != null) setState(() {});
    });
  }

  void sync() {
    anchor = DateTime.tryParse(widget.serverTime) ?? DateTime.now();
    elapsed
      ..reset()
      ..start();
  }

  @override
  void didUpdateWidget(OrderTracker old) {
    super.didUpdateWidget(old);
    if (old.serverTime != widget.serverTime) sync();
  }

  @override
  void dispose() {
    timer?.cancel();
    elapsed.stop();
    super.dispose();
  }

  @override
  Widget build(BuildContext c) {
    final t = c.t, o = widget.order;
    final stage = stages.indexOf(o['status']);
    final eta = DateTime.tryParse(o.str('eta'));
    final left = eta?.difference(anchor.add(elapsed.elapsed));
    final late = left != null && left <= Duration.zero;
    final labels = [
      t('في انتظار قبول الفرع', 'Waiting for the branch'),
      t('الفرع قبل الطلب', 'Order accepted'),
      t('المطبخ بيجهز طلبك', 'Preparing your order'),
      t('جاهز وفي طريقه للتربيزة', 'Ready for table service'),
      t('وصل للتربيزة', 'Delivered to your table'),
    ];
    return panel([
      Text(
        '${t("متابعة الطلب", "Tracking order")}  #${o["number"]}',
        style: Theme.of(c).textTheme.titleMedium,
      ),
      title(labels[stage]),
      Text(widget.location),
      ClipRRect(
        borderRadius: BorderRadius.circular(12),
        child: LinearProgressIndicator(
          minHeight: 9,
          value: (stage + 1) / stages.length,
          backgroundColor: amber.withValues(alpha: .2),
          color: amber,
        ),
      ),
      if (eta == null)
        Text(
          t(
            'الفرع هيحدد وقت التجهيز لما يقبل الطلب.',
            'The branch will set a ready time when it accepts your order.',
          ),
        )
      else ...[
        Text(
          '${t("موعد الجاهزية المتوقع", "Estimated ready time")}  ${dateText(o["eta"])}',
        ),
        if (late)
          Text(
            t('عدّى الموعد المتوقع', 'The estimated time has passed'),
            style: TextStyle(
              color: Theme.of(c).colorScheme.error,
              fontWeight: FontWeight.w700,
            ),
          )
        else if (o['status'] != 'ready')
          Text(
            '${t("متبقي تقريبًا", "Time remaining")}  ${left!.inMinutes}:${(left.inSeconds % 60).toString().padLeft(2, "0")}',
            style: Theme.of(c).textTheme.headlineSmall,
          ),
      ],
      for (final (i, label) in labels.indexed)
        Row(
          children: [
            Icon(
              i < stage
                  ? Icons.check_circle
                  : i == stage
                  ? Icons.radio_button_checked
                  : Icons.radio_button_off,
              size: 20,
              color: i <= stage
                  ? Theme.of(c).colorScheme.primary
                  : Theme.of(c).disabledColor,
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                label,
                style: TextStyle(
                  fontWeight: i == stage ? FontWeight.bold : FontWeight.normal,
                ),
              ),
            ),
          ],
        ),
      if (o['asked_at'] != null)
        DelayStatus(o, customer: true)
      else if (late)
        FilledButton.icon(
          icon: const Icon(Icons.notifications_active_outlined),
          label: Text(t('اسأل الفرع عن طلبي', 'Ask about my order')),
          onPressed: () async {
            final ok = await c.bloc.run('ask_delay', {'id': o['id']});
            if (ok && c.mounted) {
              c.toast(
                t('وصل سؤالك للفرع', 'Your question was sent to the branch'),
              );
            }
          },
        ),
      if (o['status'] == 'pending')
        TextButton(
          onPressed: () async {
            if (await confirm(c, t('إلغاء الطلب؟', 'Cancel this order?')) &&
                c.mounted) {
              await c.bloc.run('advance', {
                'id': o['id'],
                'status': 'cancelled',
              });
            }
          },
          child: Text(t('إلغاء الطلب', 'Cancel order')),
        ),
      ExpansionTile(
        title: Text(t('تفاصيل الطلب', 'Order details')),
        children: [
          for (final line in o.rows('lines'))
            ListTile(
              title: Text('${line["qty"]} × ${c.label(line)}'),
              subtitle: Text(
                [
                  if (line['size'] != null) c.label(line['size']),
                  ...line.rows('extras').map(c.label),
                  line.str('note'),
                ].where((v) => v.isNotEmpty).join(' • '),
              ),
              trailing: Text(c.cash(line['unit'] * line['qty'])),
            ),
          ListTile(
            title: Text(t('الإجمالي شامل الضريبة', 'Total including VAT')),
            trailing: Text(c.cash(o['total'])),
          ),
        ],
      ),
    ]);
  }
}

class DelayStatus extends StatelessWidget {
  final Data order;
  final bool customer;
  const DelayStatus(this.order, {super.key, required this.customer});
  @override
  Widget build(BuildContext c) {
    final t = c.t;
    final pending = needsAnswer(order);
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: amber.withValues(alpha: .15),
        borderRadius: BorderRadius.circular(16),
      ),
      child: stack([
        Row(
          children: [
            const Icon(Icons.notifications_active_outlined),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                pending
                    ? (customer
                          ? t(
                              'سؤالك وصل للفرع، في انتظار الرد',
                              'Question sent. Waiting for a reply',
                            )
                          : t(
                              'العميل بيسأل عن سبب التأخير',
                              'Customer is asking about a delay',
                            ))
                    : t('رد الفرع', 'Branch reply'),
                style: const TextStyle(fontWeight: FontWeight.bold),
              ),
            ),
          ],
        ),
        if (pending)
          Text(dateText(order['asked_at']))
        else ...[
          Text(order.str('answer')),
          Text(dateText(order['answered_at'])),
        ],
        if (!customer && pending)
          FilledButton.icon(
            icon: const Icon(Icons.reply),
            label: Text(t('رد على العميل', 'Reply to customer')),
            onPressed: () => reply(c),
          ),
      ], gap: 8),
    );
  }

  Future<void> reply(BuildContext c) async {
    final t = c.t;
    final key = GlobalKey<FormState>();
    String reason = '';
    final answer = await sheet<String>(
      c,
      (d) => Form(
        key: key,
        child: stack([
          title('${t("الرد على طلب", "Reply to order")} #${order["number"]}'),
          Text(seatName(c, order.str('label'))),
          TextFormField(
            maxLength: 400,
            minLines: 2,
            maxLines: 5,
            autofocus: true,
            decoration: InputDecoration(
              labelText: t('سبب التأخير', 'Reason for delay'),
            ),
            validator: (text) => (text ?? '').trim().isEmpty
                ? t('اكتب السبب', 'Enter a reason')
                : null,
            onChanged: (v) => reason = v.trim(),
          ),
          FilledButton.icon(
            icon: const Icon(Icons.send),
            label: Text(t('إرسال الرد', 'Send reply')),
            onPressed: () {
              if (key.currentState!.validate()) Navigator.pop(d, reason);
            },
          ),
        ]),
      ),
    );
    if (answer != null && c.mounted) {
      final ok = await c.bloc.run('reply_delay', {
        'id': order['id'],
        'answer': answer,
      });
      if (ok && c.mounted) c.toast(t('تم إرسال الرد', 'Reply sent'));
    }
  }
}
