import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:ofmenu/main.dart';
import 'package:ofmenu/domain/catalog.dart';
import 'package:ofmenu/domain/repository.dart';
import 'package:ofmenu/application/controllers.dart';

class Demo implements Repository {
  final String? role;
  Demo(this.role);
  @override
  String? get userId => role;
  @override
  String get email => 'qa@example.invalid';
  @override
  bool get googleEnabled => false;
  @override
  Stream<String?> get sessions => const Stream.empty();
  @override
  Future<Data> command(String action, Data input) async => {};
  @override
  Future<Catalog> load(
    String? restaurant,
    String? branch, {
    String? day,
  }) async => Catalog({
    'me': {
      'role': role,
      'name': 'Test',
      'id': 'u',
      'username': 'qa',
      'rid': role == 'owner' || ['branch', 'employee'].contains(role)
          ? 'r'
          : null,
      'bid': ['branch', 'employee'].contains(role) ? 'b' : null,
    },
    'day': '2027-01-01',
    'today': '2027-01-01',
    'branch_day': {
      'day': '2027-01-01',
      'orders': 8,
      'customers': 6,
      'completed': 4,
      'cancelled': 1,
    },
    'summary': [
      {
        'bid': 'b',
        'ar': 'الفرع',
        'en': 'Cairo',
        'orders': 5,
        'waiting': 1,
        'in_progress': 1,
        'waiting_numbers': [4],
        'progress_numbers': [5],
        'completed': 2,
        'completed_numbers': [1, 2],
        'cancelled_numbers': [3],
        'cancelled': 1,
        'sales': 110,
        'cost': 50,
        'profit': 60,
      },
    ],
    'attendance': [
      {
        'id': 'worker',
        'name': 'Team member',
        'seconds': 5400,
        'sessions': [
          {'bid': 'b', 'state': 'logout', 'start': '09:00', 'end': '10:30'},
        ],
      },
    ],
    'restaurants': [
      {
        'id': 'r',
        'ar': 'مطعم',
        'en': 'Cafe',
        'active': true,
        'vat': 14,
        'customers': 9,
        'locations': [
          {'ar': 'القاهرة', 'en': 'Cairo', 'customers': 6},
          {'ar': 'الجيزة', 'en': 'Giza', 'customers': 5},
        ],
        'info': <String, dynamic>{},
      },
    ],
    'branches': [
      {
        'id': 'b',
        'rid': 'r',
        'ar': 'الفرع',
        'en': 'Cairo',
        'active': true,
        'info': <String, dynamic>{},
      },
    ],
    'seats': [
      {
        'id': 's',
        'bid': 'b',
        'kind': 'table',
        'number': 1,
        'busy': false,
        'mine': true,
        'active': true,
      },
    ],
    'categories': [
      {'id': 'c', 'rid': 'r', 'ar': 'قسم', 'en': 'Food', 'active': true},
    ],
    'items': [
      {
        'id': 'i',
        'rid': 'r',
        'cid': 'c',
        'ar': 'صنف',
        'en': 'Pie',
        'price': 10,
        'minimum': 0,
        'maximum': 0,
        'notes': false,
        'visible': true,
        'active': true,
      },
    ],
  });
  @override
  dynamic noSuchMethod(Invocation i) => super.noSuchMethod(i);
}

class FirstVisit extends Demo {
  FirstVisit() : super('customer');
  String? step = 'password';
  bool welcomed = false;
  @override
  Future<Catalog> load(
    String? restaurant,
    String? branch, {
    String? day,
  }) async {
    if (step == null) {
      final result = await super.load(restaurant, branch, day: day);
      result.me['welcomed_at'] = welcomed ? '2027-01-01' : null;
      return result;
    }
    return Catalog({
      'me': {'step': step, 'username': 'new user'},
    });
  }

  @override
  Future<void> password(String next) async {
    step = 'google';
  }

  @override
  Future<Data> command(String action, Data input) async {
    if (action == 'welcome') welcomed = true;
    if (action == 'finish_setup') {
      step = null;
    }
    return {};
  }
}

class Journey extends Demo {
  Journey(super.role, {this.order});
  final Data? order;
  String? reserved;
  @override
  Future<Catalog> load(
    String? restaurant,
    String? branch, {
    String? day,
  }) async {
    final result = await super.load(restaurant, branch, day: day);
    final data = result.data;
    data['server_time'] = '2027-01-01T10:00:00Z';
    data['orders'] = [
      if (order != null) {...order!},
    ];
    result.list('branches').first['info'] = <String, dynamic>{
      'address': 'River Road',
    };
    data['branches'] = [
      ...result.list('branches'),
      <String, dynamic>{
        'id': 'b2',
        'rid': 'r',
        'en': 'Giza',
        'ar': 'الجيزة',
        'active': true,
        'info': <String, dynamic>{'address': 'Garden Street'},
      },
    ];
    data['seats'] = [
      for (final kind in ['chair', 'table'])
        <String, dynamic>{
          'kind': kind,
          'bid': branch,
          'number': 3,
          'id': kind,
          'mine': reserved == kind,
          'busy': false,
        },
    ];
    return result;
  }

  @override
  Future<Data> command(String action, Data input) async {
    if (action == 'reserve') reserved = input['id'];
    if (action == 'ask_delay') order!['asked_at'] = '2027-01-01T10:00:02Z';
    if (action == 'reply_delay') {
      order!['answer'] = input['answer'];
      order!['answered_at'] = '2027-01-01T10:01:00Z';
    }
    return {};
  }
}

Data lateOrder() => {
  'id': 'x',
  'number': 42,
  'status': 'preparing',
  'rid': 'r',
  'bid': 'b',
  'label': 'table 3',
  'placed': '2027-01-01T09:30:00Z',
  'eta': '2027-01-01T09:55:00Z',
  'subtotal': 10,
  'total': 11.4,
  'vat': 14,
};

Future<void> openDemo(WidgetTester tester, Demo repo) async {
  tester.view.physicalSize = const Size(1260, 1080);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  SharedPreferences.setMockInitialValues({'ar': false});
  final prefs = await SharedPreferences.getInstance();
  await tester.pumpWidget(
    BlocProvider(create: (_) => SettingsCubit(prefs), child: OFMenu(repo)),
  );
  await tester.pumpAndSettle();
}

Future<void> tapLabel(WidgetTester tester, String label) async {
  final button = find.text(label).first;
  await tester.ensureVisible(button);
  await tester.pumpAndSettle();
  await tester.tap(button);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'Search, choose address, then reserve a table to unlock the menu',
    (tester) async {
      final repo = Journey('customer');
      await openDemo(tester, repo);
      expect(find.text('Menu'), findsNothing);
      await tester.enterText(find.byType(TextField), 'missing');
      await tester.pumpAndSettle();
      expect(find.text('No matching restaurants'), findsOneWidget);
      await tester.enterText(find.byType(TextField), 'CAFE');
      await tester.pumpAndSettle();
      await tapLabel(tester, 'See branches (2)');
      expect(find.text('River Road'), findsOneWidget);
      await tapLabel(tester, 'Garden Street');
      expect(find.text('Pie'), findsNothing);
      expect(find.text('Chair 3'), findsNothing);
      await tapLabel(tester, 'Table 3');
      expect(repo.reserved, 'table');
      expect(find.text('Pie'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
  testWidgets('Only overdue orders offer an inquiry and it is sent once', (
    tester,
  ) async {
    final o = lateOrder()..['eta'] = '2027-01-01T10:20:00Z';
    await openDemo(tester, Journey('customer', order: o));
    expect(find.textContaining('Time remaining'), findsOneWidget);
    expect(find.text('Ask about my order'), findsNothing);
    o['eta'] = '2027-01-01T09:55:00Z';
    await tester.tap(find.byIcon(Icons.refresh));
    await tester.pumpAndSettle();
    await tapLabel(tester, 'Ask about my order');
    expect(find.text('Question sent. Waiting for a reply'), findsOneWidget);
    expect(find.text('Ask about my order'), findsNothing);
    o['answer'] = 'Fresh batch';
    o['answered_at'] = '2027-01-01T10:00:03Z';
    await tester.tap(find.byIcon(Icons.refresh));
    await tester.pumpAndSettle();
    expect(find.text('Fresh batch'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
  });
  testWidgets('Branch can reply and continue preparing the order', (
    tester,
  ) async {
    final o = lateOrder()..['asked_at'] = '2027-01-01T09:59:00Z';
    await openDemo(tester, Journey('branch', order: o));
    await tapLabel(tester, 'Delay inquiries awaiting reply (1)');
    expect(find.text('Ready to serve'), findsOneWidget);
    await tapLabel(tester, 'Reply to customer');
    await tester.enterText(find.byType(TextFormField), 'Fresh batch');
    await tapLabel(tester, 'Send reply');
    expect(o['answer'], 'Fresh batch');
    expect(find.text('Delay inquiries'), findsNothing);
    await tester.pumpWidget(const SizedBox.shrink());
  });
  testWidgets('First sign-in requires a new password, Google is optional', (
    tester,
  ) async {
    SharedPreferences.setMockInitialValues({'ar': false});
    final prefs = await SharedPreferences.getInstance();
    final repo = FirstVisit();
    await tester.pumpWidget(
      BlocProvider(create: (_) => SettingsCubit(prefs), child: OFMenu(repo)),
    );
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField).first, 'test-password-a');
    await tester.enterText(find.byType(TextFormField).last, 'test-password-b');
    await tester.ensureVisible(find.text('Save and continue'));
    await tester.tap(find.text('Save and continue'));
    await tester.pumpAndSettle();
    expect(find.text('Passwords must match'), findsOneWidget);
    await tester.enterText(find.byType(TextFormField).last, 'test-password-a');
    await tester.ensureVisible(find.text('Save and continue'));
    await tester.tap(find.text('Save and continue'));
    await tester.pumpAndSettle();
    expect(find.text('Optional Google sign-in'), findsOneWidget);
    await tester.tap(find.text('Skip and continue'));
    await tester.pumpAndSettle();
    expect(find.text('Find a restaurant'), findsOneWidget);
    await tester.ensureVisible(find.text('Find a restaurant'));
    await tester.tap(find.text('Find a restaurant'));
    await tester.pumpAndSettle();
    expect(find.text('Choose table'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
  });
  for (final role in [
    null,
    'admin',
    'owner',
    'branch',
    'employee',
    'customer',
  ]) {
    for (final width in [360.0, 1260.0]) {
      testWidgets('$role at $width', (tester) async {
        tester.view.physicalSize = Size(width, 840);
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.reset);
        SharedPreferences.setMockInitialValues({'ar': width < 500});
        final prefs = await SharedPreferences.getInstance();
        await tester.pumpWidget(
          BlocProvider(
            create: (_) => SettingsCubit(prefs),
            child: OFMenu(Demo(role)),
          ),
        );
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        expect(find.text('OFMenu'), findsWidgets);
        if (role == null) {
          await tester.tap(find.byType(TextButton).last);
          await tester.pumpAndSettle();
          expect(find.byType(TextFormField), findsNWidgets(5));
        }
        if (width > 500 && role == 'customer') {
          for (final text in ['Choose table', 'Table 1']) {
            expect(find.text('Pie'), findsNothing);
            await tester.tap(find.text(text));
            await tester.pumpAndSettle();
          }
          await tester.tap(find.byIcon(Icons.add));
          await tester.pumpAndSettle();
          await tester.tap(find.textContaining('Add to basket'));
          await tester.pumpAndSettle();
          await tester.tap(find.textContaining('Basket (1)'));
          await tester.pumpAndSettle();
          expect(find.textContaining('11.40'), findsWidgets);
        }
        if (width > 500 && role != null && role != 'customer') {
          if (role == 'admin') {
            expect(find.text('9'), findsOneWidget);
            expect(find.text('6 customers'), findsOneWidget);
            expect(find.text('5 customers'), findsOneWidget);
          }
          if (role == 'branch') {
            expect(find.text('Branch today'), findsOneWidget);
          }
          final links = switch (role) {
            'admin' => ['Restaurants'],
            'owner' => [
              'Edit menu',
              'Branches',
              'Details & VAT',
              'Staff',
              'Attendance',
              'Preview',
            ],
            'branch' => [
              'Menu availability',
              'Tables & chairs',
              'Staff',
              'Preview',
              'Branch orders',
            ],
            _ => ['Branch orders'],
          };
          if (role == 'owner') {
            expect(find.text('Profit   60.00 EGP'), findsOneWidget);
            expect(find.text('60.00 EGP'), findsOneWidget);
            expect(find.text('Awaiting acceptance'), findsNWidgets(2));
            expect(find.text('In progress'), findsNWidgets(2));
            await tester.ensureVisible(find.text('Order numbers'));
            await tester.tap(find.text('Order numbers'));
            await tester.pumpAndSettle();
            expect(find.text('#1 · #2'), findsOneWidget);
            expect(find.text('#3'), findsOneWidget);
            expect(find.text('#4'), findsOneWidget);
            expect(find.text('#5'), findsOneWidget);
          }
          expect(find.widgetWithText(ListTile, 'Customers'), findsNothing);
          expect(find.text('Activity'), findsNothing);
          for (final label in [
            'Restaurants',
            'Edit menu',
            'Branches',
            'Details & VAT',
            'Staff',
            'Attendance',
            'Preview',
            'Menu availability',
            'Tables & chairs',
            'Branch orders',
          ]) {
            if (!links.contains(label)) {
              expect(find.widgetWithText(ListTile, label), findsNothing);
            }
          }
          for (final text in [...links, 'Account']) {
            final link = find.widgetWithText(ListTile, text).first;
            await tester.ensureVisible(link);
            await tester.pumpAndSettle();
            await tester.tap(link);
            await tester.pumpAndSettle();
            expect(tester.takeException(), isNull);
            if (text == 'Attendance') {
              expect(find.textContaining('01:30:00'), findsOneWidget);
            }
            if (text == 'Restaurants') {
              expect(find.textContaining('VAT'), findsNothing);
              await tester.tap(find.byIcon(Icons.edit_outlined).first);
              await tester.pumpAndSettle();
              expect(find.byType(TextFormField), findsNWidgets(2));
              Navigator.pop(tester.element(find.byType(TextFormField).first));
              await tester.pumpAndSettle();
            }
          }
        }
        await tester.pumpWidget(const SizedBox.shrink());
      });
    }
  }
}
