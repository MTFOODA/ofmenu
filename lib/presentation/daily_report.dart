import 'package:flutter/material.dart';

import '../application/controllers.dart';
import '../domain/catalog.dart';
import 'shared.dart';
import 'field_input.dart';

class DailyReport extends StatefulWidget {
  final Catalog data;
  final bool attendance;
  const DailyReport(this.data, {super.key, this.attendance = false});

  @override
  State<DailyReport> createState() => _DailyReportState();
}

class _DailyReportState extends State<DailyReport> {
  String? branch;
  Catalog get data => widget.data;
  bool get attendance => widget.attendance;
  @override
  Widget build(BuildContext c) {
    final t = c.t;
    final today =
        DateTime.tryParse(data.data.str('today')) ??
        DateUtils.dateOnly(DateTime.now());
    final date = DateTime.tryParse(data.data.str('day')) ?? today;
    final rows = data.list(attendance ? 'attendance' : 'summary');
    final selected = rows.any((e) => e['bid'] == branch) ? branch : null;
    final visible = rows.where((e) => selected == null || e['bid'] == selected);
    final completeCosts =
        rows.isNotEmpty && rows.every((r) => r['profit'] != null);
    num sum(String field) =>
        rows.fold<num>(0, (total, row) => total + (row[field] as num? ?? 0));
    void change(DateTime value) {
      c.bloc.add(
        SelectDay(
          value == today ? null : value.toIso8601String().substring(0, 10),
        ),
      );
    }

    return stack([
      Card(
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 10),
          child: Wrap(
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              IconButton(
                tooltip: t('اليوم السابق', 'Previous day'),
                icon: const Icon(Icons.arrow_back),
                onPressed: date.isAfter(DateTime(1900))
                    ? () => change(DateUtils.addDaysToDate(date, -1))
                    : null,
              ),
              TextButton.icon(
                icon: const Icon(Icons.calendar_today_outlined, size: 18),
                onPressed: () async {
                  final selection = await showDatePicker(
                    context: c,
                    initialDate: date,
                    firstDate: DateTime(1900),
                    lastDate: today,
                  );
                  if (selection != null && c.mounted) change(selection);
                },
                label: Text(date.toIso8601String().substring(0, 10)),
              ),
              IconButton(
                tooltip: t('اليوم التالي', 'Next day'),
                icon: const Icon(Icons.arrow_forward),
                onPressed: date.isBefore(today)
                    ? () => change(DateUtils.addDaysToDate(date, 1))
                    : null,
              ),
              TextButton(
                onPressed: () => change(today),
                child: Text(t('اليوم', 'Today')),
              ),
              Text(t('بتوقيت القاهرة', 'Cairo time')),
            ],
          ),
        ),
      ),
      if (attendance) ...[
        title(t('ساعات العمل اليومية', 'Daily attendance')),
        Text(
          t(
            'المدة محسوبة من جلسات النظام بدون تكرار وقت الأجهزة المتزامنة. عند انقطاع الاتصال لأكثر من دقيقتين ينتهي الحساب عند آخر اتصال مؤكد.',
            'Overlapping sessions count once. After a two-minute disconnect, time stops at the last confirmed connection.',
          ),
        ),
        if (rows.isEmpty)
          empty(
            c,
            t('مفيش حضور مسجل في اليوم ده', 'No attendance on this day'),
          ),
        for (final person in rows) attendanceRow(c, person),
      ] else ...[
        panel([
          title(t('ملخص المطعم', 'Restaurant summary')),
          Wrap(
            spacing: 22,
            runSpacing: 10,
            children: [
              for (final e in {
                'orders': t('الطلبات', 'Orders'),
                'waiting': t('بانتظار القبول', 'Awaiting acceptance'),
                'in_progress': t('قيد التنفيذ', 'In progress'),
                'completed': t('مكتمل', 'Completed'),
                'cancelled': t('ملغي', 'Cancelled'),
              }.entries)
                Column(children: [title('${sum(e.key)}'), Text(e.value)]),
              if (completeCosts)
                Column(
                  children: [
                    title(c.cash(sum('profit'))),
                    Text(t('صافي الربح', 'Net profit')),
                  ],
                ),
              Column(
                children: [
                  title(c.cash(sum('sales'))),
                  Text(t('المبيعات قبل الضريبة', 'Pre-tax sales')),
                ],
              ),
            ],
          ),
        ]),
        title(t('طلبات وأداء الفروع', 'Branch orders and performance')),
        if (rows.length > 1)
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              ChoiceChip(
                label: Text(t('كل الفروع', 'All branches')),
                selected: selected == null,
                onSelected: (_) => setState(() => branch = null),
              ),
              for (final row in rows)
                ChoiceChip(
                  label: Text(c.label(row)),
                  selected: selected == row['bid'],
                  onSelected: (_) => setState(() => branch = row['bid']),
                ),
            ],
          ),
        Text(
          t(
            'حسب يوم إنشاء الطلب. المكسب يساوي مبيعات الطلبات المكتملة قبل الضريبة ناقص التكلفة المسجلة للفرع.',
            'Grouped by order date. Profit equals completed sales before VAT less recorded branch costs.',
          ),
        ),
        if (rows.isEmpty)
          empty(
            c,
            t('أضف فرعًا لعرض تقاريره', 'Create a branch to see its reports'),
          ),
        tiles([for (final row in visible) branchRow(c, row)], width: 355),
      ],
    ]);
  }

  Widget attendanceRow(BuildContext c, Data person) {
    final t = c.t;
    final visits = person.rows('sessions');
    final elapsed = Duration(seconds: (person['seconds'] as num).toInt());
    final online = visits.any((e) => e['state'] == 'online');
    String pad(int n) => n.toString().padLeft(2, '0');
    return Card(
      child: ExpansionTile(
        leading: Icon(
          Icons.account_circle_outlined,
          color: online ? Colors.green : null,
        ),
        title: Text(person.str('name')),
        subtitle: Text(
          '${t("إجمالي الوقت", "Total time")}  ${pad(elapsed.inHours)}:${pad(elapsed.inMinutes % 60)}:${pad(elapsed.inSeconds % 60)}  •  ${visits.length} ${t("جلسة", "sessions")}',
        ),
        children: [
          for (final e in visits)
            ListTile(
              title: Text(c.label(data.find('branches', e['bid']))),
              subtitle: Text(
                '${t("دخول", "In")}  ${e["start"]}\n${switch (e["state"]) {
                  "online" => t("متصل الآن", "Online"),
                  "logout" => t("خروج", "Out"),
                  "reassigned" => t("تغيير الصلاحية", "Role changed"),
                  _ => t("انقطاع • آخر اتصال", "Disconnected • last seen"),
                }}  ${e.str("end")}',
              ),
            ),
        ],
      ),
    );
  }

  Widget branchRow(BuildContext c, Data row) {
    final t = c.t, profit = row['profit'] as num?;
    final metrics = <String, int>{
      t('الطلبات', 'Orders'): row['orders'],
      t('عملاء', 'Customers'): row['customers'] ?? 0,
      t('مكتمل', 'Completed'): row['completed'],
      t('ملغي', 'Cancelled'): row['cancelled'],
      t('بانتظار القبول', 'Awaiting acceptance'): row['waiting'] ?? 0,
      t('قيد التنفيذ', 'In progress'): row['in_progress'] ?? 0,
    };
    return panel([
      Row(
        children: [
          const CircleAvatar(
            backgroundColor: amber,
            foregroundColor: espresso,
            child: Icon(Icons.storefront),
          ),
          const SizedBox(width: 12),
          Expanded(child: title(c.label(row))),
        ],
      ),
      Wrap(
        spacing: 18,
        runSpacing: 10,
        children: [
          for (final e in metrics.entries)
            Column(children: [title('${e.value}'), Text(e.key)]),
        ],
      ),
      if (row['orders'] > 0)
        ExpansionTile(
          key: PageStorageKey('numbers-${row["bid"]}-${data.data["day"]}'),
          tilePadding: EdgeInsets.zero,
          title: Text(t('أرقام الطلبات', 'Order numbers')),
          children: [
            for (final entry in {
              'completed_numbers': t('مكتمل', 'Completed'),
              'cancelled_numbers': t('ملغي', 'Cancelled'),
              'waiting_numbers': t('بانتظار القبول', 'Awaiting acceptance'),
              'progress_numbers': t('قيد التنفيذ', 'In progress'),
            }.entries)
              if (row[entry.key] != null)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(entry.value),
                  subtitle: Text(
                    (row[entry.key] as List).map((n) => '#$n').join(' · '),
                    textDirection: TextDirection.ltr,
                  ),
                ),
          ],
        ),
      const Divider(height: 1),
      Text(
        '${t("المبيعات قبل الضريبة", "Pre-tax sales")}   ${c.cash(row["sales"])}',
      ),
      if (row['cost'] != null)
        Text('${t("التكلفة", "Costs")}   ${c.cash(row["cost"])}'),
      if (profit == null)
        Text(
          t(
            'المكسب غير محسوب لحين إدخال التكلفة',
            'Enter costs to calculate profit',
          ),
        )
      else
        Text(
          '${profit < 0 ? t("الخسارة", "Loss") : t("المكسب", "Profit")}   ${c.cash(profit.abs())}',
          style: TextStyle(
            fontSize: 20,
            fontWeight: FontWeight.bold,
            color: profit < 0
                ? Theme.of(c).colorScheme.error
                : Theme.of(c).colorScheme.primary,
          ),
        ),
      OutlinedButton.icon(
        onPressed: () => editCost(c, row),
        icon: const Icon(Icons.edit_outlined),
        label: Text(t('تكلفة اليوم', 'Daily costs')),
      ),
    ]);
  }

  Future<void> editCost(BuildContext c, Data row) async {
    final form = GlobalKey<FormState>();
    final day = data.data['day'];
    final t = c.t;
    String value = row.str('cost');
    final cost = await sheet<String>(
      c,
      (d) => Form(
        key: form,
        child: stack([
          title(c.label(row)),
          Text('$day'),
          TextFormField(
            initialValue: value,
            inputFormatters: const [FieldInput(FieldRule.money)],
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText: t(
                'إجمالي تكاليف الفرع بالجنيه',
                'Total branch costs in EGP',
              ),
            ),
            onChanged: (text) => value = text.trim(),
            validator: (_) => RegExp(r'^\d{1,12}(\.\d{1,2})?$').hasMatch(value)
                ? null
                : t('أدخل تكلفة صحيحة أو صفر', 'Enter a valid amount or zero'),
          ),
          FilledButton(
            onPressed: () {
              if (form.currentState!.validate()) Navigator.pop(d, value);
            },
            child: Text(t('حفظ', 'Save')),
          ),
        ]),
      ),
    );
    if (cost != null && c.mounted) {
      await c.bloc.run('daily_cost', {
        'bid': row['bid'],
        'day': day,
        'cost': cost,
      });
    }
  }
}
