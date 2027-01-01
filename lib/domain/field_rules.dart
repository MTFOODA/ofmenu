enum FieldRule {
  arabic,
  english,
  person,
  phone,
  integer,
  money,
  code,
  username,
  email,
  address,
  hours,
  maps,
  text;

  static final _arabic = RegExp(r'^[ء-غف-يً-ْٰٱ ]*$');
  static final _english = RegExp(r'^[a-zA-Z ]*$');
  static final _arabicLetter = RegExp(r'[ء-غف-يٱ]');
  static final _decimal = RegExp(r'^\d{0,12}(?:\.\d{0,2})?$');
  static final _digits = RegExp(r'^\d*$');
  static final _email = RegExp(r'^[a-zA-Z0-9._%+@-]*$');
  static final _code = RegExp(r'^[a-zA-Z0-9ء-غف-ي ]*$');
  static final _username = RegExp(r'^[a-zA-Z0-9_ ]{0,32}$');
  static final _hours = RegExp(r'^[a-zA-Z0-9ء-غف-ي :\-]*$');
  static final _address = RegExp(r'^[a-zA-Z0-9ء-غف-يً-ْٰٱ ،,.\-]*$');
  static final _maps = RegExp(r'^[A-Za-z0-9./:?&=_%,+@#~!-]*$');

  String normalize(String value) {
    if (!{phone, integer, money, code, address, hours}.contains(this)) {
      return value;
    }
    final result = value.replaceAllMapped(
      RegExp('[٠-٩۰-۹]'),
      (m) => (m[0]!.codeUnitAt(0) % 16).toString(),
    );
    return this == money ? result.replaceAll('٫', '.') : result;
  }

  bool allows(String v) => switch (this) {
    arabic => _arabic.hasMatch(v),
    english => _english.hasMatch(v),
    person => _arabic.hasMatch(v) || _english.hasMatch(v),
    code => _code.hasMatch(v),
    integer || phone => _digits.hasMatch(v),
    money => _decimal.hasMatch(v),
    email => _email.hasMatch(v),
    username => _username.hasMatch(v),
    address => _address.hasMatch(v),
    hours => _hours.hasMatch(v),
    maps => _maps.hasMatch(v),
    text => true,
  };

  bool valid(String v) {
    if (v.isEmpty || !allows(v)) return false;
    return switch (this) {
      arabic => _arabicLetter.hasMatch(v),
      person => _arabicLetter.hasMatch(v) || _english.hasMatch(v),
      phone => v.length >= 7 && v.length <= 15,
      money => RegExp(r'^\d{1,12}(\.\d{1,2})?$').hasMatch(v),
      email => RegExp(
        r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+$',
      ).hasMatch(v),
      maps =>
        v.startsWith('https://') &&
            Uri.tryParse(v)?.host.isNotEmpty == true &&
            Uri.tryParse(v)?.userInfo.isEmpty == true,
      username => v.length >= 3 && v.length <= 32,
      _ => true,
    };
  }
}
