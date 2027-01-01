import 'package:flutter_test/flutter_test.dart';
import 'package:ofmenu/domain/catalog.dart';

void main() {
  test('Price a sized item with add-ons and round VAT in piastres', () {
    final item = <String, dynamic>{
      'id': 'x',
      'ar': 'Pie',
      'en': 'Pie',
      'price': 10,
      'notes': true,
      'minimum': 1,
      'maximum': 1,
      'sizes': [
        <String, dynamic>{'price': 20},
      ],
      'extras': [
        <String, dynamic>{'price': 2},
      ],
    };
    final l = Line(item, quantity: 2, size: 0, extras: [0]);
    final basket = Basket('test', [l]);
    expect(basket.subtotal, 4400);
    expect(basket.total(14), 5016);
    expect(basket.checkout('seat', 14)['total'], 50.16);
    expect(() => Line(item), throwsArgumentError);
    expect(
      () => Line(item, quantity: 0, size: 0, extras: [0]),
      throwsArgumentError,
    );
    expect(() => Line(item, size: 0, extras: [0, 0]), throwsArgumentError);
  });
}
