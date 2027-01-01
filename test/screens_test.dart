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
  Future<Catalog> load(String? restaurant, String? branch) async => Catalog({
    'me': {
      'role': role,
      'name': 'Test',
      'id': 'u',
      'username': 'qa',
      'rid': role == 'owner' || role == 'branch' ? 'r' : null,
      'bid': role == 'branch' ? 'b' : null,
    },
    'restaurants': [
      {
        'id': 'r',
        'ar': 'مطعم',
        'en': 'Cafe',
        'active': true,
        'vat': 14,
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
  @override
  Future<Catalog> load(String? restaurant, String? branch) async {
    if (step == null) return super.load(restaurant, branch);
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
    if (action == 'finish_setup') {
      step = null;
    }
    return {};
  }
}

void main() {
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
    expect(find.text('See branches'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
  });
  for (final role in [null, 'admin', 'owner', 'branch', 'customer']) {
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
          for (final text in ['See branches', 'Choose seat', 'Table 1']) {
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
        if (width > 500 && role == 'admin') {
          for (final text in [
            'Restaurants',
            'Edit menu',
            'Branches',
            'Details & VAT',
            'Staff',
            'Tables & chairs',
            'Availability',
            'Preview',
            'Orders',
            'Account',
          ]) {
            final link = find.widgetWithText(ListTile, text).first;
            await tester.ensureVisible(link);
            await tester.pumpAndSettle();
            await tester.tap(link);
            await tester.pumpAndSettle();
            expect(tester.takeException(), isNull);
          }
        }
        await tester.pumpWidget(const SizedBox.shrink());
      });
    }
  }
}
