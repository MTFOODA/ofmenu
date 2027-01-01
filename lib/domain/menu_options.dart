import 'catalog.dart';

typedef MenuOption = (String, String);

const sizes = <MenuOption>[
  ('صغير', 'Small'),
  ('وسط', 'Medium'),
  ('كبير', 'Large'),
  ('كبير أوي', 'Extra large'),
];
const foodExtras = <MenuOption>[
  ('كاتشب', 'Ketchup'),
  ('مايونيز', 'Mayonnaise'),
  ('مستردة', 'Mustard'),
  ('ثومية', 'Garlic sauce'),
  ('صوص حار', 'Hot sauce'),
  ('باربكيو', 'BBQ'),
  ('رانش', 'Ranch'),
  ('صوص جبنة', 'Cheese sauce'),
  ('جبنة إضافية', 'Extra cheese'),
  ('مخلل', 'Pickles'),
  ('بطاطس', 'Fries'),
];
const drinkExtras = <MenuOption>[
  ('ثلج', 'Ice'),
  ('سكر', 'Sugar'),
  ('عسل', 'Honey'),
  ('حليب', 'Milk'),
  ('حليب نباتي', 'Plant milk'),
  ('شوت إسبريسو', 'Espresso shot'),
  ('كريمة', 'Whipped cream'),
  ('فانيليا', 'Vanilla'),
  ('كراميل', 'Caramel'),
  ('شوكولاتة', 'Chocolate'),
  ('بندق', 'Hazelnut'),
];

MenuOption? presetFor(Data row, List<MenuOption> presets) {
  final name = row.str('ar').replaceAll('أ', 'ا').trim();
  return presets
      .where(
        (p) =>
            p.$1.replaceAll('أ', 'ا') == name ||
            p.$2.toLowerCase() == row.str('en').trim().toLowerCase(),
      )
      .firstOrNull;
}

num startingPrice(List<Data> options) =>
    options.map((o) => o['price'] as num).reduce((a, b) => a < b ? a : b);
