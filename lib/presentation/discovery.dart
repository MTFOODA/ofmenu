import 'package:flutter/material.dart';

import '../domain/catalog.dart';
import 'shared.dart';

class Welcome extends StatelessWidget {
  final String name;
  final bool busy;
  const Welcome(this.name, this.busy, {super.key});

  @override
  Widget build(BuildContext c) {
    final t = c.t;
    return Scaffold(
      appBar: AppBar(
        actions: [
          const SettingsButtons(logged: true),
          IconButton(
            onPressed: c.repo.signOut,
            icon: const Icon(Icons.logout),
            tooltip: t('خروج', 'Sign out'),
          ),
        ],
      ),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(22),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 530),
              child: stack([
                const Center(child: Brand(large: true)),
                title(t('أهلًا يا $name', 'Welcome, $name')),
                Text(
                  t(
                    'OFMenu بيجمع منيوهات كل المطاعم المشاركة في مكان واحد. اختار طلبك من مكانك وتابعه لحد ما يوصلك على التربيزة.',
                    'Explore all our partner restaurants in one menu. Order at your table and track your food until it arrives.',
                  ),
                  style: Theme.of(c).textTheme.titleMedium,
                ),
                panel([
                  for (final (icon, label) in [
                    (
                      Icons.search,
                      t(
                        'ابحث عن المطعم واختار الفرع اللي إنت فيه',
                        'Find the restaurant and choose your current branch',
                      ),
                    ),
                    (
                      Icons.restaurant_menu,
                      t(
                        'حدد رقم التربيزة عشان تفتح المنيو وتختار أكلك',
                        'Select your table to open the menu and choose your food',
                      ),
                    ),
                    (
                      Icons.schedule,
                      t(
                        'تابع وقت التجهيز واسأل الفرع لو الطلب اتأخر',
                        'Track the ready time and ask the branch about delays',
                      ),
                    ),
                  ])
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: CircleAvatar(
                        backgroundColor: amber,
                        foregroundColor: espresso,
                        child: Icon(icon),
                      ),
                      title: Text(label),
                    ),
                ]),
                FilledButton.icon(
                  onPressed: busy ? null : () => c.bloc.run('welcome', {}),
                  icon: const Icon(Icons.search),
                  label: Text(t('ابحث عن مطعم', 'Find a restaurant')),
                ),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}

class Discovery extends StatefulWidget {
  final Catalog data;
  final Data? restaurant;
  final void Function(String? rid, String? bid, String page) choose;
  final VoidCallback back;
  const Discovery(
    this.data,
    this.restaurant,
    this.choose,
    this.back, {
    super.key,
  });
  @override
  State<Discovery> createState() => _DiscoveryState();
}

class _DiscoveryState extends State<Discovery> {
  final search = TextEditingController();
  @override
  void dispose() {
    search.dispose();
    super.dispose();
  }

  String normalize(String value) => value
      .trim()
      .toLowerCase()
      .replaceAll(RegExp('[أإآ]'), 'ا')
      .replaceAll(RegExp('[ً-ٟـ]'), '')
      .replaceAll(RegExp(r'\s+'), ' ');
  @override
  Widget build(BuildContext c) {
    final t = c.t, restaurant = widget.restaurant;
    final home = restaurant == null;
    final branches = widget.data.list('branches');
    final query = normalize(search.text);
    final list = home
        ? widget.data
              .list('restaurants')
              .where(
                (e) =>
                    normalize('${e.str('ar')} ${e.str('en')}').contains(query),
              )
              .toList()
        : branches.where((b) => b['rid'] == restaurant['id']).toList();
    return stack([
      Container(
        padding: const EdgeInsets.all(22),
        decoration: BoxDecoration(
          color: espresso,
          borderRadius: BorderRadius.circular(24),
        ),
        child: DefaultTextStyle(
          style: const TextStyle(color: Colors.white),
          child: stack([
            Text(
              home
                  ? t(
                      'أهلًا، ${widget.data.me['name']}',
                      'Hello, ${widget.data.me['name']}',
                    )
                  : c.label(restaurant),
              style: const TextStyle(color: amber, fontSize: 18),
            ),
            title(
              home
                  ? t('هتطلب منين النهارده؟', 'Where are we eating today?')
                  : t('اختار الفرع اللي إنت فيه', 'Select your current branch'),
            ),
          ]),
        ),
      ),
      if (home)
        TextField(
          controller: search,
          onChanged: (_) => setState(() {}),
          onSubmitted: (_) {
            if (list.length == 1) openRestaurant(list.first);
          },
          textInputAction: TextInputAction.search,
          decoration: InputDecoration(
            hintText: t('ابحث باسم المطعم', 'Search restaurants'),
            prefixIcon: const Icon(Icons.search),
            suffixIcon: query.isEmpty
                ? null
                : IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => setState(search.clear),
                  ),
          ),
        )
      else
        TextButton.icon(
          onPressed: widget.back,
          icon: const Icon(Icons.arrow_back),
          label: Text(t('كل المطاعم', 'All restaurants')),
        ),
      if (list.isEmpty)
        empty(
          c,
          home
              ? (query.isEmpty
                    ? t('لسه مفيش مطاعم متاحة', 'No restaurants available yet')
                    : t('مفيش مطعم بالاسم ده', 'No matching restaurants'))
              : t('لا توجد فروع متاحة', 'No open branches'),
        ),
      tiles([
        for (final e in list)
          Builder(
            builder: (_) {
              final info = e['info'] as Data? ?? const {};
              final count = home
                  ? branches.where((b) => b['rid'] == e['id']).length
                  : 1;
              final enabled = count > 0;
              void select() => home
                  ? openRestaurant(e)
                  : widget.choose(e['rid'], e['id'], 'seats');
              return Card(
                child: InkWell(
                  onTap: enabled ? select : null,
                  child: Padding(
                    padding: const EdgeInsets.all(18),
                    child: stack([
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
                      if (!home)
                        Text(
                          info.str('address').isEmpty
                              ? t('العنوان غير مسجل', 'Address unavailable')
                              : info.str('address'),
                          style: Theme.of(c).textTheme.titleMedium,
                        ),
                      for (final key in [
                        c.ar ? 'description' : 'description_en',
                        if (home) 'address',
                        'hours',
                        'phone',
                        'whatsapp',
                        'maps',
                      ])
                        if (info.str(key).isNotEmpty)
                          SelectableText(info.str(key)),
                      FilledButton.tonal(
                        onPressed: enabled ? select : null,
                        child: Text(
                          !enabled
                              ? t('لا توجد فروع متاحة', 'No open branches')
                              : count == 1
                              ? t('اختيار التربيزة', 'Choose table')
                              : t(
                                  'عرض الفروع ($count)',
                                  'See branches ($count)',
                                ),
                        ),
                      ),
                    ]),
                  ),
                ),
              );
            },
          ),
      ]),
    ]);
  }

  void openRestaurant(Data restaurant) {
    final branches = widget.data
        .list('branches')
        .where((b) => b['rid'] == restaurant['id'])
        .toList();
    if (branches.isEmpty) return;
    widget.choose(
      restaurant['id'],
      branches.length == 1 ? branches.single['id'] : null,
      branches.length == 1 ? 'seats' : 'branches',
    );
  }
}
