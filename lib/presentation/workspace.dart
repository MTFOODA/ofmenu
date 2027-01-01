import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../domain/catalog.dart';
import '../application/controllers.dart';
import 'shared.dart';
import 'first_login.dart';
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
  bool restored = false;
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
        if (!restored && data != null && data.me['step'] == null) {
          restored = true;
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
        final customer = data.customer,
            admin = data.role == 'admin',
            branch = data.role == 'branch';
        final role = t(
          switch (data.role) {
            'admin' => 'إدارة المنصة',
            'owner' => 'إدارة المطعم',
            'branch' => 'إدارة الفرع',
            _ => 'العميل',
          },
          switch (data.role) {
            'admin' => 'Platform',
            'owner' => 'Restaurant',
            'branch' => 'Branch',
            _ => 'Customer',
          },
        );
        final entries = <(String, IconData, String)>[
          (
            'home',
            customer
                ? Icons.storefront_outlined
                : Icons.space_dashboard_outlined,
            customer ? t('المطاعم', 'Restaurants') : t('الرئيسية', 'Overview'),
          ),
          if (customer) ...[
            ('menu', Icons.restaurant_menu, t('المنيو', 'Menu')),
            ('cart', Icons.shopping_bag_outlined, t('السلة', 'Basket')),
          ],
          if (admin) ...[
            ('restaurants', Icons.storefront, t('المطاعم', 'Restaurants')),
            ('history', Icons.history, t('الأرشيف', 'Archive')),
            ('customers', Icons.group_outlined, t('العملاء', 'Customers')),
            (
              'admins',
              Icons.admin_panel_settings_outlined,
              t('المديرون', 'Admins'),
            ),
            ('audit', Icons.policy_outlined, t('سجل النشاط', 'Activity')),
          ],
          if (!customer) ...[
            if (!branch) ...[
              (
                'catalog',
                Icons.restaurant_menu,
                t('إدارة المنيو', 'Edit menu'),
              ),
              ('branches', Icons.location_on_outlined, t('الفروع', 'Branches')),
              (
                'info',
                Icons.info_outline,
                t('المطعم والضريبة', 'Details & VAT'),
              ),
            ],
            ('people', Icons.manage_accounts_outlined, t('الفريق', 'Staff')),
            (
              'layout',
              Icons.table_restaurant,
              t('الطاولات والكراسي', 'Tables & chairs'),
            ),
            (
              'availability',
              Icons.toggle_on_outlined,
              t('التوافر', 'Availability'),
            ),
            ('menu', Icons.menu_book_outlined, t('معاينة المنيو', 'Preview')),
          ],
          (
            'orders',
            Icons.receipt_long_outlined,
            customer ? t('طلباتي', 'My orders') : t('الطلبات', 'Orders'),
          ),
          ('account', Icons.person_outline, t('حسابي', 'Account')),
        ];
        final wide = MediaQuery.sizeOf(c).width >= 900;
        final count = c.watch<BasketCubit>().state.count;
        final current = entries.indexWhere((e) => e.$1 == page);
        Widget icon((String, IconData, String) e) => e.$1 == 'cart' && count > 0
            ? Badge.count(count: count, child: Icon(e.$2))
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
                                                'seats' => t(
                                                  'اختار مكانك',
                                                  'Choose a seat',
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
        onChanged: (v) => name = v,
        decoration: InputDecoration(labelText: t('الاسم', 'Name')),
      ),
      TextFormField(
        initialValue: phone,
        onChanged: (v) => phone = v,
        decoration: InputDecoration(labelText: t('الموبايل', 'Phone')),
      ),
      FilledButton(
        onPressed: () async {
          if (name.trim().isEmpty) return;
          final ok = await c.bloc.run('profile', {
            'name': name.trim(),
            'phone': phone,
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
