import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';

import '../domain/catalog.dart';
import '../domain/menu_photo.dart';
import '../data/photo_compression.dart';
import 'dish_photo.dart';
import 'shared.dart';
import 'daily_report.dart';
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
      final saved = await sheet<bool>(
        c,
        (_) => Editor(type, existing, cats, branches, ctx, c, data.role),
      );
      if (saved == true && c.mounted) c.toast(t('تم الحفظ', 'Saved'));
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
              ],
            ),
          ],
        ),
      ),
    );
    Widget pending(Data invite) => ListTile(
      contentPadding: EdgeInsets.zero,
      leading: const Icon(Icons.schedule),
      title: Text(
        invite.str('username').isEmpty
            ? t('دعوة معلّقة', 'Pending invitation')
            : '@${invite['username']}',
      ),
      subtitle: Text(
        t('بانتظار التسجيل وتأكيد البريد', 'Awaiting email confirmation'),
      ),
      trailing: IconButton(
        tooltip: t('إلغاء الدعوة', 'Revoke invitation'),
        icon: const Icon(Icons.close),
        onPressed: () async {
          if (await confirm(c, t('إلغاء الدعوة؟', 'Revoke invitation?')) &&
              c.mounted) {
            await c.bloc.run('revoke_invitation', {'id': invite['id']});
          }
        },
      ),
    );
    Future<void> status(Data user) async {
      if (await confirm(c, t('تغيير حالة المستخدم؟', 'Change user status?')) &&
          c.mounted) {
        await c.bloc.run('user_state', {'id': user['id']});
      }
    }

    if (admin) {
      if (page == 'home') {
        final active = restaurants.where((e) => e['active'] == true).length;
        return stack([
          title(t('ملخص المطاعم', 'Restaurant overview')),
          Text(
            '${t("نشط", "Active")}  $active   •   ${t("متوقف", "Paused")}  ${restaurants.length - active}',
          ),
          FilledButton.icon(
            onPressed: () => select(null, null, 'restaurants'),
            icon: const Icon(Icons.storefront),
            label: Text(t('إدارة المطاعم', 'Manage restaurants')),
          ),
          Text(
            t(
              'عدد العملاء المختلفين اللي طلبوا من كل مطعم',
              'Unique customers who placed an order at each restaurant',
            ),
          ),
          if (restaurants.isEmpty) empty(c),
          tiles([
            for (final e in restaurants)
              panel([
                title(c.label(e)),
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const CircleAvatar(
                    backgroundColor: amber,
                    foregroundColor: espresso,
                    child: Icon(Icons.people_outline),
                  ),
                  title: Text('${e["customers"] ?? 0}'),
                  subtitle: Text(
                    t('إجمالي العملاء بدون تكرار', 'Unique customers overall'),
                  ),
                ),
                const Divider(),
                if (e.rows('locations').isEmpty)
                  Text(t('لا توجد فروع', 'No branches')),
                for (final location in e.rows('locations'))
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: const Icon(Icons.store_outlined),
                    title: Text(c.label(location)),
                    trailing: Text(
                      '${location["customers"]} ${t("عميل", "customers")}',
                    ),
                  ),
              ]),
          ]),
        ]);
      }
      return stack([
        add(t('إضافة مطعم', 'New restaurant'), 'restaurant'),
        for (final e in restaurants)
          panel([
            row(
              'restaurant',
              e,
              subtitle: e['active'] ? t('نشط', 'Active') : t('متوقف', 'Paused'),
            ),
            for (final owner in e.rows('managers'))
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text('@${owner['username']}'),
                subtitle: Text(t('مدير المطعم', 'Restaurant manager')),
                trailing: Switch(
                  value: owner['active'],
                  onChanged: (_) => status(owner),
                ),
              ),
            for (final invite in e.rows('pending')) pending(invite),
            OutlinedButton.icon(
              onPressed: () =>
                  edit('assign', {'rid': e['id'], 'role': 'owner'}),
              icon: const Icon(Icons.person_add_alt),
              label: Text(t('إضافة مستخدم للمطعم', 'Add restaurant manager')),
            ),
          ]),
      ]);
    }
    if (page == 'attendance' || (page == 'home' && data.role == 'owner')) {
      return DailyReport(data, attendance: page == 'attendance');
    }
    if (page == 'home') {
      final orders = data.list('orders');
      final day = data.data['branch_day'] as Data?;
      return stack([
        title('${c.label(r)} • ${c.label(b)}'),
        if (day != null)
          panel([
            title(t('ملخص الفرع اليوم', 'Branch today')),
            Text('${day["day"]} • ${t("بتوقيت القاهرة", "Cairo time")}'),
            Wrap(
              spacing: 20,
              runSpacing: 12,
              children: [
                for (final e in {
                  'orders': t('الطلبات', 'Orders'),
                  'customers': t('العملاء', 'Customers'),
                  'completed': t('تم التسليم', 'Delivered'),
                  'cancelled': t('ملغي', 'Cancelled'),
                }.entries)
                  Column(children: [title('${day[e.key]}'), Text(e.value)]),
              ],
            ),
          ]),
        title(t('طلبات الفرع الحالية', 'Live branch queue')),
        tiles([
          for (final status in ['pending', 'accepted', 'preparing', 'ready'])
            panel([
              Text(switch (status) {
                'pending' => t('جديد', 'New'),
                'accepted' => t('مقبول', 'Accepted'),
                'preparing' => t('قيد التحضير', 'Preparing'),
                _ => t('جاهز', 'Ready'),
              }),
              title('${orders.where((o) => o["status"] == status).length}'),
            ]),
        ], width: 180),
        FilledButton.icon(
          onPressed: () => select(id, branch, 'orders'),
          icon: const Icon(Icons.receipt_long),
          label: Text(t('فتح طلبات الفرع', 'View branch orders')),
        ),
        if (branchUser)
          OutlinedButton.icon(
            onPressed: () => select(id, branch, 'availability'),
            icon: const Icon(Icons.toggle_on_outlined),
            label: Text(t('تعديل التوافر', 'Edit availability')),
          ),
      ]);
    }
    if (r == null) return empty(c);
    final needsBranch = ['layout', 'availability', 'menu'].contains(page);
    final header = <Widget>[
      if (needsBranch && !branchUser && b != null)
        dropdown(
          branches,
          branch,
          t('الفرع', 'Branch'),
          (v) => select(id, v, page),
        ),
      if (branchUser) title(c.label(b)),
    ];
    if ((needsBranch || page == 'people') && b == null) {
      return stack([
        empty(c, t('أضف فرع أولًا', 'Create a branch first')),
        if (!branchUser) add(t('إضافة فرع', 'New branch'), 'branch'),
      ]);
    }
    if (page == 'people') {
      final people = data.list('people');
      return stack([
        ...header,
        FilledButton.icon(
          onPressed: () =>
              edit('assign', {'role': branchUser ? 'employee' : 'branch'}),
          icon: const Icon(Icons.person_add_alt),
          label: Text(t('إضافة موظف', 'Add employee')),
        ),
        for (final invite in data.list('pending')) pending(invite),
        if (people.isEmpty) empty(c),
        for (final e in people)
          panel([
            Text(
              '${e["name"]} • @${e["username"]}',
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            Text(
              '${roleLabel(c, e.str("role"))} • ${c.label(data.find("branches", e["bid"]))}',
            ),
            SelectableText(e.str('email')),
            Text(e['active'] ? t('نشط', 'Active') : t('متوقف', 'Paused')),
            if (e['id'] != data.me['id'] &&
                (!branchUser || e['role'] == 'employee'))
              Wrap(
                children: [
                  if (!branchUser)
                    TextButton(
                      onPressed: () => edit('assign', e),
                      child: Text(
                        t('تعديل الدور والفرع', 'Edit role and branch'),
                      ),
                    ),
                  TextButton(
                    onPressed: () => status(e),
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
          Text('${t("ضريبة القيمة المضافة", "VAT")}  ${r["vat"]}%'),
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

Future<PreparedPhoto?> pickMenuPhoto() async {
  final file = (await FilePicker.pickFiles(
    type: FileType.custom,
    allowedExtensions: ['jpg', 'jpeg', 'png', 'webp'],
  )).firstOrNull;
  if (file == null) return null;
  if ((await file.length() ?? 0) > PreparedPhoto.maxInput) {
    throw const FormatException('File too large');
  }
  return preparePhoto(await file.readAsBytes());
}

class Editor extends StatefulWidget {
  final String type;
  final Data? original;
  final List<Data> cats, branches;
  final Data scope;
  final BuildContext parent;
  final String role;
  final Future<PreparedPhoto?> Function() pickPhoto;
  const Editor(
    this.type,
    this.original,
    this.cats,
    this.branches,
    this.scope,
    this.parent,
    this.role, {
    this.pickPhoto = pickMenuPhoto,
    super.key,
  });
  @override
  State<Editor> createState() => _EditorState();
}

class _EditorState extends State<Editor> {
  final form = GlobalKey<FormState>();
  late final Data input;
  bool processing = false, saving = false;
  PreparedPhoto? pending;
  late MenuPhoto photo;
  String error = '';
  @override
  void initState() {
    super.initState();
    final initial = widget.original ?? <String, dynamic>{};
    photo = MenuPhoto.parse(initial.str('image'));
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
      input['rid'] = initial['rid'] ?? widget.scope['rid'];
      input['bid'] = widget.role == 'admin'
          ? null
          : initial['bid'] ?? widget.scope['bid'];
    }
  }

  Future<void> selectPhoto() async {
    final t = context.t;
    setState(() {
      processing = true;
      error = '';
    });
    try {
      final prepared = await widget.pickPhoto();
      if (prepared == null) return;
      if (mounted) {
        pending = prepared;
        photo = MenuPhoto('', photo.motion);
      }
    } catch (_) {
      if (mounted) {
        error = t(
          'اختار صورة ثابتة JPG أو PNG أو WebP حتى ١٦ ميجابايت و٥٢ ميجابكسل.',
          'Select a still JPG, PNG or WebP up to 16 MB and 52 megapixels.',
        );
      }
    } finally {
      if (mounted) setState(() => processing = false);
    }
  }

  Future<void> save() async {
    if (processing || saving || !form.currentState!.validate()) return;
    final t = context.t;
    if (widget.type == 'item' &&
        ((input['minimum'] as num) > input['maximum'] ||
            input['maximum'] > input.rows('extras').length)) {
      setState(() => error = t('راجع حدود الإضافات', 'Check extras limits'));
      return;
    }
    final parent = widget.parent;
    if (!parent.mounted) return;
    final bloc = parent.bloc;
    setState(() {
      saving = true;
      error = '';
    });
    try {
      if (widget.type == 'item') {
        final image = pending;
        if (image != null && photo.url.isEmpty) {
          final url = await parent.repo.upload(input.str('rid'), image);
          photo = MenuPhoto(url, photo.motion);
        }
        input['image'] = photo.available ? photo.value : null;
      }
      if (!mounted || bloc.isClosed) return;
      final saved = await bloc.run(widget.type, input);
      if (!mounted) return;
      if (saved) {
        Navigator.pop(context, true);
      } else {
        error = t(
          'تعذر الحفظ. راجع البيانات والصلاحيات.',
          'Could not save. Check details and permissions.',
        );
      }
    } catch (_) {
      error = t(
        'تعذر الحفظ. راجع الاتصال وحاول تاني.',
        'Check your connection and try again.',
      );
    } finally {
      if (mounted) setState(() => saving = false);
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

    return PopScope(
      canPop: !saving,
      child: AbsorbPointer(
        absorbing: saving,
        child: Form(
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
              field(
                'table',
                t('عدد الطاولات', 'Number of tables'),
                number: true,
              ),
              field(
                'chair',
                t('عدد الكراسي', 'Number of chairs'),
                number: true,
              ),
            ] else if (type == 'assign') ...[
              Text(
                t(
                  'الحساب المؤكّد بيتعيّن فورًا. للمستخدم الجديد احجز اسم دخول واطلب منه التسجيل وتأكيد نفس البريد.',
                  'Verified accounts are assigned immediately. New users must register and confirm this email to claim their invitation.',
                ),
              ),
              if (widget.original?['id'] == null) ...[
                field('email', t('البريد الإلكتروني', 'Email')),
                field(
                  'username',
                  t(
                    'اسم دخول للمستخدم الجديد (اختياري)',
                    'Reserve username (optional)',
                  ),
                  optional: true,
                ),
              ] else
                Text(input.str('email')),
              if (widget.role == 'owner') ...[
                selectField('role', t('الدور', 'Role'), {
                  'branch': t('مسؤول الفرع', 'Branch lead'),
                  'employee': t('موظف الفرع', 'Employee'),
                }),
                selectField('bid', t('الفرع', 'Branch'), {
                  for (final e in widget.branches) e.str('id'): c.label(e),
                }),
              ],
            ] else ...[
              field('ar', t('الاسم بالعربي', 'Arabic name')),
              field(
                'en',
                t('الاسم بالإنجليزي', 'English name'),
                optional: true,
              ),
              if (type == 'branch')
                field('code', t('كود الفرع', 'Branch code')),
              if (type == 'restaurant' && widget.role == 'owner')
                field(
                  'vat',
                  t('نسبة الضريبة %', 'VAT %'),
                  number: true,
                  decimal: true,
                ),
              if (type == 'branch' ||
                  (type == 'restaurant' && widget.role == 'owner'))
                for (final e in {
                  'description': t('الوصف', 'Description (AR)'),
                  'description_en': t('الوصف بالإنجليزي', 'Description (EN)'),
                  'address': t('العنوان', 'Address'),
                  'phone': t('الهاتف', 'Phone'),
                  'whatsapp': 'WhatsApp',
                  'hours': t('ساعات العمل', 'Opening hours'),
                  'maps': 'Google Maps',
                }.entries)
                  field(
                    e.key,
                    e.value,
                    optional: type != 'branch' || e.key != 'address',
                    target: input['info'],
                  ),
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
                if (pending != null || photo.available) ...[
                  DishPhoto(photo, preview: pending?.bytes),
                  if (pending case final image?)
                    Text(
                      'WebP  •  ${(image.originalSize / 1024).ceil()} KB → ${(image.bytes.length / 1024).ceil()} KB',
                      textDirection: TextDirection.ltr,
                    ),
                  MotionChoices(
                    photo.motion,
                    (mode) =>
                        setState(() => photo = MenuPhoto(photo.url, mode)),
                  ),
                ],
                if (processing) const LinearProgressIndicator(),
                Wrap(
                  spacing: 10,
                  runSpacing: 4,
                  children: [
                    OutlinedButton.icon(
                      onPressed: processing ? null : selectPhoto,
                      icon: const Icon(Icons.image_outlined),
                      label: Text(
                        pending != null || photo.available
                            ? t('تغيير الصورة', 'Change photo')
                            : t('اختيار صورة', 'Choose photo'),
                      ),
                    ),
                    if (pending != null || photo.available)
                      TextButton.icon(
                        onPressed: processing
                            ? null
                            : () => setState(() {
                                pending = null;
                                photo = const MenuPhoto('');
                              }),
                        icon: const Icon(Icons.delete_outline),
                        label: Text(t('إزالة الصورة', 'Remove photo')),
                      ),
                  ],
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
              Text(
                error,
                style: TextStyle(color: Theme.of(c).colorScheme.error),
              ),
            FilledButton(
              onPressed: processing || saving ? null : save,
              child: Text(
                saving ? t('جارٍ الحفظ…', 'Saving…') : t('حفظ', 'Save'),
              ),
            ),
          ]),
        ),
      ),
    );
  }
}
