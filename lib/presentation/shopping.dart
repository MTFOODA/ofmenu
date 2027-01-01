import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../domain/catalog.dart';
import '../domain/menu_photo.dart';
import 'dish_photo.dart';
import '../application/controllers.dart';
import 'shared.dart';

class Shopping extends StatelessWidget {
  final Catalog data;
  final String page;
  final String? rid, bid, seat;
  final void Function(String?, String?, String?, String) select;
  final ValueChanged<String> go;
  const Shopping(
    this.data,
    this.page,
    this.rid,
    this.bid,
    this.seat,
    this.select,
    this.go, {
    super.key,
  });
  @override
  Widget build(BuildContext c) {
    final t = c.t, cart = c.watch<BasketCubit>().state;
    final restaurant = data.find('restaurants', rid),
        branch = data.find('branches', bid);
    final resource = data.find('seats', seat);
    final active = data.list('orders').where(openOrder).firstOrNull;
    Future<void> change(String? r, String? b, String p) async {
      if (cart.count > 0 &&
          !await confirm(
            c,
            t(
              'تغيير المكان هيفرّغ السلة. تكمل؟',
              'Changing seats clears your basket. Continue?',
            ),
          )) {
        return;
      }
      if (!c.mounted) return;
      if (resource?['mine'] == true && !await c.bloc.run('reserve', {})) return;
      if (c.mounted) select(r, b, null, p);
    }

    if (active != null) {
      return panel([
        const Icon(Icons.room_service_outlined, size: 48),
        title(t('عندك طلب قيد التنفيذ', 'Your order is in progress')),
        FilledButton(
          onPressed: () => go('orders'),
          child: Text(t('تابع طلبك', 'Track order')),
        ),
      ]);
    }
    if (page == 'home' ||
        restaurant == null ||
        page == 'branches' ||
        branch == null) {
      final home = page == 'home' || restaurant == null;
      final list = home
          ? data.list('restaurants')
          : data.list('branches').where((e) => e['rid'] == rid).toList();
      return stack([
        Container(
          padding: const EdgeInsets.all(24),
          decoration: BoxDecoration(
            color: espresso,
            borderRadius: BorderRadius.circular(24),
          ),
          child: Row(
            children: [
              Expanded(
                child: DefaultTextStyle(
                  style: const TextStyle(color: Colors.white),
                  child: stack([
                    Text(
                      home
                          ? t(
                              'أهلًا، ${data.me['name']}',
                              'Hello, ${data.me['name']}',
                            )
                          : c.label(restaurant),
                      style: const TextStyle(color: amber, fontSize: 17),
                    ),
                    title(
                      home
                          ? t(
                              'هتطلب منين النهارده؟',
                              'Where are we eating today?',
                            )
                          : t('اختار أقرب فرع', 'Choose a branch'),
                    ),
                  ]),
                ),
              ),
              Icon(
                home ? Icons.ramen_dining : Icons.location_on_outlined,
                size: 60,
                color: amber,
              ),
            ],
          ),
        ),
        if (!home)
          TextButton.icon(
            onPressed: () => go('home'),
            icon: const Icon(Icons.arrow_back),
            label: Text(t('كل المطاعم', 'All restaurants')),
          ),
        if (list.isEmpty)
          empty(
            c,
            home
                ? t('لسه مفيش مطاعم متاحة', 'No restaurants available yet')
                : t('لا توجد فروع متاحة', 'No open branches'),
          ),
        tiles([
          for (final e in list)
            Builder(
              builder: (_) {
                final info = e['info'] as Data;
                return panel([
                  Row(
                    children: [
                      CircleAvatar(
                        child: Icon(
                          home ? Icons.storefront : Icons.place_outlined,
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(child: title(c.label(e))),
                    ],
                  ),
                  for (final key in [
                    c.ar ? 'description' : 'description_en',
                    'address',
                    'hours',
                    'phone',
                    'whatsapp',
                    'maps',
                  ])
                    if (info.str(key).isNotEmpty) SelectableText(info.str(key)),
                  FilledButton.tonal(
                    onPressed: () => home
                        ? change(e['id'], null, 'branches')
                        : change(rid, e['id'], 'seats'),
                    child: Text(
                      home
                          ? t('عرض الفروع', 'See branches')
                          : t('اختيار المكان', 'Choose seat'),
                    ),
                  ),
                ]);
              },
            ),
        ]),
      ]);
    }
    final seats = data.list('seats');
    if (resource == null || resource['mine'] != true || page == 'seats') {
      return stack([
        ListTile(
          title: title(c.label(branch)),
          subtitle: Text(
            t('المكان بيتحجز لمدة ١٥ دقيقة', 'Seats are held for 15 minutes'),
          ),
          trailing: IconButton(
            onPressed: () => change(rid, null, 'branches'),
            icon: const Icon(Icons.edit_location_alt_outlined),
          ),
        ),
        if (seats.isEmpty)
          empty(c, t('لا توجد أماكن متاحة', 'No seats available')),
        tiles([
          for (final e in seats)
            Card(
              child: InkWell(
                onTap: e['busy'] && !e['mine']
                    ? null
                    : () async {
                        if (await c.bloc.run('reserve', {'id': e['id']}) &&
                            c.mounted) {
                          select(rid, bid, e['id'], 'menu');
                        }
                      },
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: stack([
                    Icon(
                      e['kind'] == 'table'
                          ? Icons.table_restaurant
                          : Icons.chair_alt_outlined,
                      size: 36,
                      color: e['busy'] && !e['mine']
                          ? Colors.grey
                          : const Color(0xff468157),
                    ),
                    Text(
                      seatName(c, "${e['kind']} ${e['number']}"),
                      textAlign: TextAlign.center,
                    ),
                    Text(
                      e['mine']
                          ? t('محجوز لك', 'Yours')
                          : e['busy']
                          ? t('مشغول', 'Busy')
                          : t('متاح', 'Free'),
                      textAlign: TextAlign.center,
                    ),
                  ]),
                ),
              ),
            ),
        ], width: 106),
      ]);
    }
    final vat = restaurant['vat'] as num;
    return stack([
      Card(
        child: ListTile(
          title: Text('${c.label(restaurant)} • ${c.label(branch)}'),
          subtitle: Text(
            '${seatName(c, "${resource['kind']} ${resource['number']}")} • ${dateText(resource['expires'])}',
          ),
          trailing: IconButton(
            tooltip: t('تغيير المكان', 'Change seat'),
            onPressed: () => change(rid, bid, 'seats'),
            icon: const Icon(Icons.swap_horiz),
          ),
        ),
      ),
      if (page == 'cart') ...[
        if (cart.count == 0) empty(c, t('السلة فاضية', 'Your basket is empty')),
        for (final (i, l) in cart.lines.indexed)
          panel([
            title(c.label(l.item)),
            Text(details(c, l.quote)),
            Row(
              children: [
                IconButton(
                  onPressed: () => c.cart.change(i, l.quantity - 1),
                  icon: Icon(
                    l.quantity == 1 ? Icons.delete_outline : Icons.remove,
                  ),
                ),
                Text('${l.quantity}'),
                IconButton(
                  onPressed: l.quantity == 99
                      ? null
                      : () => c.cart.change(i, l.quantity + 1),
                  icon: const Icon(Icons.add),
                ),
                const Spacer(),
                Flexible(child: Text(c.cash(l.price * l.quantity / 100))),
              ],
            ),
          ]),
        if (cart.count > 0)
          panel([
            Text(
              '${t("قبل الضريبة", "Subtotal")}   ${c.cash(cart.subtotal / 100)}',
            ),
            Text(
              '${t("الضريبة", "VAT")} $vat%   ${c.cash((cart.total(vat) - cart.subtotal) / 100)}',
            ),
            title(
              '${t("الإجمالي", "Total")}  ${c.cash(cart.total(vat) / 100)}',
            ),
            FilledButton.icon(
              onPressed: () async {
                if (!await confirm(
                      c,
                      t('تأكيد إرسال الطلب للمطبخ؟', 'Send order to kitchen?'),
                    ) ||
                    !c.mounted) {
                  return;
                }
                if (await c.bloc.run('checkout', cart.checkout(seat!, vat)) &&
                    c.mounted) {
                  c.cart.clear();
                  go('orders');
                  c.toast(t('تم إرسال طلبك', 'Order placed'));
                }
              },
              icon: const Icon(Icons.check),
              label: Text(t('تأكيد الطلب', 'Place order')),
            ),
          ]),
        TextButton(
          onPressed: () => go('menu'),
          child: Text(t('العودة للمنيو', 'Back to menu')),
        ),
      ] else ...[
        if (cart.count > 0)
          FilledButton.icon(
            onPressed: () => go('cart'),
            icon: const Icon(Icons.shopping_bag_outlined),
            label: Text(
              '${t("السلة", "Basket")} (${cart.count})  •  ${c.cash(cart.total(vat) / 100)}',
            ),
          ),
        Menu(data, rid!, bid!, true),
      ],
    ]);
  }
}

String details(BuildContext c, Data line) => [
  if (line['size'] != null) c.label(line['size']),
  ...line.rows('extras').map(c.label),
  if (line.str('note').isNotEmpty) line.str('note'),
].join('  •  ');

class Menu extends StatefulWidget {
  final Catalog data;
  final String rid, bid;
  final bool ordering;
  const Menu(this.data, this.rid, this.bid, this.ordering, {super.key});
  @override
  State<Menu> createState() => _MenuState();
}

class _MenuState extends State<Menu> {
  String? category;
  String query = '';
  Future<void> choose(BuildContext c, Data item) async {
    final t = c.t;
    final sizes = item.rows('sizes'), extras = item.rows('extras');
    final choices = <int>{};
    int? size = sizes.isEmpty ? null : 0;
    String note = '';
    final line = await sheet<Line>(
      c,
      (d) => StatefulBuilder(
        builder: (d, update) {
          final valid = choices.length >= item['minimum'];
          final selection = valid
              ? Line(item, size: size, extras: choices.toList(), note: note)
              : null;
          return stack([
            title(c.label(item)),
            if (item.str('image').startsWith('https://'))
              DishPhoto(MenuPhoto.parse(item.str('image'))),
            if (sizes.isNotEmpty) ...[
              Text(t('الحجم', 'Size')),
              Wrap(
                spacing: 8,
                children: [
                  for (final (i, s) in sizes.indexed)
                    ChoiceChip(
                      label: Text('${c.label(s)} • ${c.cash(s["price"])}'),
                      selected: size == i,
                      onSelected: (_) => update(() => size = i),
                    ),
                ],
              ),
            ],
            if (extras.isNotEmpty) ...[
              Text(
                '${t("الإضافات", "Extras")}  (${item["minimum"]} – ${item["maximum"]})',
              ),
              for (final (i, e) in extras.indexed)
                CheckboxListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(c.label(e)),
                  subtitle: Text('+ ${c.cash(e['price'])}'),
                  value: choices.contains(i),
                  onChanged:
                      !choices.contains(i) && choices.length >= item['maximum']
                      ? null
                      : (v) => update(() {
                          v == true ? choices.add(i) : choices.remove(i);
                        }),
                ),
            ],
            if (item['notes'])
              TextField(
                maxLength: 300,
                onChanged: (v) => update(() => note = v),
                decoration: InputDecoration(
                  labelText: t('ملاحظات للمطبخ', 'Kitchen notes'),
                ),
              ),
            FilledButton(
              onPressed: valid ? () => Navigator.pop(d, selection) : null,
              child: Text(
                valid
                    ? '${t("أضف للسلة", "Add to basket")} • ${c.cash(selection!.price / 100)}'
                    : t('اختار الإضافات المطلوبة', 'Select required extras'),
              ),
            ),
          ]);
        },
      ),
    );
    if (c.mounted && line != null) {
      c.cart.add(line);
      c.toast(t('اتضاف للسلة', 'Added to basket'));
    }
  }

  @override
  Widget build(BuildContext c) {
    final t = c.t;
    final all = widget.data.menu(widget.rid, widget.bid);
    final filtered = all
        .where(
          (e) =>
              (category == null || category == e['cid']) &&
              '${e["ar"]} ${e["en"]}'.toLowerCase().contains(query),
        )
        .toList();
    return stack([
      TextField(
        decoration: InputDecoration(
          prefixIcon: const Icon(Icons.search),
          hintText: t('دوّر على صنف', 'Search the menu'),
        ),
        onChanged: (v) => setState(() => query = v.trim().toLowerCase()),
      ),
      Wrap(
        spacing: 8,
        children: [
          ChoiceChip(
            label: Text(t('الكل', 'All')),
            selected: category == null,
            onSelected: (_) => setState(() => category = null),
          ),
          for (final e
              in widget.data
                  .list('categories')
                  .where((e) => all.any((i) => i['cid'] == e['id'])))
            ChoiceChip(
              label: Text(c.label(e)),
              selected: category == e['id'],
              onSelected: (_) => setState(() => category = e['id']),
            ),
        ],
      ),
      if (filtered.isEmpty) empty(c),
      tiles([
        for (final e in filtered)
          Card(
            child: stack([
              if (e.str('image').startsWith('https://'))
                DishPhoto(
                  MenuPhoto.parse(e.str('image')),
                  key: ValueKey(e['id']),
                )
              else
                Container(
                  height: 120,
                  color: amber.withValues(alpha: .17),
                  child: const Icon(
                    Icons.dinner_dining,
                    size: 62,
                    color: Color(0xffaa4b16),
                  ),
                ),
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                child: stack([
                  title(c.label(e)),
                  Text(e.str(c.ar ? 'description' : 'description_en')),
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          c.cash(
                            e.rows('sizes').isEmpty
                                ? e['price']
                                : e.rows('sizes').first['price'],
                          ),
                          style: const TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                      ),
                      if (widget.ordering)
                        FilledButton(
                          onPressed: () => choose(c, e),
                          child: const Icon(Icons.add),
                        ),
                    ],
                  ),
                ]),
              ),
            ]),
          ),
      ], width: 270),
    ]);
  }
}
