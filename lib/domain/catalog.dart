typedef Data = Map<String, dynamic>;

extension RecordData on Data {
  String str(String key) => this[key]?.toString() ?? '';
  String name(bool ar) => !ar && str('en').isNotEmpty ? str('en') : str('ar');
  List<Data> rows(String key) => (this[key] as List? ?? const []).cast<Data>();
}

class Catalog {
  final Data data;
  const Catalog(this.data);
  Data get me => data['me'];
  String get role => me.str('role');
  bool get customer => role == 'customer';
  List<Data> list(String key) => data.rows(key);
  Data? find(String key, String? id) =>
      list(key).where((e) => e['id'] == id).firstOrNull;
  bool available(String? branch, String id) =>
      !list('hidden').any((e) => e['bid'] == branch && e['target'] == id);
  List<Data> menu(String restaurant, String branch) {
    final categories = list('categories')
        .where(
          (e) =>
              e['rid'] == restaurant &&
              e['active'] == true &&
              available(branch, e['id']),
        )
        .map((e) => e['id'])
        .toSet();
    return list('items')
        .where(
          (e) =>
              categories.contains(e['cid']) &&
              e['visible'] == true &&
              e['active'] == true &&
              available(branch, e['id']),
        )
        .toList();
  }
}

const stages = ['pending', 'accepted', 'preparing', 'ready', 'completed'];
bool openOrder(Data order) =>
    !const ['completed', 'cancelled'].contains(order['status']);
int cents(num amount) => (amount * 100).round();

class Line {
  final Data item;
  final int quantity;
  final int? size;
  final List<int> extras;
  final String note;
  Line(
    this.item, {
    this.quantity = 1,
    this.size,
    List<int> extras = const [],
    this.note = '',
  }) : extras = List.unmodifiable([...extras]..sort()) {
    if (quantity < 1 ||
        quantity > 99 ||
        note.length > 300 ||
        (!item['notes'] && note.isNotEmpty) ||
        extras.toSet().length != extras.length ||
        extras.length < item['minimum'] ||
        extras.length > item['maximum'] ||
        extras.any((i) => i < 0 || i >= item.rows('extras').length) ||
        (size == null
            ? item.rows('sizes').isNotEmpty
            : size! < 0 || size! >= item.rows('sizes').length)) {
      throw ArgumentError('Invalid options');
    }
  }
  Data? get selected => size == null ? null : item.rows('sizes')[size!];
  List<Data> get options => extras.map((i) => item.rows('extras')[i]).toList();
  int get price =>
      cents(selected?['price'] ?? item['price']) +
      options.fold<int>(0, (n, e) => n + cents(e['price']));
  Data get request => {
    'id': item['id'],
    'qty': quantity,
    'size': size,
    'extras': extras,
    'note': note,
  };
  Data get quote => {
    'id': item['id'],
    'ar': item['ar'],
    'en': item['en'],
    'qty': quantity,
    'size': selected,
    'extras': options,
    'unit': price / 100,
    'note': note,
  };
  Line withQuantity(int value) =>
      Line(item, quantity: value, size: size, extras: extras, note: note);
}

class Basket {
  final List<Line> lines;
  final String key;
  Basket(this.key, Iterable<Line> entries) : lines = List.unmodifiable(entries);
  int get count => lines.fold(0, (n, e) => n + e.quantity);
  int get subtotal => lines.fold(0, (n, e) => n + e.price * e.quantity);
  int total(num vat) => (subtotal * (10000 + cents(vat)) + 5000) ~/ 10000;
  Data checkout(String seat, num vat) => {
    'seat': seat,
    'id': key,
    'lines': lines.map((e) => e.request).toList(),
    'quote': lines.map((e) => e.quote).toList(),
    'total': total(vat) / 100,
  };
}
