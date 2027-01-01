import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../domain/catalog.dart';
import '../domain/access.dart';
import '../application/controllers.dart';
import 'shared.dart';
import 'field_input.dart';
import 'first_login.dart';
import 'discovery.dart';
import 'order_tracking.dart';
import 'shopping.dart';
import 'management.dart';
import 'orders.dart';

class Workspace extends StatefulWidget {
  const Workspace({super.key});
  @override
  State<Workspace> createState() => _WorkspaceState();
}

class _WorkspaceState extends State<Workspace> {
  String page = 'home';
  String? rid, bid, seat;
  String? identity;
  Map<String, Data>? previousOrders;
  void go(String next) => setState(() => page = next);
  void scope(
    String? restaurant,
    String? branch,
    String? resource,
    String next,
  ) {
    if (seat != resource) context.cart.clear();
    rid = restaurant;
    bid = branch;
    seat = resource;
    context.bloc.add(SelectScope(rid, bid));
    go(next);
  }

  @override
  Widget build(BuildContext c) {
    final t = c.t;
    return BlocConsumer<WorkspaceBloc, ScreenState>(
      listener: (c, s) {
        final data = s.catalog;
        if (data != null &&
            data.me['step'] == null &&
            identity != '${data.role}/${data.me['rid']}/${data.me['bid']}') {
          if (identity != null) {
            c.cart.clear();
          }
          identity = '${data.role}/${data.me['rid']}/${data.me['bid']}';
          previousOrders = null;
          page = 'home';
          seat = null;
          final u = data.me;
          if (u['lang'] != null) {
            c.read<SettingsCubit>().change(
              ar: u['lang'] == 'ar',
              dark: u['dark'],
            );
          }
          rid = u['rid'];
          bid = u['bid'];
          if (data.customer && data.list('orders').any(openOrder)) {
            page = 'orders';
          }
        }
        if (data != null &&
            !s.busy &&
            s.failure == null &&
            data.me['step'] == null) {
          final previous = previousOrders;
          final all = data.list('orders');
          previousOrders = {for (final o in all) o.str('id'): o};
          if (previous != null) {
            for (final o in all) {
              final old = previous[o.str('id')];
              final number = '#${o['number']}';
              String? message;
              if (data.customer && old != null) {
                if (o['answer'] != null && old['answer'] == null) {
                  message = t(
                    'الفرع رد على طلبك $number',
                    'New reply on order $number',
                  );
                } else if (old['status'] != o['status']) {
                  message = switch (o['status']) {
                    'accepted' => t(
                      'تم قبول $number • الجاهزية ${dateText(o["eta"])}',
                      'Order $number accepted • ready ${dateText(o["eta"])}',
                    ),
                    'preparing' => t(
                      'طلبك $number بيتجهز',
                      'Preparing $number',
                    ),
                    'ready' => t(
                      'طلبك $number جاهز للتقديم',
                      'Order $number is ready',
                    ),
                    'completed' => t(
                      'تم تسليم طلبك $number',
                      'Order $number delivered',
                    ),
                    'cancelled' => t(
                      'تم إلغاء الطلب $number',
                      'Order $number cancelled',
                    ),
                    _ => null,
                  };
                }
              } else if (['branch', 'employee'].contains(data.role)) {
                if (needsAnswer(o) && old?['asked_at'] == null) {
                  message = t(
                    'استفسار عن التأخير • $number • ${seatName(c, o.str("label"))}',
                    'Delay inquiry • $number • ${seatName(c, o.str("label"))}',
                  );
                } else if (old == null && o['status'] == 'pending') {
                  message = t(
                    'طلب جديد $number • ${seatName(c, o.str("label"))}',
                    'New order $number • ${seatName(c, o.str("label"))}',
                  );
                }
              }
              if (message != null) {
                ScaffoldMessenger.of(c)
                  ..hideCurrentSnackBar()
                  ..showSnackBar(
                    SnackBar(
                      content: Text(message),
                      action: SnackBarAction(
                        label: t('عرض', 'View'),
                        onPressed: () {
                          if (mounted) go('orders');
                        },
                      ),
                    ),
                  );
                break;
              }
            }
          }
        }
        if (s.failure != null && s.failure != 'load') {
          c.toast(
            s.failure == 'checkout'
                ? t(
                    'تعذّر تأكيد الطلب. راجع الحجز والأسعار والاختيارات.',
                    'Review your reservation, prices and options.',
                  )
                : t(
                    'لم تُحفظ التغييرات. راجع البيانات والصلاحيات.',
                    'Could not save. Check details and permissions.',
                  ),
          );
        }
      },
      builder: (c, state) {
        final data = state.catalog;
        final bloc = c.bloc;
        if (data == null) {
          return Scaffold(
            body: Center(
              child: state.busy
                  ? const CircularProgressIndicator()
                  : stack([
                      Text(t('تعذّر تحميل الحساب', 'Cannot load account')),
                      FilledButton(
                        onPressed: () => bloc.add(Refresh()),
                        child: Text(t('إعادة المحاولة', 'Retry')),
                      ),
                      TextButton(
                        onPressed: c.repo.signOut,
                        child: Text(t('خروج', 'Sign out')),
                      ),
                    ]),
            ),
          );
        }
        if (data.me['step'] != null) {
          return FirstLogin(data.me.str('step'), data.me.str('username'));
        }
        final customer = data.customer;
        if (customer &&
            data.me.containsKey('welcomed_at') &&
            data.me['welcomed_at'] == null &&
            !data.list('orders').any(openOrder)) {
          return Welcome(data.me.str('name'), state.busy);
        }
        final questions = ['branch', 'employee'].contains(data.role)
            ? data.list('orders').where(needsAnswer).length
            : 0;
        final role = roleLabel(c, data.role);
        final table = customer ? data.find('seats', seat) : null;
        final canOrder =
            table?['mine'] == true &&
            table?['kind'] == 'table' &&
            table?['bid'] == bid &&
            !data.list('orders').any(openOrder);
        final entries =
            <(String, IconData, String)>[
                  (
                    'home',
                    customer
                        ? Icons.storefront_outlined
                        : Icons.space_dashboard_outlined,
                    customer
                        ? t('المطاعم', 'Restaurants')
                        : data.role == 'owner'
                        ? t('لوحة مدير المطعم', 'Manager dashboard')
                        : t('الرئيسية', 'Overview'),
                  ),
                  (
                    'restaurants',
                    Icons.storefront,
                    t('المطاعم', 'Restaurants'),
                  ),
                  (
                    'catalog',
                    Icons.restaurant_menu,
                    t('إدارة المنيو', 'Edit menu'),
                  ),
                  (
                    'branches',
                    Icons.location_on_outlined,
                    t('الفروع', 'Branches'),
                  ),
                  (
                    'info',
                    Icons.info_outline,
                    t('المطعم والضريبة', 'Details & VAT'),
                  ),
                  (
                    'people',
                    Icons.manage_accounts_outlined,
                    t('الفريق', 'Staff'),
                  ),
                  (
                    'attendance',
                    Icons.punch_clock_outlined,
                    t('الحضور والانصراف', 'Attendance'),
                  ),
                  (
                    'layout',
                    Icons.table_restaurant,
                    t('الطاولات والكراسي', 'Tables & chairs'),
                  ),
                  (
                    'availability',
                    Icons.toggle_on_outlined,
                    t('إدارة المنيو والتوافر', 'Menu availability'),
                  ),
                  (
                    'menu',
                    Icons.menu_book_outlined,
                    customer
                        ? t('المنيو', 'Menu')
                        : t('معاينة المنيو', 'Preview'),
                  ),
                  ('cart', Icons.shopping_bag_outlined, t('السلة', 'Basket')),
                  (
                    'orders',
                    Icons.receipt_long_outlined,
                    customer
                        ? t('طلباتي', 'My orders')
                        : t('طلبات الفرع', 'Branch orders'),
                  ),
                  ('account', Icons.person_outline, t('حسابي', 'Account')),
                ]
                .where(
                  (entry) =>
                      canOpen(data.role, entry.$1) &&
                      (!customer ||
                          canOrder ||
                          !{'menu', 'cart'}.contains(entry.$1)),
                )
                .toList();
        final wide = MediaQuery.sizeOf(c).width >= 900;
        final count = c.watch<BasketCubit>().state.count;
        final current = entries.indexWhere((e) => e.$1 == page);
        Widget icon((String, IconData, String) e) => e.$1 == 'cart' && count > 0
            ? Badge.count(count: count, child: Icon(e.$2))
            : e.$1 == 'orders' && questions > 0
            ? Badge.count(count: questions, child: Icon(e.$2))
            : Icon(e.$2);
        final sidebar = Material(
          color: Theme.of(c).colorScheme.surface,
          child: SafeArea(
            child: Column(
              children: [
                const Padding(padding: EdgeInsets.all(20), child: Brand()),
                ListTile(
                  leading: CircleAvatar(
                    child: Text(
                      data.me.str('name').characters.firstOrNull ?? '•',
                    ),
                  ),
                  title: Text(
                    data.me.str('name'),
                    overflow: TextOverflow.ellipsis,
                  ),
                  subtitle: Text(role),
                ),
                const Divider(),
                Expanded(
                  child: ListView(
                    padding: const EdgeInsets.symmetric(horizontal: 10),
                    children: [
                      for (final e in entries)
                        ListTile(
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                          ),
                          selectedTileColor: Theme.of(c)
                              .colorScheme
                              .primaryContainer,
                          selected: page == e.$1,
                          leading: icon(e),
                          title: Text(e.$3),
                          onTap: () {
                            if (!wide) Navigator.pop(c);
                            go(e.$1);
                          },
                        ),
                    ],
                  ),
                ),
                ListTile(
                  leading: const Icon(Icons.logout),
                  title: Text(t('تسجيل الخروج', 'Sign out')),
                  onTap: c.repo.signOut,
                ),
              ],
            ),
          ),
        );
        final selectedRestaurant = rid ?? data.me['rid'] as String?;
        final selectedBranch = bid ?? data.me['bid'] as String?;
        Widget content() {
          if (!customer && !canOpen(data.role, page)) return empty(c);
          if (page == 'orders') return Orders(data);
          if (page == 'account') return Account(data.me);
          if (customer) {
            return Shopping(
              data,
              page,
              selectedRestaurant,
              selectedBranch,
              seat,
              scope,
              go,
            );
          }
          return Management(
            data,
            page,
            selectedRestaurant,
            selectedBranch,
            (r, b, p) => scope(r, b, null, p),
          );
        }

        return Scaffold(
          drawer: wide ? null : Drawer(child: sidebar),
          appBar: wide
              ? null
              : AppBar(
                  title: const FittedBox(fit: BoxFit.scaleDown, child: Brand()),
                  actions: const [SettingsButtons(logged: true)],
                ),
          bottomNavigationBar: customer && !wide
              ? NavigationBar(
                  height: 68,
                  selectedIndex: current < 0 ? 0 : current,
                  onDestinationSelected: (i) => go(entries[i].$1),
                  destinations: [
                    for (final e in entries)
                      NavigationDestination(icon: icon(e), label: e.$3),
                  ],
                )
              : null,
          body: SafeArea(
            child: Row(
              children: [
                if (wide) SizedBox(width: 248, child: sidebar),
                Expanded(
                  child: Column(
                    children: [
                      if (state.busy)
                        const LinearProgressIndicator(minHeight: 2),
                      if (questions > 0 && page != 'orders')
                        Material(
                          color: Theme.of(c).colorScheme.primaryContainer,
                          child: ListTile(
                            leading: const Icon(
                              Icons.notifications_active_outlined,
                            ),
                            title: Text(
                              t(
                                'استفسارات تأخير بانتظار الرد ($questions)',
                                'Delay inquiries awaiting reply ($questions)',
                              ),
                            ),
                            trailing: const Icon(Icons.chevron_right),
                            onTap: () => go('orders'),
                          ),
                        ),
                      Expanded(
                        child: SingleChildScrollView(
                          key: PageStorageKey('$page-$rid-$bid'),
                          padding: EdgeInsets.all(wide ? 30 : 16),
                          child: Center(
                            child: ConstrainedBox(
                              constraints: const BoxConstraints(maxWidth: 1220),
                              child: stack([
                                Row(
                                  children: [
                                    Expanded(
                                      child: title(
                                        current < 0
                                            ? switch (page) {
                                                'branches' => t(
                                                  'اختار الفرع',
                                                  'Select branch',
                                                ),
                                                'menu' ||
                                                'cart' ||
                                                'seats' => t(
                                                  'اختار التربيزة',
                                                  'Choose a table',
                                                ),
                                                _ => role,
                                              }
                                            : entries[current].$3,
                                      ),
                                    ),
                                    IconButton(
                                      tooltip: t('تحديث', 'Refresh'),
                                      onPressed: () => bloc.add(Refresh()),
                                      icon: const Icon(Icons.refresh),
                                    ),
                                    if (wide)
                                      const SettingsButtons(logged: true),
                                  ],
                                ),
                                KeyedSubtree(
                                  key: ValueKey('$page-$rid-$bid'),
                                  child: content(),
                                ),
                              ]),
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }
}

class Account extends StatefulWidget {
  final Data me;
  const Account(this.me, {super.key});
  @override
  State<Account> createState() => _AccountState();
}

class _AccountState extends State<Account> {
  late String name = widget.me.str('name'), phone = widget.me.str('phone');
  String password = '';
  @override
  Widget build(BuildContext c) {
    final t = c.t;
    return panel([
      Text('@${widget.me.str("username")}'),
      Text(c.repo.email),
      if (c.repo.googleEnabled)
        OutlinedButton.icon(
          onPressed: c.repo.linked
              ? null
              : () async {
                  try {
                    await c.repo.linkGoogle();
                  } catch (_) {
                    if (c.mounted) {
                      c.toast(
                        t('تعذر الربط بحساب Google', 'Could not link Google'),
                      );
                    }
                  }
                },
          icon: const Icon(Icons.link),
          label: Text(
            c.repo.linked
                ? t('تم ربط Google', 'Google linked')
                : t('ربط حساب Google', 'Link Google account'),
          ),
        ),
      TextFormField(
        initialValue: name,
        inputFormatters: const [FieldInput(FieldRule.person)],
        onChanged: (v) => name = v,
        decoration: InputDecoration(labelText: t('الاسم', 'Name')),
      ),
      TextFormField(
        initialValue: phone,
        keyboardType: TextInputType.phone,
        inputFormatters: const [FieldInput(FieldRule.phone)],
        onChanged: (v) => phone = v,
        decoration: InputDecoration(labelText: t('الموبايل', 'Phone')),
      ),
      FilledButton(
        onPressed: () async {
          if (!FieldRule.person.valid(name.trim())) {
            c.toast(
              t(
                'أدخل الاسم بحروف عربية أو إنجليزية فقط',
                'Enter your name in Arabic or English letters',
              ),
            );
            return;
          }
          if (phone.trim().isNotEmpty && !FieldRule.phone.valid(phone.trim())) {
            c.toast(
              t('رقم الموبايل من ٧ إلى ١٥ رقم', 'Use 7 to 15 phone digits'),
            );
            return;
          }
          final ok = await c.bloc.run('profile', {
            'name': name.trim(),
            'phone': phone.trim(),
          });
          if (ok && c.mounted) c.toast(t('تم الحفظ', 'Saved'));
        },
        child: Text(t('حفظ', 'Save')),
      ),
      const Divider(),
      TextField(
        obscureText: true,
        onChanged: (v) => password = v,
        decoration: InputDecoration(
          labelText: t('كلمة المرور الجديدة', 'New password'),
        ),
      ),
      OutlinedButton(
        onPressed: () async {
          if (password.length < 8) {
            c.toast(t('٨ أحرف على الأقل', 'At least 8 characters'));
            return;
          }
          try {
            await c.repo.password(password);
            if (c.mounted) c.toast(t('تم التغيير', 'Password updated'));
          } catch (_) {
            if (c.mounted) {
              c.toast(
                t('سجّل الدخول مجددًا وحاول تاني', 'Sign in again and retry'),
              );
            }
          }
        },
        child: Text(t('تغيير كلمة المرور', 'Change password')),
      ),
      TextButton.icon(
        onPressed: c.repo.signOut,
        icon: const Icon(Icons.logout),
        label: Text(t('تسجيل الخروج', 'Sign out')),
      ),
    ]);
  }
}
