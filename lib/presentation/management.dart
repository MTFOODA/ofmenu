import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';

import '../domain/catalog.dart';
import 'shared.dart';
import 'shopping.dart';

class Management extends StatelessWidget {
  final Catalog data;
  final String page;
  final String? rid, bid;
  final void Function(String?, String?, String) select;
  const Management(
    this.data,
    this.page,
    this.rid,
    this.bid,
    this.select, {
    super.key,
  });
  @override
  Widget build(BuildContext c) {
    final t = c.t,
        admin = data.role == 'admin',
        branchUser = data.role == 'branch';
    final restaurants = data
        .list('restaurants')
        .where((e) => e['archived'] == null)
        .toList();
    final r =
        restaurants.where((e) => e['id'] == rid).firstOrNull ??
        restaurants.firstOrNull;
    final id = r?['id'] as String?;
    final branches = data
        .list('branches')
        .where((e) => e['rid'] == id)
        .toList();
    final b =
        branches.where((e) => e['id'] == bid).firstOrNull ??
        branches.firstOrNull;
    final branch = b?['id'] as String?;
    final seats = data
        .list('seats')
        .where((e) => e['bid'] == branch && e['active'] == true);
    final cats = data.list('categories').where((e) => e['rid'] == id).toList();
    final items = data.list('items').where((e) => e['rid'] == id).toList();
    final ctx = <String, dynamic>{'rid': id, 'bid': branch};
    Future<void> edit(String type, [Data? existing]) async {
      final out = await sheet<Data>(
        c,
        (_) => Editor(type, existing, cats, branches, ctx, c, admin),
      );
      if (out == null || !c.mounted) return;
      final saved = await c.bloc.run(type, out);
      if (saved && c.mounted) c.toast(t('تم الحفظ', 'Saved'));
    }

    Widget add(String label, String type) => FilledButton.icon(
      onPressed: () => edit(type),
      icon: const Icon(Icons.add),
      label: Text(label),
    );
    Widget dropdown(
      List<Data> list,
      String? selected,
      String label,
      ValueChanged<String?> on,
    ) => DropdownButtonFormField<String>(
      key: ValueKey('$label-$selected'),
      initialValue: selected,
      isExpanded: true,
      decoration: InputDecoration(labelText: label),
      items: [
        for (final e in list)
          DropdownMenuItem(
            value: e.str('id'),
            child: Text(c.label(e), overflow: TextOverflow.ellipsis),
          ),
      ],
      onChanged: on,
    );
    Widget row(String type, Data e, {String? subtitle}) => Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            SizedBox(
              width: 200,
              child: stack([
                Text(
                  c.label(e),
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 17,
                  ),
                ),
                if (subtitle != null) Text(subtitle),
              ], gap: 3),
            ),
            Wrap(
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                if (type == 'restaurant')
                  IconButton(
                    tooltip: t('فتح', 'Open'),
                    icon: const Icon(Icons.open_in_new),
                    onPressed: () => select(e['id'], null, 'info'),
                  ),
                if (type == 'branch')
                  IconButton(
                    tooltip: t('الطاولات', 'Tables'),
                    icon: const Icon(Icons.table_restaurant),
                    onPressed: () => select(id, e['id'], 'layout'),
                  ),
                IconButton(
                  tooltip: t('تعديل', 'Edit'),
                  icon: const Icon(Icons.edit_outlined),
                  onPressed: () => edit(type, e),
                ),
                Switch(
                  value: e['active'],
                  onChanged: (_) => c.bloc.run('toggle', {
                    'id': e['id'],
                    'type': type == 'category'
                        ? 'categories'
                        : type == 'branch'
                        ? 'branches'
                        : '${type}s',
                  }),
                ),
                if (type == 'restaurant')
                  IconButton(
                    tooltip: t('أرشفة', 'Archive'),
                    icon: const Icon(Icons.archive_outlined),
                    onPressed: () async {
                      if (await confirm(
                            c,
                            t(
                              'أرشفة المطعم وفروعه؟',
                              'Archive this restaurant?',
                            ),
                          ) &&
                          c.mounted) {
                        await c.bloc.run('archive', {'id': e['id']});
                      }
                    },
                  ),
              ],
            ),
          ],
        ),
      ),
    );
    if (page == 'restaurants') {
      return stack([
        add(t('إضافة مطعم', 'New restaurant'), 'restaurant'),
        for (final e in restaurants)
          row('restaurant', e, subtitle: '${e['vat']}% VAT'),
      ]);
    }
    if (page == 'history') {
      final closed = data
          .list('restaurants')
          .where((e) => e['archived'] != null);
      return closed.isEmpty
          ? empty(c)
          : stack([
              for (final e in closed)
                panel([
                  title(c.label(e)),
                  Text(dateText(e['archived'])),
                  for (final br
                      in data
                          .list('branches')
                          .where((i) => i['rid'] == e['id']))
                    Text(c.label(br)),
                  Text(
                    '${t("الأصناف", "Items")}  ${data.list("items").where((i) => i["rid"] == e["id"]).length}',
                  ),
                  OutlinedButton(
                    onPressed: () => c.bloc.run('archive', {'id': e['id']}),
                    child: Text(t('استعادة', 'Restore')),
                  ),
                ]),
            ]);
    }
    if (page == 'audit') {
      return stack([
        for (final e in data.list('audit'))
          Card(
            child: ListTile(
              leading: const Icon(Icons.history),
              title: Text(e.str('action')),
              subtitle: Text(
                '${data.find("people", e["actor"])?["name"] ?? ""} • ${dateText(e["at"])}',
              ),
            ),
          ),
      ]);
    }
    if (page == 'home') {
      final orders = data.list('orders');
      final completed = orders.where((o) => o['status'] == 'completed');
      final stats = <(IconData, String, String, String)>[
        if (admin)
          (
            Icons.storefront,
            t('المطاعم', 'Restaurants'),
            '${restaurants.length}',
            'restaurants',
          ),
        (
          Icons.schedule,
          t('طلبات مفتوحة', 'Open orders'),
          '${orders.where(openOrder).length}',
          'orders',
        ),
        (
          Icons.payments_outlined,
          t('إيراد الطلبات المكتملة', 'Completed sales'),
          c.cash(completed.fold<num>(0, (n, e) => n + e['total'])),
          'orders',
        ),
        (
          Icons.group_outlined,
          t('فريق العمل', 'Staff'),
          '${data.list("people").where((p) => ["owner", "branch"].contains(p["role"])).length}',
          'people',
        ),
        if (!branchUser)
          (
            Icons.location_on_outlined,
            t('الفروع', 'Branches'),
            '${data.list("branches").length}',
            'branches',
          ),
        (
          Icons.table_restaurant,
          t('أماكن مشغولة', 'Occupied seats'),
          '${data.list("seats").where((s) => s["busy"]).length}',
          'layout',
        ),
      ];
      return stack([
        title(
          c.label(
            branchUser
                ? b
                : admin
                ? null
                : r,
          ),
        ),
        Text(t('ملخص آخر ٢٠٠ طلب', 'Based on the latest 200 orders')),
        tiles([
          for (final e in stats)
            Card(
              child: InkWell(
                onTap: () => select(id, branch, e.$4),
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: stack([
                    Align(
                      alignment: AlignmentDirectional.centerStart,
                      child: CircleAvatar(
                        backgroundColor: amber,
                        foregroundColor: espresso,
                        child: Icon(e.$1),
                      ),
                    ),
                    Text(e.$2),
                    title(e.$3),
                  ]),
                ),
              ),
            ),
        ], width: 218),
        if (admin && r == null)
          add(t('أضف أول مطعم', 'Create your first restaurant'), 'restaurant'),
        title(t('أحدث الطلبات', 'Recent orders')),
        if (orders.isEmpty) empty(c),
        for (final o in orders.take(6))
          Card(
            child: ListTile(
              onTap: () => select(id, branch, 'orders'),
              title: Text('#${o["number"]} • ${seatName(c, o["label"])}'),
              subtitle: Text(dateText(o['placed'])),
              trailing: Text(c.cash(o['total'])),
            ),
          ),
      ]);
    }
    final needsBranch = ['layout', 'availability', 'menu'].contains(page);
    final users = ['people', 'customers', 'admins'].contains(page);
    if (r == null && !users) {
      return add(t('إضافة مطعم', 'New restaurant'), 'restaurant');
    }
    final header = <Widget>[
      if (admin && r != null && !['customers', 'admins'].contains(page))
        dropdown(
          restaurants,
          id,
          t('المطعم', 'Restaurant'),
          (v) => select(v, null, page),
        ),
      if (needsBranch && !branchUser && b != null)
        dropdown(
          branches,
          branch,
          t('الفرع', 'Branch'),
          (v) => select(id, v, page),
        ),
    ];
    if (needsBranch && b == null) {
      return stack([
        ...header,
        empty(c, t('أضف فرع أولًا', 'Create a branch first')),
        if (!branchUser) add(t('إضافة فرع', 'New branch'), 'branch'),
      ]);
    }
    if (users) {
      final people = data
          .list('people')
          .where(
            (v) => switch (page) {
              'admins' => v['role'] == 'admin',
              'customers' => v['role'] == 'customer',
              _ => v['rid'] == id && ['owner', 'branch'].contains(v['role']),
            },
          );
      return stack([
        ...header,
        if (!branchUser && page != 'customers')
          FilledButton.icon(
            onPressed: () => edit('assign', {
              'role': page == 'admins'
                  ? 'admin'
                  : admin
                  ? 'owner'
                  : 'branch',
            }),
            icon: const Icon(Icons.person_add_alt),
            label: Text(t('تعيين مستخدم مسجّل', 'Assign a registered user')),
          ),
        if (people.isEmpty) empty(c),
        for (final e in people)
          panel([
            Text('${e["name"]} • @${e["username"]}'),
            SelectableText(e.str('email')),
            Text(
              '${e["phone"]}  ${e["role"]}  ${c.label(data.find("branches", e["bid"]))}',
            ),
            if (!branchUser &&
                data.me['id'] != e['id'] &&
                (admin || e['role'] == 'branch'))
              Wrap(
                children: [
                  TextButton(
                    onPressed: () => edit('assign', e),
                    child: Text(t('الصلاحية', 'Role')),
                  ),
                  TextButton(
                    onPressed: () async {
                      if (await confirm(
                            c,
                            t('تغيير حالة الحساب؟', 'Change account status?'),
                          ) &&
                          c.mounted) {
                        await c.bloc.run('user_state', {'id': e['id']});
                      }
                    },
                    child: Text(
                      e['active']
                          ? t('تعطيل', 'Disable')
                          : t('تفعيل', 'Enable'),
                    ),
                  ),
                ],
              ),
          ]),
      ]);
    }
    if (page == 'info') {
      return stack([
        ...header,
        panel([
          title(c.label(r)),
          Text('${t("ضريبة القيمة المضافة", "VAT")}  ${r!["vat"]}%'),
          for (final v in (r['info'] as Data).values)
            if (v.toString().isNotEmpty) SelectableText('$v'),
          FilledButton(
            onPressed: () => edit('restaurant', r),
            child: Text(t('تعديل البيانات', 'Edit details')),
          ),
        ]),
      ]);
    }
    if (page == 'branches') {
      return stack([
        ...header,
        add(t('إضافة فرع', 'Add branch'), 'branch'),
        for (final e in branches) row('branch', e, subtitle: e['code']),
      ]);
    }
    if (page == 'layout') {
      return stack([
        ...header,
        FilledButton.icon(
          onPressed: () => edit('layout', {
            for (final kind in ['table', 'chair'])
              kind: seats.where((e) => e['kind'] == kind).length,
          }),
          icon: const Icon(Icons.tune),
          label: Text(t('تحديد أعداد الطاولات والكراسي', 'Configure seating')),
        ),
        tiles([
          for (final e in seats)
            panel([
              Icon(
                e['kind'] == 'table' ? Icons.table_restaurant : Icons.chair_alt,
                color: e['busy'] ? Colors.orange : Colors.green,
              ),
              Text(seatName(c, "${e['kind']} ${e['number']}")),
              Text(e['busy'] ? t('مشغول', 'Busy') : t('متاح', 'Free')),
            ]),
        ], width: 130),
      ]);
    }
    if (page == 'menu') {
      return stack([...header, Menu(data, id!, branch!, false)]);
    }
    Widget availability(Data e) => Card(
      child: SwitchListTile(
        title: Text(c.label(e)),
        value: e['active'] && data.available(branch, e['id']),
        onChanged: !e['active']
            ? null
            : (v) => c.bloc.run('availability', {
                ...ctx,
                'id': e['id'],
                'available': v,
              }),
      ),
    );
    return stack([
      ...header,
      if (page == 'catalog')
        Wrap(
          spacing: 10,
          runSpacing: 8,
          children: [
            add(t('قسم', 'Category'), 'category'),
            if (cats.isNotEmpty) add(t('صنف', 'Item'), 'item'),
          ],
        ),
      for (final category in cats) ...[
        if (page == 'catalog')
          row('category', category)
        else
          availability(category),
        for (final item in items.where((i) => i['cid'] == category['id']))
          Padding(
            padding: const EdgeInsetsDirectional.only(start: 18),
            child: page == 'catalog'
                ? row('item', item, subtitle: c.cash(item['price']))
                : availability(item),
          ),
      ],
    ]);
  }
}

class Editor extends StatefulWidget {
  final String type;
  final Data? original;
  final List<Data> cats, branches;
  final Data scope;
  final BuildContext parent;
  final bool admin;
  const Editor(
    this.type,
    this.original,
    this.cats,
    this.branches,
    this.scope,
    this.parent,
    this.admin, {
    super.key,
  });
  @override
  State<Editor> createState() => _EditorState();
}

class _EditorState extends State<Editor> {
  final form = GlobalKey<FormState>();
  late final Data input;
  bool uploading = false;
  String error = '';
  @override
  void initState() {
    super.initState();
    final initial = widget.original ?? {};
    input = {
      ...widget.scope,
      'en': '',
      'vat': 0,
      'pos': 0,
      'minimum': 0,
      'maximum': 0,
      'notes': true,
      'visible': true,
      'cid': widget.cats.firstOrNull?['id'],
      ...initial,
      'info': <String, dynamic>{...?initial['info'] as Data?},
      for (final k in ['sizes', 'extras'])
        k: [
          for (final option in initial.rows(k)) <String, dynamic>{...option},
        ],
    };
    if (widget.type == 'assign') {
      input['rid'] = widget.scope['rid'];
      input['bid'] = widget.scope['bid'];
    }
  }

  Future<void> upload() async {
    final t = context.t;
    setState(() {
      uploading = true;
      error = '';
    });
    try {
      final file = (await FilePicker.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['jpg', 'jpeg', 'png', 'webp'],
      )).firstOrNull;
      if (file == null) return;
      if ((await file.length() ?? 4194305) > 4194304) throw ArgumentError();
      if (!mounted || !widget.parent.mounted) return;
      final url = await widget.parent.repo.upload(
        input['rid'],
        file.extension!.toLowerCase(),
        await file.readAsBytes(),
      );
      if (mounted) input['image'] = url;
    } catch (_) {
      if (mounted) {
        error = t(
          'راجع امتداد الصورة وحجمها حتى ٤ ميجابايت',
          'Use JPG, PNG or WebP up to 4 MB',
        );
      }
    } finally {
      if (mounted) setState(() => uploading = false);
    }
  }

  @override
  Widget build(BuildContext c) {
    final t = c.t, type = widget.type;
    Widget field(
      String key,
      String label, {
      Data? target,
      bool optional = false,
      bool number = false,
      bool decimal = false,
    }) {
      final map = target ?? input;
      return TextFormField(
        key: ValueKey((map, key)),
        initialValue: map.str(key),
        keyboardType: number
            ? TextInputType.numberWithOptions(decimal: decimal)
            : TextInputType.text,
        decoration: InputDecoration(labelText: label),
        onChanged: (v) => map[key] = v.trim(),
        validator: (value) {
          final v = value?.trim() ?? '';
          if (!optional && v.isEmpty) return t('الحقل مطلوب', 'Required');
          if (number &&
              !(decimal
                      ? RegExp(r'^\d{1,8}(\.\d{1,2})?$')
                      : RegExp(r'^\d{1,5}$'))
                  .hasMatch(v)) {
            return t('رقم غير صحيح', 'Invalid number');
          }
          map[key] = number ? num.parse(v) : v;
          return null;
        },
      );
    }

    Widget selectField(String key, String label, Map<String, String> options) =>
        DropdownButtonFormField<String>(
          decoration: InputDecoration(labelText: label),
          initialValue: options.containsKey(input[key]) ? input[key] : null,
          isExpanded: true,
          items: [
            for (final e in options.entries)
              DropdownMenuItem(value: e.key, child: Text(e.value)),
          ],
          onChanged: (v) => setState(() => input[key] = v),
          validator: (v) =>
              v == null ? t('اختار قيمة', 'Choose a value') : null,
        );
    Widget options(String key, String label) {
      final list = input.rows(key);
      return stack([
        for (final opt in list)
          Card(
            key: ObjectKey(opt),
            child: Padding(
              padding: const EdgeInsets.all(10),
              child: stack([
                field('ar', t('الاسم بالعربي', 'Arabic name'), target: opt),
                field(
                  'en',
                  t('بالإنجليزي', 'English name'),
                  target: opt,
                  optional: true,
                ),
                Row(
                  children: [
                    Expanded(
                      child: field(
                        'price',
                        t('السعر', 'Price'),
                        target: opt,
                        number: true,
                        decimal: true,
                      ),
                    ),
                    IconButton(
                      onPressed: () => setState(() {
                        list.remove(opt);
                        if (key == 'extras') input['maximum'] = list.length;
                      }),
                      icon: const Icon(Icons.delete_outline),
                    ),
                  ],
                ),
              ]),
            ),
          ),
        OutlinedButton.icon(
          onPressed: () => setState(() {
            list.add(<String, dynamic>{'price': 0, 'en': ''});
            if (key == 'extras') input['maximum'] = list.length;
          }),
          icon: const Icon(Icons.add),
          label: Text(label),
        ),
      ]);
    }

    return Form(
      key: form,
      child: stack([
        title(switch (type) {
          'item' => t('تفاصيل الصنف', 'Menu item'),
          'category' => t('القسم', 'Category'),
          'layout' => t('توزيع الأماكن', 'Seating'),
          'restaurant' => t('المطعم', 'Restaurant'),
          'branch' => t('الفرع', 'Branch'),
          _ => t('صلاحية الحساب', 'Account role'),
        }),
        if (type == 'layout') ...[
          field('table', t('عدد الطاولات', 'Number of tables'), number: true),
          field('chair', t('عدد الكراسي', 'Number of chairs'), number: true),
        ] else if (type == 'assign') ...[
          Text(
            t(
              'لازم المستخدم يسجّل ويأكد بريده أولًا',
              'User must sign up and verify their email first.',
            ),
          ),
          field('email', t('البريد الإلكتروني', 'Email')),
          selectField('role', t('الدور', 'Role'), {
            'customer': t('عميل', 'Customer'),
            if (widget.admin) 'admin': t('مدير المنصة', 'Administrator'),
            if (widget.admin && input['rid'] != null)
              'owner': t('مسؤول المطعم', 'Restaurant manager'),
            if (widget.branches.isNotEmpty)
              'branch': t('موظف فرع', 'Branch staff'),
          }),
          if (input['role'] == 'branch')
            selectField('bid', t('الفرع', 'Branch'), {
              for (final e in widget.branches) e.str('id'): c.label(e),
            }),
        ] else ...[
          field('ar', t('الاسم بالعربي', 'Arabic name')),
          field('en', t('الاسم بالإنجليزي', 'English name'), optional: true),
          if (type == 'branch') field('code', t('كود الفرع', 'Branch code')),
          if (type == 'restaurant' && widget.original != null)
            field(
              'vat',
              t('نسبة الضريبة %', 'VAT %'),
              number: true,
              decimal: true,
            ),
          if (type == 'branch' || type == 'restaurant')
            for (final e in {
              'description': t('الوصف', 'Description (AR)'),
              'description_en': t('الوصف بالإنجليزي', 'Description (EN)'),
              'address': t('العنوان', 'Address'),
              'phone': t('الهاتف', 'Phone'),
              'whatsapp': 'WhatsApp',
              'hours': t('ساعات العمل', 'Opening hours'),
              'maps': 'Google Maps',
            }.entries)
              field(e.key, e.value, optional: true, target: input['info']),
          if (['item', 'category'].contains(type))
            field('pos', t('ترتيب العرض', 'Display order'), number: true),
          if (type == 'item') ...[
            selectField('cid', t('القسم', 'Category'), {
              for (final e in widget.cats) e.str('id'): c.label(e),
            }),
            field(
              'description',
              t('الوصف', 'Description (AR)'),
              optional: true,
            ),
            field(
              'description_en',
              t('الوصف بالإنجليزي', 'Description (EN)'),
              optional: true,
            ),
            field(
              'price',
              t('السعر بالجنيه', 'Price in EGP'),
              number: true,
              decimal: true,
            ),
            if (input.str('image').startsWith('https://'))
              Image.network(
                input['image'],
                height: 110,
                errorBuilder: (_, _, _) => const Icon(Icons.broken_image),
              ),
            OutlinedButton.icon(
              onPressed: uploading ? null : upload,
              icon: const Icon(Icons.image_outlined),
              label: Text(t('رفع صورة', 'Upload image')),
            ),
            for (final e in {
              'visible': t('إظهار للعميل', 'Visible to customers'),
              'notes': t('السماح بملاحظات', 'Allow notes'),
            }.entries)
              SwitchListTile(
                value: input[e.key],
                title: Text(e.value),
                onChanged: (v) => setState(() => input[e.key] = v),
              ),
            options('sizes', t('إضافة حجم', 'Add size')),
            options('extras', t('إضافة اختيار إضافي', 'Add extra')),
            if (input.rows('extras').isNotEmpty) ...[
              field(
                'minimum',
                t('أقل عدد إضافات', 'Minimum extras'),
                number: true,
              ),
              field(
                'maximum',
                t('أقصى عدد إضافات', 'Maximum extras'),
                number: true,
              ),
            ],
          ],
        ],
        if (error.isNotEmpty)
          Text(error, style: TextStyle(color: Theme.of(c).colorScheme.error)),
        FilledButton(
          onPressed: uploading
              ? null
              : () {
                  if (!form.currentState!.validate()) return;
                  if (type == 'item' &&
                      ((input['minimum'] as num) > input['maximum'] ||
                          input['maximum'] > input.rows('extras').length)) {
                    setState(
                      () => error = t(
                        'راجع حدود الإضافات',
                        'Check extras limits',
                      ),
                    );
                    return;
                  }
                  Navigator.pop(c, input);
                },
          child: Text(t('حفظ', 'Save')),
        ),
      ]),
    );
  }
}
