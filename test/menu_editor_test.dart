import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:ofmenu/domain/catalog.dart';
import 'package:ofmenu/domain/field_rules.dart';
import 'package:ofmenu/presentation/management.dart';

import 'screens_test.dart' show Demo, openDemo, tapLabel;

class Owner extends Demo {
  Owner({this.drinks = false}) : super('owner');
  final bool drinks;
  Data? saved;
  @override
  Future<Catalog> load(
    String? restaurant,
    String? branch, {
    String? day,
  }) async {
    final data = await super.load(restaurant, branch, day: day);
    data.data['branches'] = [];
    data.data['summary'] = [];
    data.data['categories'] = [
      <String, dynamic>{
        'id': 'c',
        'rid': 'r',
        'ar': 'قسم',
        'en': 'Category',
        'kind': drinks ? 'drink' : 'food',
        'active': true,
      },
    ];
    data.data['items'] = [?saved];
    return data;
  }

  @override
  Future<Data> command(String action, Data input) async {
    if (action == 'item') saved = {...input, 'id': 'abc', 'active': true};
    return {};
  }
}

Future<void> enter(WidgetTester tester, String label, String text) async {
  final field = find.widgetWithText(TextFormField, label);
  await tester.ensureVisible(field);
  await tester.pumpAndSettle();
  await tester.enterText(field, text);
  await tester.pumpAndSettle();
}

void main() {
  test('English, Arabic and price rules reject mixed input', () {
    expect(FieldRule.arabic.valid('برجر مشوي'), isTrue);
    expect(FieldRule.arabic.valid('برجرA'), isFalse);
    expect(FieldRule.arabic.valid('برجر١'), isFalse);
    expect(FieldRule.english.valid('Tea!'), isFalse);
    expect(FieldRule.english.valid('Teaج'), isFalse);
    expect(FieldRule.english.valid('Tea4'), isFalse);
    expect(FieldRule.money.normalize('٣٥٠٫٥٠'), '350.50');
    expect(FieldRule.money.valid('1e4'), isFalse);
    expect(FieldRule.money.valid('1.345'), isFalse);
    expect(FieldRule.integer.valid('10.5'), isFalse);
    expect(FieldRule.phone.valid('0101234abc'), isFalse);
  });
  testWidgets(
    'Owner sees dashboard without branches and can add a sized item with no base price',
    (tester) async {
      final repo = Owner();
      await openDemo(tester, repo);
      expect(find.text('Manager dashboard'), findsWidgets);
      expect(find.text('Restaurant summary'), findsOneWidget);
      expect(find.text('Create first branch'), findsOneWidget);
      await tapLabel(tester, 'Open catalog');
      await tapLabel(tester, 'Add item here');
      tester.view.physicalSize = const Size(380, 800);
      await tester.pumpAndSettle();
      await tapLabel(tester, 'Save');
      expect(find.text('Required • Arabic name'), findsOneWidget);
      expect(
        tester.getTopLeft(find.text('Required • Arabic name')).dy,
        inInclusiveRange(0, 800),
      );
      expect(repo.saved, isNull);
      await enter(tester, 'Arabic name *', 'برجر');
      await enter(tester, 'English name', 'Burger');
      await enter(tester, 'English name', 'Burger123');
      expect(find.text('Burger'), findsOneWidget);
      for (final size in ['Large', 'Medium', 'Small']) {
        await tapLabel(tester, size);
      }
      expect(find.text('Extra large'), findsOneWidget);
      expect(find.text('Price in EGP *'), findsNothing);
      await tapLabel(tester, 'Save');
      expect(find.text('Required • Small price in EGP'), findsOneWidget);
      await enter(tester, 'Large price in EGP *', '350');
      await enter(tester, 'Medium price in EGP *', '300');
      await enter(tester, 'Small price in EGP *', '٢٥٠');
      await tapLabel(tester, 'Ketchup');
      await tapLabel(tester, 'Mayonnaise');
      await tapLabel(tester, 'Mayonnaise');
      await tapLabel(tester, 'Save');
      expect(tester.takeException(), isNull);
      expect(find.byType(Editor), findsNothing);
      final saved = repo.saved!;
      expect(saved['cid'], 'c');
      expect(saved['price'], 250);
      expect(saved.rows('sizes').map((s) => s['price']), [250, 300, 350]);
      expect(saved.rows('extras').single['en'], 'Ketchup');
      expect(saved['maximum'], 1);
      expect(find.text('Burger'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
  testWidgets(
    'Drink menu has beverage extras and accepts a single fixed price',
    (tester) async {
      final repo = Owner(drinks: true);
      await openDemo(tester, repo);
      await tapLabel(tester, 'Open catalog');
      await tapLabel(tester, 'Add item here');
      expect(find.text('Ketchup'), findsNothing);
      await enter(tester, 'Arabic name *', 'قهوة');
      await enter(tester, 'Price in EGP *', '٥٠٫٥');
      await tapLabel(tester, 'Milk');
      await enter(tester, 'Milk price in EGP *', '5');
      await tapLabel(tester, 'Save');
      expect(repo.saved!['price'], 50.5);
      expect(repo.saved!.rows('sizes'), isEmpty);
      expect(repo.saved!.rows('extras').single['price'], 5);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
}
